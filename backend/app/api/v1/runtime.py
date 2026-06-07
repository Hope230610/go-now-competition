"""Runtime Observatory API endpoints — health, loops, replay, diversity, drift."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.runtime import (
    ReplayResponse,
    ReplayItem,
    RuntimeHealthResponse,
    RuntimeLoopsResponse,
    RuntimeDiversityResponse,
    RuntimeDriftResponse,
    LoopSignalResponse,
    RecurrenceSignalResponse,
    CascadeSignalResponse,
    DecaySignalResponse,
    OrchestrationMetricsResponse,
    BatchReplayRequest,
    BatchReplayResponse,
    BatchReplayItemResult,
    ReplayDeltaResponse,
)

router = APIRouter()


@router.get("/health", response_model=RuntimeHealthResponse)
async def runtime_health(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return runtime health summary with degradation signals."""
    user_id = request.state.user_id
    from app.services.runtime.observatory import compute_health_score

    health = await compute_health_score(db, user_id)

    return RuntimeHealthResponse(
        health_score=health.health_score,
        is_healthy=health.is_healthy,
        degradation_signals=health.degradation_signals,
        diversity_entropy=health.diversity_entropy,
        recommendation_loops=[
            LoopSignalResponse(
                archetype=loop.archetype,
                session_count=loop.session_count,
                severity=loop.severity,
            )
            for loop in health.recommendation_loops
        ],
        emotional_recurrence=RecurrenceSignalResponse(
            emotion=health.emotional_recurrence.emotion,
            consecutive_sessions=health.emotional_recurrence.consecutive_sessions,
            unresolved=health.emotional_recurrence.unresolved,
        ) if health.emotional_recurrence else None,
        fatigue_cascade=CascadeSignalResponse(
            fatigue_trend=health.fatigue_cascade.fatigue_trend,
            success_trend=health.fatigue_cascade.success_trend,
            consecutive_rising_fatigue=health.fatigue_cascade.consecutive_rising_fatigue,
        ) if health.fatigue_cascade else None,
        motivation_decay=DecaySignalResponse(
            satisfaction_trend=health.motivation_decay.satisfaction_trend,
            decline_percentage=health.motivation_decay.decline_percentage,
            window_size=health.motivation_decay.window_size,
        ) if health.motivation_decay else None,
    )


