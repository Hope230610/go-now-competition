"""SignalAggregator — combines extraction events into updated preference signals.

Uses exponential moving average (EMA) for value updates and
confidence ramp based on observation count.

Governance: aggregation is deterministic, no ML. All operations
are pure computation on bounded signal values.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.preferences import PreferenceSignalRead
from app.services.preferences.signal_extractor import ExtractedSignal
from app.services.preferences.signal_registry import (
    get_half_life,
    is_valid_signal_key,
)

# EMA learning rate cap
MAX_ALPHA = 0.4
# Minimum alpha for early observations
MIN_ALPHA = 0.05
# Maximum confidence
MAX_CONFIDENCE = 0.9


def _compute_alpha(observation_count: int) -> float:
    """Compute EMA alpha from observation count.

    α = 1 / (1 + observation_count), capped at MAX_ALPHA.
    """
    raw = 1.0 / (1.0 + max(observation_count, 0))
    return max(MIN_ALPHA, min(MAX_ALPHA, raw))


def _compute_confidence(observation_count: int) -> float:
    """Compute confidence from observation count.

    Ramps from 0.1 (single observation) toward 0.9 (10+ observations).
    """
    return min(MAX_CONFIDENCE, max(0.1, observation_count / 10.0))


def _compute_stability(existing: PreferenceSignalRead | None, new_value: float) -> float:
    """Compute stability score based on value consistency.

    Stability increases when consecutive observations agree.
    """
    if existing is None:
        return 0.1
    diff = abs(existing.value - new_value)
    # Stability is inverse of value change
    return min(1.0, max(0.0, existing.stability_score * 0.8 + (1.0 - diff) * 0.2))


def _merge_event_ids(
    existing: list[int] | None,
    new_ids: list[int],
    max_ids: int = 100,
) -> list[int]:
    """Merge event IDs, keeping most recent and capping at max_ids."""
    if not existing:
        return new_ids[-max_ids:]
    combined = existing + new_ids
    # Deduplicate while preserving order
    seen: set[int] = set()
    deduped: list[int] = []
    for eid in combined:
        if eid not in seen:
            seen.add(eid)
            deduped.append(eid)
    return deduped[-max_ids:]


class SignalAggregator:
    """Aggregates extracted signals into updated preference signals.

    Pure computation — no DB access. Takes existing signal (or None)
    and newly extracted signal, returns updated signal.
    """

    def aggregate(
        self,
        existing: PreferenceSignalRead | None,
        extracted: ExtractedSignal,
        now: datetime | None = None,
    ) -> PreferenceSignalRead:
        """Aggregate a new extraction into an existing signal (or create new).

        Args:
            existing: current signal value (None if first observation)
            extracted: newly extracted signal from SignalExtractor
            now: current timestamp (defaults to UTC now)

        Returns:
            Updated PreferenceSignalRead
        """
        signal_key = extracted.signal_key
        if not is_valid_signal_key(signal_key):
            raise ValueError(f"Unknown signal key: {signal_key!r}")

        now = now or datetime.now(timezone.utc)
        new_value = max(0.0, min(1.0, extracted.raw_value))

        if existing is None:
            # First observation
            return PreferenceSignalRead(
                signal_key=signal_key,
                value=new_value,
                confidence=0.1,
                observation_count=1,
                last_updated_at=now,
                decay_rate=get_half_life(signal_key),
                derived_from=extracted.event_ids,
                stability_score=0.1,
            )

        # EMA update
        alpha = _compute_alpha(existing.observation_count)
        updated_value = existing.value + alpha * (new_value - existing.value)
        updated_value = max(0.0, min(1.0, updated_value))

        new_obs_count = existing.observation_count + 1
        confidence = _compute_confidence(new_obs_count)
        stability = _compute_stability(existing, new_value)

        return PreferenceSignalRead(
            signal_key=signal_key,
            value=round(updated_value, 4),
            confidence=round(confidence, 4),
            observation_count=new_obs_count,
            last_updated_at=now,
            decay_rate=existing.decay_rate,
            derived_from=_merge_event_ids(
                existing.derived_from, extracted.event_ids
            ),
            stability_score=round(stability, 4),
        )


def aggregate_signals(signals: list) -> dict[str, PreferenceSignalRead]:
    """Aggregate a list of ExtractedSignal objects into preference signals.

    Convenience wrapper around SignalAggregator for batch extraction.
    """
    aggregator = SignalAggregator()
    result: dict[str, PreferenceSignalRead] = {}
    for extracted in signals:
        key = extracted.signal_key
        result[key] = aggregator.aggregate(existing=result.get(key), extracted=extracted)
    return result
