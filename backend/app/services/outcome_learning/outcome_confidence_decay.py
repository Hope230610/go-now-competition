"""OutcomeConfidenceDecay — applies confidence decay based on follow-up timing.

Confidence levels:
- 1.0 if session within 24h
- 0.7 if session within 48h
- 0.4 if session within 7d
- 0.0 if no session (skip evaluation)

Governance: confidence decay is deterministic.
"""

from __future__ import annotations

# Confidence tiers based on hours since recommendation
CONFIDENCE_TIERS: list[tuple[float, float]] = [
    (24.0, 1.0),
    (48.0, 0.7),
    (168.0, 0.4),  # 7 days
]


def compute_evaluation_confidence(
    hours_since_recommendation: float,
) -> float:
    """Compute confidence based on follow-up session timing.

    Args:
        hours_since_recommendation: hours between recommendation and
            the first follow-up session

    Returns:
        Confidence value (0.0-1.0)
    """
    for max_hours, confidence in CONFIDENCE_TIERS:
        if hours_since_recommendation <= max_hours:
            return confidence
    return 0.0


def has_valid_evaluation_window(
    hours_since_recommendation: float,
    window: str = "24h",
) -> bool:
    """Check if enough time has passed for evaluation."""
    required = 24.0 if window == "24h" else 168.0
    return hours_since_recommendation >= required
