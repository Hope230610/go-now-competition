"""Circulation stage: delayed outcome evaluation.

Scans PendingEvaluation records where the evaluation window has elapsed,
executes outcome scoring, creates OutcomeEvaluationRecord and RewardSignal.

Expects in context:
- pending_evaluations: list[dict] with recommendation_item_id, user_id,
  valence_at_recommendation, evaluation_window, created_at, behavior_events

Failure: skip, retry next cycle.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob
from app.services.reward_computer import RewardComputer

# Batch limit per cycle
MAX_EVALUATIONS_PER_CYCLE = 50


async def delayed_outcome_evaluation_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Process delayed outcome evaluations and compute reward signals."""
    pending_evaluations = context.get("delayed_pending_evaluations", [])
    if not pending_evaluations:
        return None

    from app.services.outcome_learning.outcome_evaluator import OutcomeEvaluator
    from app.services.outcome_learning.behavioral_completion_detector import detect_completion
    from app.services.outcome_learning.emotion_outcome_scorer import compute_outcome_score
    from app.services.outcome_learning.outcome_confidence_decay import compute_evaluation_confidence

    evaluator = OutcomeEvaluator()
    computer = RewardComputer()
    results = []

    for eval_data in pending_evaluations[:MAX_EVALUATIONS_PER_CYCLE]:
        rec_item_id = eval_data.get("recommendation_item_id")
        rec_time = eval_data.get("created_at")
        window = eval_data.get("evaluation_window", "24h")

        if not evaluator.is_due(rec_time, window=window):
            continue

        # Check behavioral completion
        behavior_events = eval_data.get("behavior_events", [])
        visit_time = None
        visited_place_id = None
        for evt in behavior_events:
            if evt.get("event_type") in ("route_clicked", "app_reopened"):
                visit_time = evt.get("timestamp")
                visited_place_id = evt.get("place_id")
                break

        behavioral_completion = detect_completion(
            recommendation_time=rec_time,
            visit_time=visit_time,
            recommended_place_id=eval_data.get("place_id"),
            visited_place_id=visited_place_id,
        )

        # Compute confidence
        follow_up_time = eval_data.get("follow_up_session_time")
        confidence = compute_evaluation_confidence(
            evaluation_time=None,
            follow_up_time=follow_up_time,
        )

        # Compute outcome score
        valence_at_recommendation = eval_data.get("valence_at_recommendation", 0.0)
        valence_at_evaluation = eval_data.get("valence_at_evaluation")
        emotion_delta = 0.0
        if valence_at_evaluation is not None:
            emotion_delta = valence_at_evaluation - valence_at_recommendation

        outcome = compute_outcome_score(
            recommendation_id=rec_item_id,
            emotion_delta=emotion_delta,
            stabilization_signal=eval_data.get("stabilization_signal", False),
            behavioral_completion=behavioral_completion,
            evaluation_confidence=confidence,
        )

        # Compute reward signal
        signals = {
            "route_clicked": behavioral_completion,
            "recommendation_dismissed": any(
                e.get("event_type") == "recommendation_dismissed" for e in behavior_events
            ),
            "rapid_close": any(
                e.get("event_type") == "rapid_close" for e in behavior_events
            ),
            "favorite_added": any(
                e.get("event_type") == "favorite_added" for e in behavior_events
            ),
        }
        reward = computer.compute(
            signals=signals,
            valence_delta=emotion_delta,
            confidence=confidence,
        )

        results.append({
            "recommendation_item_id": rec_item_id,
            "user_id": eval_data.get("user_id"),
            "emotion_delta": emotion_delta,
            "behavioral_completion": behavioral_completion,
            "stabilization_signal": outcome.stabilization_signal if hasattr(outcome, "stabilization_signal") else None,
            "confidence": confidence,
            "evaluation_window": window,
            "reward_score": reward.reward_score,
            "component_signals": reward.component_signals,
        })

    context["delayed_evaluation_results"] = results
    return results
