"""TemporalDriftHandler — handles behavioral drift in temporal patterns.

Uses 30-day half-life EMA decay to prevent stale patterns from
dominating when user behavior shifts.

Governance: drift handling is logged. Prevents the system from
locking into outdated behavioral patterns.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone


# Decay half-life in days for temporal patterns
DECAY_HALF_LIFE = 30.0


def apply_temporal_decay(
    matrix: dict[str, float],
    last_updated_at: datetime,
    now: datetime | None = None,
) -> dict[str, float]:
    """Apply exponential decay to temporal matrix values.

    Prevents stale patterns from persisting indefinitely.

    Args:
        matrix: current temporal matrix (hour or day slots)
        last_updated_at: when the matrix was last updated
        now: current timestamp

    Returns:
        Decayed matrix (values reduced proportionally)
    """
    now = now or datetime.now(timezone.utc)

    if last_updated_at.tzinfo is None:
        last_updated_at = last_updated_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    days_since = (now - last_updated_at).total_seconds() / 86400.0
    if days_since <= 0:
        return matrix

    decay_factor = math.pow(2.0, -days_since / DECAY_HALF_LIFE)

    return {
        key: round(value * decay_factor, 6)
        for key, value in matrix.items()
    }
