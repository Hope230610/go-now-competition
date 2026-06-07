"""Retention Funnel API — admin visibility into behavioral funnel metrics."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.models.behavior.behavior_event import UserBehaviorEvent

router = APIRouter()


class FunnelResponse(BaseModel):
    sessions_started: int
    reactions_submitted: int
    return_sessions: int
    reaction_rate: float
    return_rate: float


@router.get("/funnel", response_model=FunnelResponse)
async def get_funnel_metrics(
    request: Request,
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_async_session),
):
    """Return aggregated retention funnel metrics for the specified period.

    Requires admin role (checked via device_id for MVP).
    """
    device_id = request.headers.get("X-Device-ID", "")
    if not device_id:
        raise HTTPException(status_code=401, detail="Missing device identity")

    # MVP admin check: only allow known admin device IDs
    # In production, replace with proper role-based access control
    ADMIN_DEVICE_IDS = {"admin-device-001"}
    if device_id not in ADMIN_DEVICE_IDS:
        raise HTTPException(status_code=403, detail="Admin access required")

    since = datetime.now(timezone.utc) - timedelta(days=days)

    # Count session_started events (from UserBehaviorEvent, not InteractionLog)
    sessions_result = await db.execute(
        select(func.count(UserBehaviorEvent.id)).where(
            UserBehaviorEvent.event_type == "session_started",
            UserBehaviorEvent.created_at >= since,
        )
    )
    sessions_started = sessions_result.scalar() or 0

    # Count feedback_tapped events
    reactions_result = await db.execute(
        select(func.count(UserBehaviorEvent.id)).where(
            UserBehaviorEvent.event_type == "feedback_tapped",
            UserBehaviorEvent.created_at >= since,
        )
    )
    reactions_submitted = reactions_result.scalar() or 0

    # Count return_session events
    returns_result = await db.execute(
        select(func.count(UserBehaviorEvent.id)).where(
            UserBehaviorEvent.event_type == "return_session",
            UserBehaviorEvent.created_at >= since,
        )
    )
    return_sessions = returns_result.scalar() or 0

    reaction_rate = round(reactions_submitted / sessions_started, 2) if sessions_started > 0 else 0.0
    return_rate = round(return_sessions / sessions_started, 2) if sessions_started > 0 else 0.0

    return FunnelResponse(
        sessions_started=sessions_started,
        reactions_submitted=reactions_submitted,
        return_sessions=return_sessions,
        reaction_rate=reaction_rate,
        return_rate=return_rate,
    )
