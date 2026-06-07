"""IdentityMutableGuard — prevents identity locking in longitudinal signals.

Ensures long-term signals are labeled as "tendencies" not "identity".
All signals are subject to decay. Users remain capable of change
via recent behavior overrides.

Governance: prevents identity locking. The user must remain mutable.
"""

from __future__ import annotations

# Long-term signals are capped below 1.0 to prevent "fixed identity"
MAX_LONG_TERM_CONFIDENCE = 0.9

# When recent behavior diverges from long-term, reduce long-term influence
RECENT_OVERRIDE_FACTOR = 0.6

# Days of recent behavior needed to trigger override
OVERRIDE_WINDOW_DAYS = 30


def is_identity_locked(
    long_term_confidence: float,
    long_term_value: float,
) -> bool:
    """Check if a long-term signal approaches identity-locking levels.

    Identity locking is prevented by capping confidence at 0.9
    and requiring decay. This function checks if a signal is
    at risk of being treated as a fixed identity attribute.

    Args:
        long_term_confidence: current long-term confidence (0.0-1.0)
        long_term_value: current long-term value (0.0-1.0)

    Returns:
        True if signal is at risk of identity locking
    """
    return long_term_confidence > MAX_LONG_TERM_CONFIDENCE


def compute_recent_override_weight(
    long_term_value: float,
    short_term_value: float,
    short_term_confidence: float,
) -> float:
    """Compute how much recent behavior should override long-term signals.

    When recent (short-term) behavior diverges significantly from
    long-term patterns, recent behavior takes precedence.

    Args:
        long_term_value: long-term signal value
        short_term_value: short-term signal value
        short_term_confidence: short-term confidence

    Returns:
        Weight multiplier for long-term signal (0.0-1.0).
        Lower = more override from recent behavior.
    """
    divergence = abs(long_term_value - short_term_value)

    if divergence < 0.2:
        # Aligned — no override needed
        return 1.0

    if divergence > 0.5 and short_term_confidence > 0.5:
        # Strong divergence with confident recent data — significant override
        return RECENT_OVERRIDE_FACTOR

    # Moderate divergence — proportional override
    override = 1.0 - (divergence * 0.5)
    return max(RECENT_OVERRIDE_FACTOR, min(1.0, override))


def label_as_tendency(value: float, confidence: float) -> str:
    """Label a signal as tendency, not identity.

    Returns a human-readable label for the signal's current state.
    """
    if confidence < 0.3:
        return "emerging_tendency"
    if confidence < 0.6:
        return "moderate_tendency"
    if confidence < 0.8:
        return "strong_tendency"
    return "established_tendency"  # Never "identity"
