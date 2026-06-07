"""SignalDecay — exponential half-life decay for preference signals.

Ensures preference signals evolve over time rather than being permanent
labels. Decay reduces confidence when signals are not reinforced by
new observations.

Governance: decay is a core mechanism preventing permanent behavioral
labels. Signals naturally fade without reinforcement.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

from app.schemas.preferences import PreferenceSignalRead

# Minimum confidence before signal is excluded from downstream usage
MIN_CONFIDENCE = 0.1


def compute_decayed_confidence(
    confidence: float,
    last_updated_at: datetime,
    decay_rate: float,
    now: datetime | None = None,
) -> float:
    """Compute confidence after exponential decay.

    Formula: confidence × 2^(-days_since_update / half_life)

    Args:
        confidence: current confidence before decay
        last_updated_at: when the signal was last updated
        decay_rate: half-life in days
        now: current timestamp (defaults to UTC now)

    Returns:
        Decayed confidence value
    """
    now = now or datetime.now(timezone.utc)

    if last_updated_at.tzinfo is None:
        last_updated_at = last_updated_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    days_since = (now - last_updated_at).total_seconds() / 86400.0
    if days_since <= 0:
        return confidence

    # Exponential decay: confidence × 2^(-days / half_life)
    decay_factor = math.pow(2.0, -days_since / decay_rate)
    return confidence * decay_factor


def apply_decay(signal: PreferenceSignalRead, now: datetime | None = None) -> PreferenceSignalRead:
    """Apply decay to a preference signal.

    Returns a new PreferenceSignalRead with decayed confidence.
    If confidence drops below MIN_CONFIDENCE, the signal is still
    returned but callers should check the threshold.
    """
    now = now or datetime.now(timezone.utc)

    decayed_confidence = compute_decayed_confidence(
        confidence=signal.confidence,
        last_updated_at=signal.last_updated_at,
        decay_rate=signal.decay_rate,
        now=now,
    )

    return PreferenceSignalRead(
        signal_key=signal.signal_key,
        value=signal.value,
        confidence=round(max(0.0, decayed_confidence), 4),
        observation_count=signal.observation_count,
        last_updated_at=signal.last_updated_at,
        decay_rate=signal.decay_rate,
        derived_from=signal.derived_from,
        stability_score=signal.stability_score,
    )


def is_signal_active(signal: PreferenceSignalRead) -> bool:
    """Check if a signal is active (above minimum confidence threshold).

    Governance: threshold prevents low-evidence signals from influencing
    scoring and intervention decisions.
    """
    return signal.confidence >= MIN_CONFIDENCE


def filter_active_signals(signals: list[PreferenceSignalRead]) -> list[PreferenceSignalRead]:
    """Filter signals to only active ones (above minimum confidence)."""
    return [s for s in signals if is_signal_active(s)]
