"""PrePipelineLoader — synchronous pre-pipeline behavioral context loading.

Reads last-computed behavioral profiles from DB and injects them into
PipelineContext.behavioral_context. Designed for <50ms latency budget.

Returns empty default profiles for cold-start users.
Governance: only permitted dimensions are included in loaded context.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


@dataclass
class BehavioralContext:
    """Compiled behavioral context for pipeline injection."""

    preference_profile: dict = field(default_factory=dict)
    recovery_profile: dict = field(default_factory=dict)
    temporal_profile: dict = field(default_factory=dict)
    runtime_state: str = "exploration"
    state_entered_at: str | None = None
    damping_active: bool = False
    cold_start: bool = True
    session_count: int = 0
    load_latency_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "preference_profile": self.preference_profile,
            "recovery_profile": self.recovery_profile,
            "temporal_profile": self.temporal_profile,
            "runtime_state": self.runtime_state,
            "state_entered_at": self.state_entered_at,
            "damping_active": self.damping_active,
            "cold_start": self.cold_start,
            "session_count": self.session_count,
        }


class PrePipelineLoader:
    """Loads behavioral context synchronously before pipeline execution.

    All reads are DB-only (no computation). Cold-start users get
    empty default profiles.
    """

    async def load(
        self,
        db: AsyncSession,
        user_id: int,
        session_id: int,
    ) -> BehavioralContext:
        """Load behavioral context for a user.

        Returns BehavioralContext with all available profiles.
        Cold-start users get empty profiles with cold_start=True.
        """
        started = time.monotonic()
        ctx = BehavioralContext()

        try:
            await self._load_preference_profile(db, user_id, ctx)
        except Exception as e:
            logger.warning("pre_pipeline.preference_load_failed", error=str(e))

        try:
            await self._load_recovery_profile(db, user_id, ctx)
        except Exception as e:
            logger.warning("pre_pipeline.recovery_load_failed", error=str(e))

        try:
            await self._load_temporal_profile(db, user_id, ctx)
        except Exception as e:
            logger.warning("pre_pipeline.temporal_load_failed", error=str(e))

        try:
            await self._load_runtime_state(db, user_id, ctx)
        except Exception as e:
            logger.warning("pre_pipeline.runtime_state_load_failed", error=str(e))

        try:
            await self._load_session_count(db, user_id, ctx)
        except Exception as e:
            logger.warning("pre_pipeline.session_count_load_failed", error=str(e))

        ctx.cold_start = ctx.session_count <= 3
        ctx.load_latency_ms = (time.monotonic() - started) * 1000

        logger.debug(
            "pre_pipeline.loaded",
            user_id=user_id,
            session_id=session_id,
            cold_start=ctx.cold_start,
            latency_ms=round(ctx.load_latency_ms, 1),
            has_preferences=bool(ctx.preference_profile),
            has_recovery=bool(ctx.recovery_profile),
            has_temporal=bool(ctx.temporal_profile),
        )

        return ctx

    async def _load_preference_profile(
        self, db: AsyncSession, user_id: int, ctx: BehavioralContext
    ) -> None:
        from app.models.preferences.preference_signal import PreferenceSignal

        result = await db.execute(
            select(PreferenceSignal).where(
                PreferenceSignal.user_id == user_id,
                PreferenceSignal.confidence >= 0.1,
            )
        )
        signals = result.scalars().all()
        if signals:
            ctx.preference_profile = {
                "signals": {
                    s.signal_key: {
                        "value": s.value,
                        "confidence": s.confidence,
                        "observation_count": s.observation_count,
                    }
                    for s in signals
                },
                "signal_count": len(signals),
            }

    async def _load_recovery_profile(
        self, db: AsyncSession, user_id: int, ctx: BehavioralContext
    ) -> None:
        from app.models.runtime.recovery_cycle_profile import RecoveryCycleProfile

        result = await db.execute(
            select(RecoveryCycleProfile).where(RecoveryCycleProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if profile:
            ctx.recovery_profile = {
                "recovery_velocity": profile.recovery_velocity,
                "recovery_duration": profile.recovery_duration,
                "relapse_interval": profile.relapse_interval,
                "stabilization_window": profile.stabilization_window,
                "resilience_score": profile.resilience_score,
                "confidence": profile.confidence,
            }

    async def _load_temporal_profile(
        self, db: AsyncSession, user_id: int, ctx: BehavioralContext
    ) -> None:
        from app.models.runtime.temporal_behavior_profile import TemporalBehaviorProfile

        result = await db.execute(
            select(TemporalBehaviorProfile).where(TemporalBehaviorProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()
        if profile:
            ctx.temporal_profile = {
                "session_frequency": profile.session_frequency,
                "confidence": profile.confidence,
                "active_hours": profile.active_hours or {},
            }

    async def _load_runtime_state(
        self, db: AsyncSession, user_id: int, ctx: BehavioralContext
    ) -> None:
        from app.models.behavior.user_behavior_state import UserBehaviorState

        result = await db.execute(
            select(UserBehaviorState).where(UserBehaviorState.user_id == user_id)
        )
        state = result.scalar_one_or_none()
        if state:
            ctx.runtime_state = getattr(state, "current_state", "exploration")
            ctx.damping_active = False

    async def _load_session_count(
        self, db: AsyncSession, user_id: int, ctx: BehavioralContext
    ) -> None:
        from app.models import EmotionSession
        from sqlalchemy import func

        result = await db.execute(
            select(func.count(EmotionSession.id)).where(
                EmotionSession.user_id == user_id
            )
        )
        count = result.scalar()
        ctx.session_count = count or 0
