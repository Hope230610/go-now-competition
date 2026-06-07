"""Signal extraction service — orchestrates extraction, aggregation, and profile updates.

Triggers signal extraction from behavior events, aggregates into
preference signals, and updates the preference profile. Designed
to be called after event persistence or feedback submission.

Governance: async execution prevents user-facing latency from
learning overhead. Extraction is deterministic and bounded to
the closed taxonomy.
"""

from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.preferences.preference_signal import PreferenceSignal
from app.models.behavior.behavior_event import UserBehaviorEvent
from app.models.discovery.place import Place
from app.schemas.preferences import PreferenceProfile, PreferenceSignalRead
from app.services.preferences.preference_profile import PreferenceProfileBuilder
from app.services.preferences.signal_aggregator import SignalAggregator
from app.services.preferences.signal_decay import apply_decay
from app.services.preferences.signal_extractor import ExtractedSignal, SignalExtractor
from app.services.preferences.signal_registry import get_half_life, is_valid_signal_key
from app.services.behavioral_interpretation.interpreter import (
    BehavioralInterpreter,
    INTERPRETATION_SIGNAL_MAP,
)

logger = structlog.get_logger(__name__)

# Minimum events needed before extraction runs
MIN_EVENTS_FOR_EXTRACTION = 3


class PreferenceExtractionService:
    """Orchestrates preference signal extraction from behavior events.

    Reads behavior events from DB, runs SignalExtractor, aggregates
    into PreferenceSignal records, and builds a PreferenceProfile.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._extractor = SignalExtractor()
        self._aggregator = SignalAggregator()
        self._profile_builder = PreferenceProfileBuilder()
        self._interpreter = BehavioralInterpreter()

    async def extract_for_user(
        self,
        user_id: int,
        emotion_valence: float = 0.0,
    ) -> PreferenceProfile:
        """Run full signal extraction pipeline for a user.

        1. Fetch recent behavior events
        2. Enrich with place_type
        3. Run SignalExtractor
        4. Aggregate into PreferenceSignals (upsert)
        5. Apply decay to all signals
        6. Build and return PreferenceProfile
        """
        events = await self._fetch_enriched_events(user_id)
        if len(events) < MIN_EVENTS_FOR_EXTRACTION:
            return self._profile_builder.build(user_id, [])

        # Run event-level extraction
        extracted = self._extractor.extract_all(events, emotion_valence)

        # Run behavioral interpretation and merge signal contributions
        interpretations = self._interpreter.interpret(events, emotion_valence)
        for interp in interpretations:
            signal_contributions = INTERPRETATION_SIGNAL_MAP.get(
                interp.interpretation_key, []
            )
            for signal_key, weight in signal_contributions:
                if not is_valid_signal_key(signal_key):
                    continue
                # Create a pseudo-extracted signal from interpretation evidence
                interp_value = interp.confidence * weight
                ext = extracted.get(signal_key)
                if ext:
                    # Blend: combine event-level extraction with interpretation evidence
                    ext.raw_value = min(1.0, (ext.raw_value + interp_value) / 2)
                    ext.event_ids.extend(interp.evidence_events)
                else:
                    extracted[signal_key] = ExtractedSignal(
                        signal_key=signal_key,
                        raw_value=interp_value,
                        event_ids=interp.evidence_events,
                        event_count=len(interp.evidence_events),
                    )

        updated_signals: list[PreferenceSignalRead] = []

        for signal_key, ext_signal in extracted.items():
            if not is_valid_signal_key(signal_key):
                continue

            existing = await self._load_existing_signal(user_id, signal_key)
            existing_read = self._model_to_read(existing) if existing else None

            updated = self._aggregator.aggregate(existing_read, ext_signal)
            await self._upsert_signal(user_id, updated, ext_signal.event_ids)
            updated_signals.append(updated)

        # Also apply decay to signals that weren't updated in this extraction
        all_signals = await self._load_all_user_signals(user_id)
        for sig in all_signals:
            if sig.signal_key not in extracted:
                decayed = apply_decay(PreferenceSignalRead(
                    signal_key=sig.signal_key,
                    value=sig.value,
                    confidence=sig.confidence,
                    observation_count=sig.observation_count,
                    last_updated_at=sig.last_updated_at,
                    decay_rate=sig.decay_rate,
                    derived_from=sig.derived_from,
                    stability_score=sig.stability_score,
                ))
                updated_signals.append(decayed)

        profile = self._profile_builder.build(user_id, updated_signals)

        logger.info(
            "preference.extraction.completed",
            user_id=user_id,
            signals_extracted=len(extracted),
            active_signals=len(profile.signals),
        )

        return profile

    async def get_profile(self, user_id: int) -> PreferenceProfile:
        """Get the current preference profile for a user (with decay applied)."""
        signals = await self._load_all_user_signals(user_id)
        read_signals = []
        for sig in signals:
            read = PreferenceSignalRead(
                signal_key=sig.signal_key,
                value=sig.value,
                confidence=sig.confidence,
                observation_count=sig.observation_count,
                last_updated_at=sig.last_updated_at,
                decay_rate=sig.decay_rate,
                derived_from=sig.derived_from,
                stability_score=sig.stability_score,
            )
            decayed = apply_decay(read)
            read_signals.append(decayed)
        return self._profile_builder.build(user_id, read_signals)

    async def delete_all_signals(self, user_id: int) -> int:
        """Delete all preference signals for a user. Returns count deleted."""
        from sqlalchemy import delete

        stmt = delete(PreferenceSignal).where(
            PreferenceSignal.user_id == user_id
        )
        result = await self.db.execute(stmt)
        await self.db.flush()

        logger.info(
            "preference.signals.deleted",
            user_id=user_id,
            count=result.rowcount,
        )
        return result.rowcount

    # -- Private helpers --

    async def _fetch_enriched_events(self, user_id: int) -> list[dict]:
        """Fetch recent behavior events enriched with place_type."""
        stmt = (
            select(
                UserBehaviorEvent.id,
                UserBehaviorEvent.event_type,
                UserBehaviorEvent.place_id,
                UserBehaviorEvent.event_data,
                UserBehaviorEvent.created_at,
                Place.place_type,
            )
            .outerjoin(Place, UserBehaviorEvent.place_id == Place.id)
            .where(UserBehaviorEvent.user_id == user_id)
            .order_by(UserBehaviorEvent.created_at.desc())
            .limit(100)
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        return [
            {
                "id": row.id,
                "event_type": row.event_type,
                "place_id": row.place_id,
                "place_type": row.place_type,
                "event_data": row.event_data,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    async def _load_existing_signal(
        self, user_id: int, signal_key: str
    ) -> PreferenceSignal | None:
        stmt = select(PreferenceSignal).where(
            PreferenceSignal.user_id == user_id,
            PreferenceSignal.signal_key == signal_key,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _load_all_user_signals(self, user_id: int) -> list[PreferenceSignal]:
        stmt = select(PreferenceSignal).where(
            PreferenceSignal.user_id == user_id,
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _upsert_signal(
        self,
        user_id: int,
        signal: PreferenceSignalRead,
        event_ids: list[int],
    ) -> None:
        existing = await self._load_existing_signal(user_id, signal.signal_key)

        if existing:
            existing.value = signal.value
            existing.confidence = signal.confidence
            existing.observation_count = signal.observation_count
            existing.last_updated_at = signal.last_updated_at
            existing.derived_from = event_ids
            existing.stability_score = signal.stability_score
        else:
            new_signal = PreferenceSignal(
                user_id=user_id,
                signal_key=signal.signal_key,
                value=signal.value,
                confidence=signal.confidence,
                observation_count=signal.observation_count,
                last_updated_at=signal.last_updated_at,
                decay_rate=signal.decay_rate,
                derived_from=event_ids,
                stability_score=signal.stability_score,
            )
            self.db.add(new_signal)

        await self.db.flush()

    def _model_to_read(self, model: PreferenceSignal) -> PreferenceSignalRead:
        return PreferenceSignalRead(
            signal_key=model.signal_key,
            value=model.value,
            confidence=model.confidence,
            observation_count=model.observation_count,
            last_updated_at=model.last_updated_at,
            decay_rate=model.decay_rate,
            derived_from=model.derived_from,
            stability_score=model.stability_score,
        )
