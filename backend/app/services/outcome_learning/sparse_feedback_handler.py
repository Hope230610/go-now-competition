"""SparseFeedbackHandler — handles low evaluation coverage gracefully.

Falls back to engagement signals with ×0.5 confidence when <30%
of recommendations have outcome evaluations.

Governance: fallback is transparent, logged in metadata.
"""

from __future__ import annotations

# Threshold for sparse feedback detection
SPARSE_THRESHOLD = 0.3

# Confidence multiplier for fallback
FALLBACK_CONFIDENCE_FACTOR = 0.5


def is_sparse_feedback(
    total_recommendations: int,
    evaluated_recommendations: int,
) -> bool:
    """Check if outcome evaluation coverage is sparse.

    Args:
        total_recommendations: total recommendations made
        evaluated_recommendations: recommendations with outcome evaluations

    Returns:
        True if feedback is sparse (<30% coverage)
    """
    if total_recommendations <= 0:
        return True
    coverage = evaluated_recommendations / total_recommendations
    return coverage < SPARSE_THRESHOLD


def apply_fallback_confidence(
    engagement_score: float,
) -> float:
    """Apply fallback confidence multiplier to engagement-based score.

    Args:
        engagement_score: score derived from engagement signals

    Returns:
        Score with reduced confidence
    """
    return round(engagement_score * FALLBACK_CONFIDENCE_FACTOR, 4)


def get_coverage_ratio(
    total_recommendations: int,
    evaluated_recommendations: int,
) -> float:
    """Get the evaluation coverage ratio."""
    if total_recommendations <= 0:
        return 0.0
    return round(evaluated_recommendations / total_recommendations, 4)
