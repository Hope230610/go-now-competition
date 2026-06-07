"""InterventionScheduler — background task that evaluates active sessions.

Ticks every 60 seconds. For each active ActionSession, evaluates
intervention timing rules and sets pending_intervention + resume_priority
for delivery on next user app resume.

Idempotent: does not overwrite existing pending_intervention (unless consumed).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import AsyncSessionLocal
from app.models.behavior.action_session import ActionSession, ActionState
from app.services.behavior.action_intervention import (
    ActionInterventionType,
    evaluate_action_intervention,
)

logger = structlog.get_logger(__name__)

_TICK_INTERVAL_SECONDS = 60
_MAX_SESSION_AGE_HOURS = 24


async def _evaluate_single_session(session: ActionSession) -> tuple[str | None, float | None]:
    """Evaluate one active session and return (intervention_type, resume_priority).

    Returns (None, None) if no intervention should be set.
    """
    now = datetime.now(timezone.utc)

    # Silence: session too old
    if session.navigation_opened_at and (
        now - session.navigation_opened_at
    ) > timedelta(hours=_MAX_SESSION_AGE_HOURS):
        return None, None

    # Determine what intervention type is warranted
    intervention_type = None

    if session.action_state == ActionState.NAVIGATING.value:
        if session.navigation_opened_at:
            elapsed_h = (now - session.navigation_opened_at).total_seconds() / 3600
            if elapsed_h >= 10 / 60:  # 10 minutes
                intervention_type = ActionInterventionType.DEPARTURE_HESITATION.value

    elif session.action_state == ActionState.ABANDONED.value:
        if session.abandoned_at:
            elapsed_h = (now - session.abandoned_at).total_seconds() / 3600
            if elapsed_h >= 2.0:
                intervention_type = ActionInterventionType.ABANDONMENT_RECOVERY.value

    elif session.action_state == ActionState.ARRIVED.value:
        # Check reflection status
        meta = session.metadata_ or {}
        has_reflection = (
            "reflection_text" in meta
            or session.reflected_at is not None
        )
        if not has_reflection:
            ref_time = session.arrival_confirmed_at or session.last_active_at
            if ref_time:
                elapsed_h = (now - ref_time).total_seconds() / 3600
                if elapsed_h >= 0.5:  # 30 minutes
                    intervention_type = ActionInterventionType.ARRIVAL_REFLECTION.value

    if intervention_type is None:
        return None, None

    # Compute resume priority
    if intervention_type == ActionInterventionType.ARRIVAL_REFLECTION.value:
        resume_priority = 0.0  # P0
    elif intervention_type == ActionInterventionType.DEPARTURE_HESITATION.value:
        resume_priority = 0.5  # P1
    else:
        resume_priority = 0.8  # P2

    return intervention_type, resume_priority


def generate_intervention_copy(
    intervention_type: str,
    place_name: str | None,
    minutes_since: int,
) -> str:
    """Generate intervention copy text per tone constraints.

    Gentle for departure, non-guilt for abandonment, warm for reflection.
    """
    if not place_name:
        return "上次那次出行还没结束，你想继续吗？"

    hours = minutes_since / 60
    time_desc = f"{int(hours)}小时" if hours >= 1 else f"{minutes_since}分钟"

    templates = {
        "departure_hesitation": {
            "gentle_no_urgency": f"上次你说想去{place_name}，已经过了{time_desc}了。不着急，准备好了再说。",
        },
        "abandonment_recovery": {
            "non_guilt": f"上次出门没走成也没事，{place_name}还在那里，随时可以。",
        },
        "arrival_reflection": {
            "warm_curious": f"上次去{place_name}，现在感觉怎么样？想说说吗？",
        },
        "next_day_continuation": {
            "soft_contextual": f"昨天提到{place_name}，今天感觉如何？",
        },
    }

    type_templates = templates.get(intervention_type, {})
    if type_templates:
        return list(type_templates.values())[0]
    return f"上次关于{place_name}的出行还没结束。"


async def evaluate_active_sessions(db: AsyncSession) -> int:
    """Evaluate all active sessions and set pending interventions.

    Returns count of interventions set.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=_MAX_SESSION_AGE_HOURS)

    active_states = {
        ActionState.NAVIGATING.value,
        ActionState.DEPARTED.value,
        ActionState.ARRIVED.value,
        ActionState.ABANDONED.value,
    }

    stmt = (
        select(ActionSession)
        .where(
            ActionSession.action_state.in_(active_states),
            ActionSession.created_at >= cutoff,
        )
        .order_by(ActionSession.created_at.desc())
    )
    result = await db.execute(stmt)
    sessions = result.scalars().all()

    interventions_set = 0
    sessions_skipped = 0

    for session in sessions:
        # Idempotency: skip if intervention already pending (not consumed)
        if session.pending_intervention is not None:
            sessions_skipped += 1
            continue

        intervention_type, resume_priority = await _evaluate_single_session(session)

        if intervention_type is None:
            sessions_skipped += 1
            continue

        # Set pending intervention on the session
        session.pending_intervention = intervention_type
        session.resume_priority = resume_priority
        session.last_active_at = now
        interventions_set += 1

        logger.debug(
            "scheduler.intervention_set",
            session_id=str(session.public_id),
            intervention_type=intervention_type,
            priority=resume_priority,
            place_name=session.place_name,
        )

    if interventions_set > 0 or sessions_skipped > 0:
        await db.flush()

    logger.info(
        "scheduler.tick.completed",
        sessions_evaluated=len(sessions),
        interventions_set=interventions_set,
        sessions_skipped=sessions_skipped,
    )

    return interventions_set


async def _scheduler_loop():
    """Main scheduler loop — ticks every 60 seconds."""
    from app.db import AsyncSessionLocal

    logger.info("scheduler.loop.started")

    while True:
        try:
            async with AsyncSessionLocal() as db:
                await evaluate_active_sessions(db)
                await db.commit()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("scheduler.tick.error")
        await asyncio.sleep(_TICK_INTERVAL_SECONDS)


# Module-level reference for lifespan management
_scheduler_task: asyncio.Task | None = None


def start_scheduler() -> asyncio.Task:
    """Start the intervention scheduler as a background task."""
    global _scheduler_task
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(_scheduler_loop())
        logger.info("scheduler.task_started")
    return _scheduler_task


def stop_scheduler():
    """Stop the intervention scheduler."""
    global _scheduler_task
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()
        logger.info("scheduler.task_stopped")
    _scheduler_task = None