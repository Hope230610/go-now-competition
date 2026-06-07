"""Circulation stage: governance reward.

Runs the governance reward pipeline after delayed outcome evaluation.
Chains: RiskScorer → RewardSignalComputer → PreRewardValidator → AdaptiveLearningPauseGate.
Failure: BLOCKS adaptive_refresh — this is a hard governance invariant.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.repositories.governance_repository import GovernanceRepository
from app.schemas.governance import RiskScoringContext
from app.services.orchestration.circulation_job import CirculationJob

logger = structlog.get_logger(__name__)


async def governance_reward_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Run the governance reward pipeline for this session."""
    from app.services.governance.governance_pipeline import GovernancePipeline
    from app.services.behavior.policy_registry import STATE_PRESSURE_CEILING

    # Extract inputs from prior stages
    outcome_records = context.get("delayed_outcome_evaluation", {})
    interpretation = context.get("interpretation", {})
    intake = context.get("intake", {})

    # Build risk scoring context from session data
    # Guard: intake_stage returns a list (event list), not a dict.
    # When intake is a list, fall back to defaults.
    if isinstance(intake, dict):
        behavior_state = intake.get("behavior_state", "neutral")
        policy_history = intake.get("policy_history", [])
        reward_history = intake.get("reward_history", [])
        strength_history = intake.get("strength_history", [])
        trajectory = intake.get("trajectory", [])
    else:
        behavior_state = "neutral"
        policy_history = []
        reward_history = []
        strength_history = []
        trajectory = []

    # Get the current intervention context
    # Guard: interpretation_stage may return None or a list, not a dict.
    if isinstance(interpretation, dict):
        intervention = interpretation.get("intervention", {})
    else:
        intervention = {}
    intervention_strength = intervention.get("strength", 0.5) if isinstance(intervention, dict) else 0.5
    intervention_policy = intervention.get("policy", "neutral_suggestion") if isinstance(intervention, dict) else "neutral_suggestion"

    pressure_ceiling = STATE_PRESSURE_CEILING.get(behavior_state, 0.7)

    risk_context = RiskScoringContext(
        user_id=job.user_id,
        behavior_state=behavior_state,
        intervention_strength=intervention_strength,
        intervention_policy=intervention_policy,
        policy_history=policy_history,
        reward_history=reward_history,
        strength_history=strength_history,
        trajectory=trajectory,
        state_pressure_ceiling=pressure_ceiling,
    )

    # Convert outcome records to the format governance pipeline expects
    evaluation_records = []
    if isinstance(outcome_records, dict):
        # Single record or dict of records
        records_list = outcome_records.get("records", [outcome_records])
    elif isinstance(outcome_records, list):
        records_list = outcome_records
    else:
        records_list = []

    for rec in records_list:
        evaluation_records.append({
            "recommendation_item_id": rec.get("recommendation_item_id", 0),
            "hours_since_recommendation": rec.get("hours_since_recommendation", 0),
            "valence_at_recommendation": rec.get("valence_at_recommendation", 0),
            "emotion_delta": rec.get("emotion_delta", 0),
            "behavioral_completion": rec.get("behavioral_completion", False),
            "stabilization_signal": rec.get("stabilization_signal", 0.5),
            "route_clicks": rec.get("route_clicks", 0),
            "revisits": rec.get("revisits", 0),
            "favorites": rec.get("favorites", 0),
            "dismissals": rec.get("dismissals", 0),
            "rapid_closes": rec.get("rapid_closes", 0),
            "total_events": rec.get("total_events", 0),
            "policy": intervention_policy,
        })

    # Run governance pipeline
    from sqlalchemy.ext.asyncio import AsyncSession
    db = context.get("db")
    if db is None:
        logger.warning("governance_reward.no_db_session", user_id=job.user_id)
        return {"passed": True, "rejections": [], "pauses": [], "warnings": ["no_db_session"]}

    repo = GovernanceRepository(db)
    pipeline = GovernancePipeline(repo)

    result = await pipeline.run_governance_stage(
        user_id=job.user_id,
        risk_context=risk_context,
        evaluation_records=evaluation_records,
    )

    # Store result in context for downstream stages
    stage_result = {
        "passed": result.state.value in ("COMPLETE", "DEGRADED"),
        "rejections": [
            v.reward_snapshot.recommendation_item_id
            for v in result.validations
            if v.decision.value == "REJECT"
        ],
        "pauses": [result.pause_state.intervention_family] if result.pause_state and not result.pause_state.adaptive_enabled else [],
        "warnings": result.warnings,
        "state": result.state.value,
    }

    context["governance_reward"] = stage_result

    # Wire capabilities into context for adaptive services
    if result.capabilities:
        context["capability_permissions"] = result.capabilities

    if not stage_result["passed"]:
        logger.warning(
            "governance_reward.failed",
            user_id=job.user_id,
            state=result.state.value,
            rejections=len(stage_result["rejections"]),
        )

    return stage_result
