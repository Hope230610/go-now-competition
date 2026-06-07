"""Beta Metrics Service — aggregates funnel data from InteractionLog."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.infra.interaction_log import InteractionLog

logger = structlog.get_logger(__name__)

# Funnel stage -> event_type mapping
_FUNNEL_EVENTS = {
    "emotion_input": "session_started",
    "recommendation_generated": "recommendation_delivered",
    "navigation_started": "navigation_opened",
    "departure_confirmed": "departure_started",
    "arrival_confirmed": "arrival_confirmed",
    "reflection_submitted": "reflection_submit",
}


async def compute_beta_metrics(
    db: AsyncSession,
    period_days: int = 7,
) -> dict:
    """Compute beta funnel metrics from InteractionLog."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=period_days)

    # Total unique users and sessions
    user_count_result = await db.execute(
        select(func.count(func.distinct(InteractionLog.user_id)))
        .where(InteractionLog.created_at >= cutoff)
    )
    total_users = user_count_result.scalar() or 0

    session_count_result = await db.execute(
        select(func.count(func.distinct(InteractionLog.session_id)))
        .where(InteractionLog.created_at >= cutoff)
    )
    total_sessions = session_count_result.scalar() or 0

    # Funnel stage counts (unique users per stage)
    funnel: dict[str, int] = {}
    for stage, event_type in _FUNNEL_EVENTS.items():
        result = await db.execute(
            select(func.count(func.distinct(InteractionLog.user_id)))
            .where(
                InteractionLog.event_type == event_type,
                InteractionLog.created_at >= cutoff,
            )
        )
        funnel[stage] = result.scalar() or 0

    # Conversion rates
    rates: dict[str, float | None] = {}
    rec_gen = funnel.get("recommendation_generated", 0)
    nav_start = funnel.get("navigation_started", 0)
    arr_conf = funnel.get("arrival_confirmed", 0)
    ref_sub = funnel.get("reflection_submitted", 0)

    rates["recommendation_to_navigation"] = (
        round(nav_start / rec_gen, 3) if rec_gen > 0 else None
    )
    rates["navigation_to_arrival"] = (
        round(arr_conf / nav_start, 3) if nav_start > 0 else None
    )
    rates["arrival_to_reflection"] = (
        round(ref_sub / arr_conf, 3) if arr_conf > 0 else None
    )

    # Abandonment rate
    abandon_result = await db.execute(
        select(func.count(func.distinct(InteractionLog.user_id)))
        .where(
            InteractionLog.event_type == "action_abandoned",
            InteractionLog.created_at >= cutoff,
        )
    )
    abandon_count = abandon_result.scalar() or 0
    total_action_users = funnel.get("navigation_started", 0)
    rates["abandonment_rate"] = (
        round(abandon_count / total_action_users, 3)
        if total_action_users > 0
        else None
    )

    # Repeat rate (users with >= 2 sessions)
    repeat_result = await db.execute(
        select(func.count("*"))
        .select_from(
            select(InteractionLog.user_id)
            .where(InteractionLog.created_at >= cutoff)
            .group_by(InteractionLog.user_id)
            .having(func.count(func.distinct(InteractionLog.session_id)) >= 2)
            .subquery()
        )
    )
    repeat_users = repeat_result.scalar() or 0
    rates["repeat_rate"] = (
        round(repeat_users / total_users, 3) if total_users > 0 else None
    )

    return {
        "users": total_users,
        "sessions": total_sessions,
        "period_days": period_days,
        "funnel": funnel,
        "rates": rates,
        "sample_size_warning": total_users < 10,
    }
