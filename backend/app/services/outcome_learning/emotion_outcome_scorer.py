"""EmotionOutcomeScorer — computes outcome score from emotional improvement.

Score = emotion_delta × stabilization_multiplier.
Stabilization multiplier: 1.2 if stable, 1.0 if neutral, 0.8 if volatile.

Governance: score is aggregate evidence, not individual recommendation
effectiveness. No causal claims.
"""

from __future__ import annotations

from app.schemas.runtime import OutcomeScore


# Stabilization thresholds
STABLE_THRESHOLD = 0.85  # stabilization_signal > 0.85 → stable
VOLATILE_THRESHOLD = 0.5  # stabilization_signal < 0.5 → volatile


def compute_outcome_score(
    recommendation_id: int,
    emotion_delta: float | None,
    stabilization_signal: float | None,
    behavioral_completion: bool,
    evaluation_confidence: float,
) -> OutcomeScore:
    """Compute outcome score for a recommendation.

    Args:
        recommendation_id: the recommendation being scored
        emotion_delta: valence change from recommendation to evaluation
        stabilization_signal: emotional stability at evaluation (0.0-1.0)
        behavioral_completion: did user visit the place
        evaluation_confidence: confidence in the evaluation

    Returns:
        OutcomeScore with score and breakdown
    """
    if emotion_delta is None:
        return OutcomeScore(
            recommendation_id=recommendation_id,
            outcome_score=0.0,
            evaluation_confidence=evaluation_confidence,
        )

    # Stabilization multiplier
    multiplier = 1.0
    if stabilization_signal is not None:
        if stabilization_signal > STABLE_THRESHOLD:
            multiplier = 1.2
        elif stabilization_signal < VOLATILE_THRESHOLD:
            multiplier = 0.8

    outcome_score = emotion_delta * multiplier

    return OutcomeScore(
        recommendation_id=recommendation_id,
        outcome_score=round(outcome_score, 4),
        emotion_delta=round(emotion_delta, 4),
        stabilization_multiplier=multiplier,
        behavioral_completion=behavioral_completion,
        evaluation_confidence=evaluation_confidence,
    )
