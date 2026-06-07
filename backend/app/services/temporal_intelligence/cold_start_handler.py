"""ColdStartHandler — handles users without temporal profiles.

Returns neutral weight 1.0 for users without TemporalBehaviorProfile.
Dampens temporal weight for low-confidence profiles.

Governance: cold start is deterministic. No inference from insufficient data.
"""

from __future__ import annotations

# Minimum sessions before temporal profile is created
MIN_SESSIONS_FOR_PROFILE = 10

# Minimum days of data before temporal profile is created
MIN_DAYS_FOR_PROFILE = 3

# Minimum confidence before temporal weight is applied at full strength
MIN_CONFIDENCE = 0.3


def should_create_profile(session_count: int, unique_days: int) -> bool:
    """Check if user has enough data for a temporal profile.

    Args:
        session_count: total sessions
        unique_days: number of unique days with sessions

    Returns:
        True if profile should be created
    """
    return session_count >= MIN_SESSIONS_FOR_PROFILE and unique_days >= MIN_DAYS_FOR_PROFILE


def get_cold_start_weight() -> float:
    """Return neutral weight for users without temporal profile."""
    return 1.0


def dampen_by_confidence(weight: float, confidence: float) -> float:
    """Dampen temporal weight by profile confidence.

    Args:
        weight: computed temporal weight
        confidence: profile confidence (0.0-1.0)

    Returns:
        Dampened weight
    """
    if confidence < MIN_CONFIDENCE:
        # Linearly dampen: at 0 confidence → weight=1.0, at 0.3 → full weight
        dampening = confidence / MIN_CONFIDENCE
        return 1.0 + (weight - 1.0) * dampening

    return weight