@router.get("/loops", response_model=RuntimeLoopsResponse)
async def runtime_loops(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return detected recommendation loops."""
    user_id = request.state.user_id
    from app.services.runtime.observatory import detect_recommendation_loops

    loops = await detect_recommendation_loops(db, user_id)

    return RuntimeLoopsResponse(
        loops=[
            LoopSignalResponse(
                archetype=loop.archetype,
                session_count=loop.session_count,
                severity=loop.severity,
            )
            for loop in loops
        ],
        total_sessions_analyzed=10,  # matches default window
    )


@router.post("/replay/batch", response_model=BatchReplayResponse)
async def runtime_replay_batch(
    body: BatchReplayRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Batch replay across multiple sessions with user isolation."""
    from app.services.runtime.replay import assemble_replay

    user_id = request.state.user_id
    results: list[BatchReplayItemResult] = []
    success_count = 0
    not_found_count = 0

    for sid in body.session_ids:
        replay = await assemble_replay(db, sid)

        if replay is None:
            results.append(BatchReplayItemResult(
                session_id=sid, status="not_found",
            ))
            not_found_count += 1
            continue

        # Enforce user isolation
        if replay.user_id is not None and replay.user_id != user_id:
            results.append(BatchReplayItemResult(
                session_id=sid, status="forbidden",
            ))
            not_found_count += 1
            continue

        results.append(BatchReplayItemResult(
            session_id=sid,
            status="success",
            replay=ReplayResponse(
                session_id=replay.session_id,
                user_id=replay.user_id,
                primary_emotion=replay.primary_emotion,
                secondary_emotion=replay.secondary_emotion,
                emotion_intensity=replay.emotion_intensity,
                emotion_confidence=replay.emotion_confidence,
                behavior_state=replay.behavior_state,
                momentum=replay.momentum,
                resistance_level=replay.resistance_level,
                activation_capacity=replay.activation_capacity,
                fatigue_level=replay.fatigue_level,
                success_signal=replay.success_signal,
                policy=replay.policy,
                policy_source=replay.policy_source,
                strength=replay.strength,
                freshness_repetition_penalty=replay.freshness_repetition_penalty,
                freshness_diversity_boost=replay.freshness_diversity_boost,
                freshness_novelty_weight=replay.freshness_novelty_weight,
                freshness_score=replay.freshness_score,
                recommendation_items=[
                    ReplayItem(
                        ranking_position=item["ranking_position"],
                        emotion_match_score=item.get("emotion_match_score"),
                        scenario_fit_score=item.get("scenario_fit_score"),
                        confidence=item.get("confidence"),
                        location_name=item.get("location_name"),
                        activity_type=item.get("activity_type"),
                        space_archetype=item.get("space_archetype"),
                        scoring_breakdown=item.get("scoring_breakdown", {}),
                    )
                    for item in replay.recommendation_items
                ],
                scoring_components=replay.scoring_components,
                went_outcome=replay.went_outcome,
                satisfaction=replay.satisfaction,
                mood_after=replay.mood_after,
                feedback_at=replay.feedback_at,
                pipeline_path=replay.pipeline_path,
                strategy_used=replay.strategy_used,
                total_items=replay.total_items,
            ),
        ))
        success_count += 1

    return BatchReplayResponse(
        results=results,
        total=len(body.session_ids),
        success_count=success_count,
        not_found_count=not_found_count,
    )


@router.get("/replay/{session_id}", response_model=ReplayResponse)
async def runtime_replay(
    session_id: int,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return full recommendation lifecycle replay for a session."""
    from app.services.runtime.replay import assemble_replay

    replay = await assemble_replay(db, session_id)

    if replay is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return ReplayResponse(
        session_id=replay.session_id,
        user_id=replay.user_id,
        primary_emotion=replay.primary_emotion,
        secondary_emotion=replay.secondary_emotion,
        emotion_intensity=replay.emotion_intensity,
        emotion_confidence=replay.emotion_confidence,
        behavior_state=replay.behavior_state,
        momentum=replay.momentum,
        resistance_level=replay.resistance_level,
        activation_capacity=replay.activation_capacity,
        fatigue_level=replay.fatigue_level,
        success_signal=replay.success_signal,
        policy=replay.policy,
        policy_source=replay.policy_source,
        strength=replay.strength,
        freshness_repetition_penalty=replay.freshness_repetition_penalty,
        freshness_diversity_boost=replay.freshness_diversity_boost,
        freshness_novelty_weight=replay.freshness_novelty_weight,
        freshness_score=replay.freshness_score,
        recommendation_items=[
            ReplayItem(
                ranking_position=item["ranking_position"],
                emotion_match_score=item.get("emotion_match_score"),
                scenario_fit_score=item.get("scenario_fit_score"),
                confidence=item.get("confidence"),
                location_name=item.get("location_name"),
                activity_type=item.get("activity_type"),
                space_archetype=item.get("space_archetype"),
                scoring_breakdown=item.get("scoring_breakdown", {}),
            )
            for item in replay.recommendation_items
        ],
        scoring_components=replay.scoring_components,
        went_outcome=replay.went_outcome,
        satisfaction=replay.satisfaction,
        mood_after=replay.mood_after,
        feedback_at=replay.feedback_at,
        pipeline_path=replay.pipeline_path,
        strategy_used=replay.strategy_used,
        total_items=replay.total_items,
    )


@router.get("/replay/{session_id}/delta", response_model=ReplayDeltaResponse)
async def runtime_replay_delta(
    session_id: int,
    request: Request,
    baseline: str | None = None,
    target: str | None = None,
    db: AsyncSession = Depends(get_async_session),
):
    """Return delta between two replay timestamps for a session.

    Placeholder: returns current replay state with zero deltas until
    timestamp-based historical replay is implemented.
    """
    from app.services.runtime.replay import assemble_replay

    replay = await assemble_replay(db, session_id)

    if replay is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # Enforce user isolation
    user_id = request.state.user_id
    if replay.user_id is not None and replay.user_id != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")

    return ReplayDeltaResponse(
        session_id=session_id,
        baseline_timestamp=baseline,
        target_timestamp=target,
        scoring_deltas={},
        archetype_changed=False,
        recommendation_diff={},
    )


@router.get("/diversity", response_model=RuntimeDiversityResponse)
async def runtime_diversity(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return diversity metrics."""
    user_id = request.state.user_id
    from app.services.runtime.freshness import (
        compute_diversity_entropy,
        _get_recent_activity_types,
    )
    from collections import Counter

    activity_types = await _get_recent_activity_types(db, user_id)
    entropy = compute_diversity_entropy(activity_types)
    distribution = dict(Counter(activity_types))

    return RuntimeDiversityResponse(
        diversity_entropy=round(entropy, 4),
        place_type_distribution=distribution,
        trend="stable",
    )


@router.get("/drift", response_model=RuntimeDriftResponse)
async def runtime_drift(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return prompt drift indicators."""
    user_id = request.state.user_id
    from sqlalchemy import select
    from app.models.runtime.prompt_drift_snapshot import PromptDriftSnapshot

    result = await db.execute(
        select(PromptDriftSnapshot)
        .where(PromptDriftSnapshot.user_id == user_id)
        .order_by(PromptDriftSnapshot.recorded_at.desc())
        .limit(10)
    )
    snapshots = list(result.scalars().all())

    drift_count = sum(1 for s in snapshots if s.is_drift)
    total = len(snapshots)
    stability = 1.0 - (drift_count / total) if total > 0 else 1.0

    return RuntimeDriftResponse(
        prompt_stability_score=round(stability, 4),
        recent_snapshots=[
            {
                "session_id": s.session_id,
                "prompt_hash": s.prompt_hash[:16],
                "is_drift": s.is_drift,
                "recorded_at": s.recorded_at.isoformat() if s.recorded_at else None,
            }
            for s in snapshots
        ],
        drift_detected=drift_count > 0,
    )


@router.get("/orchestration", response_model=OrchestrationMetricsResponse)
async def orchestration_metrics(
    request: Request,
):
    """Return behavioral orchestration metrics (P3.3)."""
    from app.services.orchestration.orchestrator import BehaviorRuntimeOrchestrator
    orchestrator = BehaviorRuntimeOrchestrator()

    return OrchestrationMetricsResponse(
        circulation_success_rate=1.0,
        avg_circulation_latency_ms=0.0,
        active_loop_count=0,
        governance_block_rate=0.0,
        queue_depth=orchestrator.queue_depth,
        in_flight_count=orchestrator.in_flight_count,
    )


# ---------------------------------------------------------------------------
# P3-C: Governance State Observability
# ---------------------------------------------------------------------------

@router.get("/governance/state/{target_user_id}")
async def governance_state(
    target_user_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Return current governance state for a user.

    Shows: runtime state, capabilities, last evaluation, shadow status.
    For operational observability only — not user-facing.
    """
    from app.repositories.governance_repository import GovernanceRepository
    from app.services.governance.metrics import get_governance_metrics

    repo = GovernanceRepository(db)
    state = await repo.get_capability_state(target_user_id)

    if state is None:
        return {
            "user_id": target_user_id,
            "runtime_state": "ACTIVE",
            "capabilities": {
                "LEARN": True, "WRITE_POLICY": True, "PERSONALIZE": True,
                "EXPERIMENT": True, "MEMORY_MUTATION": True,
            },
            "source": "default",
            "metrics": get_governance_metrics().to_dict(),
        }

    return {
        "user_id": target_user_id,
        "runtime_state": state.runtime_state,
        "capabilities": state.capabilities,
        "risk_snapshot": state.risk_snapshot,
        "proposed_runtime": state.proposed_runtime,
        "active_runtime": state.active_runtime,
        "last_evaluation_at": state.last_governance_evaluation_at.isoformat()
        if state.last_governance_evaluation_at else None,
        "valid_until": state.valid_until.isoformat() if state.valid_until else None,
        "recovery_started_at": state.recovery_started_at.isoformat()
        if state.recovery_started_at else None,
        "metrics": get_governance_metrics().to_dict(),
    }
