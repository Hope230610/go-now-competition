"""Session service — thin orchestrator.

Creates DB session, delegates all AI decisions to PipelineAdapter,
returns the response. No decision logic in this file.
"""

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import SessionStatus, InputMethod, FeedbackStatus
from app.enums.safety_level import SafetyLevel
from app.models import EmotionSnapshot
from app.repositories.emotion_session import EmotionSessionRepository
from app.repositories.recommendation import RecommendationRepository
from app.schemas.session import AnalyzeResponse, EmotionAnalysisResponse, ScenarioResponse
from app.schemas.feedback import PendingFeedbackContext
from app.services.pipeline_adapter import PipelineAdapter
from app.services.event_service import EventService
from app.services.safety_state import (
    load_safety_state,
    update_safety_state_on_crisis,
    check_and_decay_safety_state,
)

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Runtime Mode — single control point for pipeline output gating
# ---------------------------------------------------------------------------

class RuntimeMode:
    """Determines how the system should handle a pipeline result.

    This is the single control point that governs:
    - What gets persisted to DB
    - What events get emitted
    - What the API response contains
    - What the frontend displays
    """

    def __init__(
        self,
        label: str,
        *,
        allows_persistence: bool = True,
        allows_events: bool = True,
        is_crisis: bool = False,
    ):
        self.label = label
        self.allows_persistence = allows_persistence
        self.allows_events = allows_events
        self.is_crisis = is_crisis


def resolve_runtime_mode(
    *,
    crisis_detected: bool = False,
    safety_level: str = "none",
    budget_exceeded: bool = False,
    fallback_used: dict[str, bool] | None = None,
) -> RuntimeMode:
    """Pure function: pipeline result + safety state → runtime mode.

    Priority order:
    1. CRISIS_LOCK — crisis detected or safety level is LOCKED
    2. DEGRADED — budget exceeded
    3. FALLBACK — any step used fallback
    4. NORMAL — all clear
    """
    if crisis_detected or safety_level == SafetyLevel.LOCKED:
        return RuntimeMode(
            "crisis_lock",
            allows_persistence=False,
            allows_events=False,
            is_crisis=True,
        )

    if budget_exceeded:
        return RuntimeMode(
            "degraded",
            allows_persistence=True,
            allows_events=True,
        )

    if fallback_used and any(fallback_used.values()):
        return RuntimeMode(
            "fallback",
            allows_persistence=True,
            allows_events=True,
        )

    return RuntimeMode("normal")

# Crisis response template (same as CrisisDetector.get_crisis_response)
_CRISIS_RESPONSE = {
    "is_crisis": True,
    "hotlines": [
        {"name": "全国心理援助热线", "phone": "400-161-9995", "description": "24小时心理危机干预"},
        {"name": "北京心理危机研究与干预中心", "phone": "010-82951332", "description": "24小时心理危机干预"},
        {"name": "希望24热线", "phone": "400-821-1215", "description": "24小时生命教育与危机干预"},
    ],
    "message": "你现在的感受很重要。如果你正在经历困难时刻，请考虑联系专业的心理咨询师，他们可以提供更全面的支持。",
}


