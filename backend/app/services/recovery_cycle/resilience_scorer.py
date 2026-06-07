"""ResilienceScorer — computes behavioral resilience ratio.

Resilience = (improved pairs from negative state) / (total pairs from negative state).
Ranges from 0.0 (never recovered) to 1.0 (always recovered).

Governance: score is behavioral metric, not psychological assessment.
Does not imply anything about the user's mental health.
"""

from __future__ import annotations

from app.schemas.runtime import SessionPairAnalysis

# Threshold for "negative state" (valence below this is considered negative)
NEGATIVE_THRESHOLD = -0.2


def compute_resilience_score(
    pairs: list[SessionPairAnalysis],
) -> float:
    """Compute resilience score from session pairs.

    Counts pairs where the starting state was negative and the
    ending state improved, divided by all pairs starting negative.

    Args:
        pairs: session pair analyses

    Returns:
        Resilience score (0.0-1.0)
    """
    from_negative = [p for p in pairs if p.valence_a < NEGATIVE_THRESHOLD]
    if not from_negative:
        return 0.0

    recovered = [p for p in from_negative if p.state_category == "improved"]
    return round(len(recovered) / len(from_negative), 4)
