"""Longitudinal Runtime Integration — wires P3.3 services into the pipeline.

This module provides integration functions that connect the longitudinal
services to the existing scoring, intervention, and session-completion flows.

Governance: all integrations use per-user isolation.
"""

from __future__ import annotations

import structlog

from app.services.recovery_cycle.session_pair_analyzer import SessionData
from app.services.longitudinal_preference.longitudinal_profile_composer import compose_profile
from app.services.temporal_intelligence.temporal_weight_applicator import TemporalWeightApplicator
from app.services.outcome_learning.outcome_evaluator import OutcomeEvaluator
from app.services.outcome_learning.emotion_outcome_scorer import compute_outcome_score
from app.services.reality_alignment import RealityCalibrator, LoopDetector
from app.schemas.runtime import TemporalWeightResult

logger = structlog.get_logger(__name__)


def compute_recovery_adjustment(
    recovery_velocity: float,
    resilience_score: float,
    confidence: float,
) -> float:
    """Compute scoring adjustment from recovery cycle data.

    Returns a multiplier (0.8-1.2) for environment recommendations.
    Higher recovery velocity → boost nature/quiet environments.
    Higher resilience → slightly reduce intervention urgency.

    Args:
        recovery_velocity: from RecoveryCycleProfile
        resilience_score: from RecoveryCycleProfile
        confidence: profile confidence

    Returns:
        Scoring multiplier for environment recommendations
    """
    if confidence < 0.3:
        return 1.0  # insufficient data

    # Boost quiet/nature recommendations for users with good recovery
    velocity_boost = recovery_velocity * 0.2  # max 0.16

    # Reduce intervention for resilient users
    resilience_reduction = resilience_score * 0.1  # max 0.1

    adjustment = 1.0 + velocity_boost - resilience_reduction
    return round(max(0.8, min(1.2, adjustment)), 4)


def compute_longitudinal_scoring_adjustment(
    longitudinal_states: list[dict],
    user_id: int,
) -> dict:
    """Compute scoring adjustments from longitudinal preference data.

    Returns a dict of signal_key → weight_adjustment for the scoring engine.

    Args:
        longitudinal_states: list of LongitudinalPreferenceState-like dicts
        user_id: the user (for logging)

    Returns:
        Dict mapping signal keys to weight adjustments
    """
    adjustments: dict[str, float] = {}

    # Group by signal key
    by_key: dict[str, list[dict]] = {}
    for state in longitudinal_states:
        key = state["signal_key"]
        by_key.setdefault(key, []).append(state)

    for signal_key, states in by_key.items():
        # Use the highest-confidence timescale's value as the adjustment basis
        best = max(states, key=lambda s: s.get("confidence", 0.0))
        confidence = best.get("confidence", 0.0)

        if confidence < 0.3:
            continue  # skip low-confidence signals

        value = best.get("value", 0.5)
        # Convert value (0-1) to adjustment (0.8-1.2)
        adjustment = 0.8 + (value * 0.4)
        adjustments[signal_key] = round(adjustment, 4)

    return adjustments


def compute_temporal_weight(
    current_hour: int,
    current_day_of_week: int,
    time_of_day_matrix: dict | None,
    day_of_week_matrix: dict | None,
    profile_confidence: float,
) -> TemporalWeightResult:
    """Compute temporal weight for the current time context.

    Args:
        current_hour: hour of day (0-23)
        current_day_of_week: day of week (0=Mon, 6=Sun)
        time_of_day_matrix: from TemporalBehaviorProfile
        day_of_week_matrix: from TemporalBehaviorProfile
        profile_confidence: from TemporalBehaviorProfile

    Returns:
        TemporalWeightResult with weight and diagnostics
    """
    applicator = TemporalWeightApplicator()
    return applicator.compute_weight(
        current_hour=current_hour,
        current_day_of_week=current_day_of_week,
        time_of_day_matrix=time_of_day_matrix,
        day_of_week_matrix=day_of_week_matrix,
        profile_confidence=profile_confidence,
    )


def evaluate_recommendation_outcome(
    recommendation_id: int,
    user_id: int,
    recommendation_time: object,
    valence_at_recommendation: float,
    valence_at_evaluation: float | None,
    time_gap_hours: float,
    behavioral_completion: bool,
    evaluation_window: str = "24h",
) -> dict | None:
    """Evaluate outcome for a single recommendation.

    Args:
        recommendation_id: the recommendation to evaluate
        user_id: the user
        recommendation_time: when recommendation was made
        valence_at_recommendation: valence at recommendation time
        valence_at_evaluation: valence at evaluation time (None if no session)
        time_gap_hours: hours between recommendation and evaluation
        behavioral_completion: did user visit the place
        evaluation_window: "24h" or "7d"

    Returns:
        Dict with outcome evaluation data, or None if not due
    """
    from app.services.outcome_learning.outcome_evaluator import EvaluationCandidate

    evaluator = OutcomeEvaluator()

    if not evaluator.is_due(recommendation_time, window=evaluation_window):
        return None

    candidate = EvaluationCandidate(
        recommendation_id=recommendation_id,
        user_id=user_id,
        recommendation_time=recommendation_time,
        valence_at_recommendation=valence_at_recommendation,
        evaluation_window=evaluation_window,
    )

    result = evaluator.evaluate(
        candidate=candidate,
        valence_at_evaluation=valence_at_evaluation,
        time_gap_hours=time_gap_hours,
        behavioral_completion=behavioral_completion,
    )

    # Compute outcome score
    score = compute_outcome_score(
        recommendation_id=recommendation_id,
        emotion_delta=result.emotion_delta,
        stabilization_signal=result.stabilization_signal,
        behavioral_completion=result.behavioral_completion,
        evaluation_confidence=result.confidence,
    )

    return {
        "recommendation_id": recommendation_id,
        "emotion_delta": result.emotion_delta,
        "behavioral_completion": result.behavioral_completion,
        "confidence": result.confidence,
        "outcome_score": score.outcome_score,
        "evaluation_window": evaluation_window,
    }