async def process_analyze_request(
    db: AsyncSession,
    *,
    user_id: int,
    device_id: str,
    text: str,
    user_lat: float | None = None,
    user_lng: float | None = None,
    user_city: str | None = None,
    request_id: str | None = None,
) -> AnalyzeResponse:
    """Full pipeline: text → spec-driven analysis → recommendation → response."""

    session_repo = EmotionSessionRepository(db)
    rec_repo = RecommendationRepository(db)
    trace_id = str(uuid.uuid4())
    log = logger.bind(trace_id=trace_id, request_id=request_id or "", device_id=device_id)

    # 0. Load safety state and check for LOCKED
    safety_state = await load_safety_state(db, device_id)
    await check_and_decay_safety_state(db, safety_state)

    if safety_state.safety_level == SafetyLevel.LOCKED:
        log.warning("safety.locked_short_circuit", device_id=device_id)
        # Create session but skip pipeline entirely
        session = await session_repo.create(
            user_id=user_id,
            trace_id=trace_id,
            correlation_id=trace_id,
            request_id=request_id,
        )
        await db.flush()
        await session_repo.update_status(session, SessionStatus.FAILED, "safety_locked")
        return AnalyzeResponse(
            session_id=str(session.public_id),
            emotion_analysis=EmotionAnalysisResponse(
                primary_emotion="unknown", intensity=5, confidence=0.0,
            ),
            scenario_reasoning=ScenarioResponse(
                scenario_type="locked", strategy="", time_context="", confidence=0.0,
            ),
            recommendations=[],
            motivation_message="",
            runtime_mode="crisis_lock",
            crisis_resources=_CRISIS_RESPONSE,
        )

    # 0b. Auto-abandon stale action sessions (fire-and-forget)
    try:
        from app.repositories.action_session import ActionSessionRepository
        from app.models.behavior.action_session import ActionState

        action_repo = ActionSessionRepository(db)
        active_session = await action_repo.get_active_by_user(user_id)
        if active_session and active_session.action_state in (
            ActionState.NAVIGATING.value,
            ActionState.DEPARTED.value,
        ):
            old_state = ActionState(active_session.action_state)
            await action_repo.transition_state(active_session, ActionState.ABANDONED)
            active_session.abandoned_at = datetime.now(timezone.utc)
            await db.flush()

            # Create abandonment behavior event
            try:
                from app.models.behavior.behavior_event import UserBehaviorEvent
                event = UserBehaviorEvent(
                    user_id=user_id,
                    session_id=active_session.emotion_session_id,
                    event_type="action_abandoned",
                    place_id=getattr(active_session, "place_id", None),
                    event_data={
                        "action_session_id": str(active_session.public_id),
                        "old_state": old_state.value,
                    },
                )
                db.add(event)
                await db.flush()

                # Recompute behavior state with abandonment signal
                from app.services.behavior.behavior_aggregator import BehaviorAggregator
                from app.repositories.behavior_state import BehaviorStateRepository
                state_dict = await BehaviorAggregator.compute(db, user_id)
                state_repo = BehaviorStateRepository(db)
                await state_repo.upsert(user_id, **state_dict)
                await db.flush()
            except Exception:
                pass

            log.info(
                "action.auto_abandoned",
                action_session_id=str(active_session.public_id),
                old_state=old_state.value,
            )
    except Exception as e:
        log.debug("action.auto_abandon.skipped", error=str(e))

    # 1. Create session
    session = await session_repo.create(
        user_id=user_id,
        trace_id=trace_id,
        correlation_id=trace_id,
        request_id=request_id,
    )
    await db.flush()
    log = log.bind(session_id=session.id)
    log.info("pipeline.started")

    # 1b. Retention funnel: detect return session (fire-and-forget)
    try:
        from datetime import timedelta
        from app.services.behavior_event_service import BehaviorEventService
        from app.models.infra.interaction_log import InteractionLog
        from sqlalchemy import select as sa_select

        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
        result = await db.execute(
            sa_select(InteractionLog)
            .where(
                InteractionLog.user_id == user_id,
                InteractionLog.event_type == "session_started",
                InteractionLog.created_at >= seven_days_ago,
            )
            .order_by(InteractionLog.created_at.desc())
            .limit(1)
        )
        last_session_event = result.scalar_one_or_none()
        if last_session_event:
            days_since = (datetime.now(timezone.utc) - last_session_event.created_at).days
            event_svc = BehaviorEventService(db)
            await event_svc.record_event(
                user_id=user_id,
                event_type="return_session",
                session_id=session.id,
                event_data={
                    "days_since_last_session": days_since,
                    "previous_session_id": str(last_session_event.session_id),
                },
            )
    except Exception as ret_err:
        logger.warning("session.return_session_event.failed", error=str(ret_err))

    # 2. Capture input snapshot
    snapshot = EmotionSnapshot(
        session_id=session.id,
        raw_input={"text": text},
        input_method=InputMethod.TEXT,
        language="zh-CN",
    )
    db.add(snapshot)
    await db.flush()

    try:
        await session_repo.update_status(session, SessionStatus.ANALYZING)

        # 3. Execute spec-bound pipeline via adapter
        adapter = PipelineAdapter()
        pipeline_result, response, context = await adapter.execute(
            db,
            user_id=user_id,
            text=text,
            user_lat=user_lat,
            user_lng=user_lng,
            user_city=user_city,
            session_id=session.id,
            session_public_id=str(session.public_id),
            trace_id=trace_id,
            emotion_session=session,
        )

        # 4. Resolve runtime mode — single control point
        mode = resolve_runtime_mode(
            crisis_detected=pipeline_result.crisis_detected,
            safety_level=safety_state.safety_level,
            budget_exceeded=session.budget_exceeded,
            fallback_used=context.fallback_used if context else None,
        )

        # Update session status
        if mode.is_crisis:
            await session_repo.update_status(session, SessionStatus.FAILED, "crisis_detected")
            log.warning("pipeline.crisis_detected", session_id=session.id, runtime_mode=mode.label)
            await update_safety_state_on_crisis(db, safety_state)
        elif mode.label in ("fallback", "degraded"):
            await session_repo.update_status(session, SessionStatus.COMPLETED)
            log.warning("pipeline.degraded", session_id=session.id, runtime_mode=mode.label)
        else:
            await session_repo.update_status(session, SessionStatus.COMPLETED)
            log.info("pipeline.completed", runtime_mode=mode.label)

        # Invalidate encouragement cache (new session changes user context)
        try:
            from app.services.encouragement_service import invalidate_encouragement_cache
            invalidate_encouragement_cache(user_id)
        except Exception:
            pass

        # Enrich response with runtime mode
        response.runtime_mode = mode.label
        if mode.is_crisis:
            response.crisis_resources = pipeline_result.crisis_response or _CRISIS_RESPONSE
        response.degraded = mode.label in ("fallback", "degraded")

        # P2: Check for pending feedback from previous session
        if not mode.is_crisis:
            pending = await rec_repo.get_pending_feedback(user_id)
            if pending and pending.items:
                item = pending.items[0]  # first (primary) recommendation item
                hours_since = (
                    datetime.now(timezone.utc) - pending.created_at
                ).total_seconds() / 3600 if pending.created_at else 0
                response.pending_feedback = PendingFeedbackContext(
                    session_id=str(pending.session.public_id),
                    recommendation_item_id=str(item.public_id),
                    title=item.reason[:50] if item.reason else "",
                    location_name="",
                    completed_at=pending.created_at.isoformat() if pending.created_at else "",
                    hours_since=round(hours_since, 1),
                )

        # P2: Record delivery event (gated by runtime mode)
        if mode.allows_events and not mode.is_crisis:
            event_service = EventService(db)
            await event_service.ingest_event(
                session_id=session.id,
                user_id=user_id,
                trace_id=trace_id,
                event_type="recommendation_delivered",
                event_data={"item_count": len(response.recommendations)},
            )

        # Emit structured observability log
        log.info(
            "pipeline.runtime_mode",
            runtime_mode=mode.label,
            crisis_detected=pipeline_result.crisis_detected,
            budget_exceeded=session.budget_exceeded,
            fallback_used=context.fallback_used if context else {},
            safety_level=safety_state.safety_level,
        )

        return response

    except Exception as e:
        log.error("pipeline.failed", error=str(e), error_type=type(e).__name__)
        raise
