"""ReentryEngine — detects unresolved action sessions on app resume.

Prioritizes sessions for re-entry prompting:
  P0 = reflection pending (ARRIVED, no reflection)
  P1 = departure unconfirmed (NAVIGATING, >10min)
  P2 = abandonment risk (any active, >2h since last activity)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState

logger = structlog.get_logger(__name__)

_MAX_SESSION_AGE_HOURS = 24
_MAX_DISMISSALS = 3
_DEPARTURE_HESITATION_MINUTES = 10
_ABANDONMENT_RISK_HOURS = 2

_ACTIVE_STATES = {
    ActionState.NAVIGATING.value,
    ActionState.DEPARTED.value,
    ActionState.ARRIVED.value,
}

_PRIORITY_LABEL = {0: "P0", 1: "P1", 2: "P2"}


def _compute_priority(
    state: str,
    navigation_opened_at: datetime | None,
    last_active_at: datetime | None,
    reflected_at: datetime | None,
) -> tuple[int, float]:
    """Compute (priority_level, priority_score) for an action session.

    priority_level: 0=highest, 2=lowest
    priority_score: 0.0-1.0 within level for ordering
    """
    now = datetime.now(timezone.utc)

    # P0: ARRIVED without reflection
    if state == ActionState.ARRIVED.value and reflected_at is None:
        elapsed_hours = 0.0
        arrival_ref = last_active_at or navigation_opened_at
        if arrival_ref:
            elapsed_hours = (now - arrival_ref).total_seconds() / 3600
        score = min(1.0, elapsed_hours / 2.0)  # higher score = waiting longer
        return 0, round(score, 3)

    # P1: NAVIGATING > 10min without departure
    if state == ActionState.NAVIGATING.value:
        if navigation_opened_at and (
            now - navigation_opened_at
        ) > timedelta(minutes=_DEPARTURE_HESITATION_MINUTES):
            elapsed_hours = (now - navigation_opened_at).total_seconds() / 3600
            score = min(1.0, elapsed_hours / 4.0)
            return 1, round(score, 3)

    # P2: any active > 2h since last activity
    reference_time = last_active_at or navigation_opened_at
    if reference_time and (now - reference_time) > timedelta(hours=_ABANDONMENT_RISK_HOURS):
        elapsed_hours = (now - reference_time).total_seconds() / 3600
        score = min(1.0, elapsed_hours / 24.0)
        return 2, round(score, 3)

    # No priority — session is still within normal windows
    return 2, 0.0


def _is_suppressed(action_session: ActionSession) -> bool:
    """Check if re-entry prompts should be suppressed for this session."""
    meta = action_session.metadata_ or {}
    dismissal_count = meta.get("reentry_dismissal_count", 0)
    return dismissal_count >= _MAX_DISMISSALS


async def get_unresolved_sessions(
    user_id: int,
    db: AsyncSession,
) -> list[dict]:
    """Get unresolved action sessions for re-entry prompting.

    Returns list of dicts with session context, ordered by priority.
    Excludes sessions >24h old, suppressed (3+ dismissals), and terminal states.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=_MAX_SESSION_AGE_HOURS)

    stmt = (
        select(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state.in_(_ACTIVE_STATES),
            ActionSession.created_at >= cutoff,
        )
        .order_by(ActionSession.created_at.desc())
    )
    result = await db.execute(stmt)
    sessions = result.scalars().all()

    unresolved = []
    for session in sessions:
        if _is_suppressed(session):
            logger.debug(
                "reentry.session_suppressed",
                session_id=str(session.public_id),
                reason="3+ dismissals",
            )
            continue

        priority_level, priority_score = _compute_priority(
            session.action_state,
            session.navigation_opened_at,
            session.last_active_at,
            session.reflected_at,
        )

        # Only include sessions that have an actual priority reason
        if priority_score == 0.0 and priority_level == 2:
            continue

        now_ts = datetime.now(timezone.utc)
        reference_time = (
            session.last_active_at
            or session.navigation_opened_at
            or session.created_at
        )
        minutes_since = int((now_ts - reference_time).total_seconds() / 60)

        pending_intervention = session.pending_intervention
        intervention_copy = None
        if pending_intervention and session.place_name:
            intervention_copy = _generate_reentry_copy(
                pending_intervention,
                session.place_name,
                minutes_since,
            )

        unresolved.append({
            "session_id": str(session.public_id),
            "action_state": session.action_state,
            "place_name": session.place_name,
            "place_id": str(session.place_id) if session.place_id else None,
            "resume_priority": _PRIORITY_LABEL.get(priority_level, "P2"),
            "priority_score": priority_score,
            "pending_intervention": pending_intervention,
            "intervention_copy": intervention_copy,
            "minutes_since_last_activity": minutes_since,
            "navigation_opened_at": (
                session.navigation_opened_at.isoformat()
                if session.navigation_opened_at
                else None
            ),
        })

    # Sort by priority_level ascending, then priority_score descending
    unresolved.sort(key=lambda x: (
        {"P0": 0, "P1": 1, "P2": 2}.get(x["resume_priority"], 2),
        -x["priority_score"],
    ))

    logger.info(
        "reentry.sessions_queried",
        user_id=user_id,
        total=len(sessions),
        unresolved=len(unresolved),
        priorities=[u["resume_priority"] for u in unresolved],
    )

    return unresolved


async def record_reentry_dismissal(
    session_id: str,
    db: AsyncSession,
) -> bool:
    """Record a re-entry prompt dismissal for an action session.

    Returns True if the session is now suppressed (3+ dismissals).
    """
    from uuid import UUID

    stmt = select(ActionSession).where(ActionSession.public_id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()

    if session is None:
        return False

    meta = session.metadata_ or {}
    current_count = meta.get("reentry_dismissal_count", 0)
    meta["reentry_dismissal_count"] = current_count + 1
    session.metadata_ = meta
    session.last_active_at = datetime.now(timezone.utc)
    await db.flush()

    suppressed = meta["reentry_dismissal_count"] >= _MAX_DISMISSALS
    logger.info(
        "reentry.dismissal_recorded",
        session_id=session_id,
        dismissal_count=meta["reentry_dismissal_count"],
        suppressed=suppressed,
    )

    return suppressed


def _generate_reentry_copy(
    intervention_type: str,
    place_name: str,
    minutes_since: int,
) -> str:
    """Generate re-entry prompt copy based on intervention type."""
    hours = minutes_since / 60
    time_desc = f"{int(hours)}小时" if hours >= 1 else f"{minutes_since}分钟"

    templates = {
        "departure_hesitation": f"上次你说想去{place_name}，已经过了{time_desc}。准备好了吗？",
        "abandonment_recovery": f"上次那次出门没走成也没关系，{place_name}还在等你。",
        "arrival_reflection": f"上次去{place_name}感觉怎么样？想说说吗？",
        "next_day_continuation": f"昨天那次去{place_name}的出行，还记得当时的感觉吗？",
    }
    return templates.get(
        intervention_type,
        f"上次关于{place_name}的出行还没结束，你想继续吗？",
    )