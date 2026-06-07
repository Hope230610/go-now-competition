"""Circulation stage: behavioral outcome evaluation.

Evaluates recommendation outcomes at 24h and 7-day windows.
Also evaluates action completion from action lifecycle events.
Creates attribution records linking outcomes to experiment variants.
Failure: skip, retry next cycle.
"""

from __future__ import annotations

import structlog
from typing import Any

from app.services.orchestration.circulation_job import CirculationJob

logger = structlog.get_logger(__name__)

# MBAL: Action events that constitute positive outcome
_ACTION_COMPLETION_EVENTS = frozenset({"arrival_confirmed", "delayed_reflection"})
_ACTION_PARTIAL_EVENTS = frozenset({"departure_started", "navigation_opened"})


async def outcome_evaluation_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Evaluate recommendation outcomes and create attribution records."""
    from app.core.config import get_settings

    # MBAL: Evaluate action completion from action events
    action_result = _evaluate_action_completion(context)
    if action_result:
        context.setdefault("outcome_evaluations", []).append(action_result)

    pending_evaluations = context.get("pending_evaluations", [])
    if not pending_evaluations:
        return context.get("outcome_evaluations", [action_result] if action_result else None)

    from app.services.outcome_learning.outcome_evaluator import OutcomeEvaluator
    from app.services.outcome_learning.emotion_outcome_scorer import compute_outcome_score

    evaluator = OutcomeEvaluator()
    results = context.get("outcome_evaluations", [])
    if action_result:
        results = [action_result]

    for eval_data in pending_evaluations:
        if not evaluator.is_due(
            eval_data.get("recommendation_time"),
            window=eval_data.get("evaluation_window", "24h"),
        ):
            continue

        score = compute_outcome_score(
            recommendation_id=eval_data["recommendation_id"],
            emotion_delta=eval_data.get("emotion_delta", 0.0),
            stabilization_signal=eval_data.get("stabilization_signal", False),
            behavioral_completion=eval_data.get("behavioral_completion", False),
            evaluation_confidence=eval_data.get("confidence", 0.0),
        )
        results.append({
            "recommendation_id": eval_data["recommendation_id"],
            "outcome_score": score.outcome_score,
            "evaluation_window": eval_data.get("evaluation_window", "24h"),
        })

        # Attribution: link outcome to experiment variant (Behavioral Experiment Runtime v1)
        if get_settings().EXPERIMENT_ATTRIBUTION_ENABLED:
            try:
                await _create_attribution(context, eval_data, score)
            except Exception as attr_err:
                logger.warning(
                    "outcome_evaluation.attribution.failed",
                    recommendation_id=eval_data.get("recommendation_id"),
                    error=str(attr_err),
                )

    context["outcome_evaluations"] = results
    return results


def _evaluate_action_completion(context: dict[str, Any]) -> dict | None:
    """Evaluate action completion from action lifecycle events in the intake.

    Returns an outcome dict if action events are present, None otherwise.
    """
    events = context.get("intake_events", [])
    action_events = [
        e for e in events
        if hasattr(e, "event_type") and (
            e.event_type in _ACTION_COMPLETION_EVENTS
            or e.event_type in _ACTION_PARTIAL_EVENTS
        )
    ]

    if not action_events:
        return None

    event_types = [e.event_type for e in action_events]
    is_complete = any(et in _ACTION_COMPLETION_EVENTS for et in event_types)
    is_partial = any(et in _ACTION_PARTIAL_EVENTS for et in event_types)

    # Score: 1.0 for completion, 0.5 for partial (departure only), 0.0 for abandon
    if is_complete:
        action_score = 1.0
    elif is_partial:
        action_score = 0.5
    else:
        action_score = 0.0

    return {
        "type": "action_completion",
        "action_score": action_score,
        "event_types": event_types,
        "is_complete": is_complete,
        "confidence": min(len(action_events) / 3.0, 1.0),
    }


async def _create_attribution(context: dict[str, Any], eval_data: dict, score: Any) -> None:
    """Create attribution record linking outcome evaluation to experiment exposure."""
    from sqlalchemy import select

    from app.models.experiment.exposure_record import ExposureRecord
    from app.services.experiment.attribution_service import AttributionService

    db = context.get("db")
    if db is None:
        return

    session_id = eval_data.get("session_id") or context.get("session_id")
    if not session_id:
        return

    # Find the exposure record for this session
    result = await db.execute(
        select(ExposureRecord).where(ExposureRecord.session_id == session_id)
    )
    exposure = result.scalar_one_or_none()
    if not exposure:
        return

    # Get the outcome evaluation record ID if available
    outcome_eval_id = eval_data.get("outcome_evaluation_record_id", 0)
    if not outcome_eval_id:
        return

    attr_service = AttributionService(db)
    await attr_service.create_attribution(
        exposure_record_id=exposure.id,
        outcome_evaluation_record_id=outcome_eval_id,
        experiment_definition_id=exposure.experiment_definition_id,
        variant_name=exposure.variant_name,
        dimension=eval_data.get("dimension", "unknown"),
        evaluation_window=eval_data.get("evaluation_window", "24h"),
        evaluation_confidence=eval_data.get("confidence", 0.0),
    )
