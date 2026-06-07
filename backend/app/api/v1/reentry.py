"""Re-entry API endpoints — behavioral reconnect on app resume."""

import structlog
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationError
from app.db import get_async_session
from app.services.behavior.reentry_engine import (
    get_unresolved_sessions,
    record_reentry_dismissal,
)

logger = structlog.get_logger(__name__)

router = APIRouter()


@router.get("/action/reentry/current")
async def get_current_reentry_sessions(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Get unresolved action sessions for the current user (no path param)."""
    uid = getattr(request.state, "user_id", None)
    if uid is None:
        raise ValidationError("User identity required")

    unresolved = await get_unresolved_sessions(uid, db)
    return {
        "has_unresolved": len(unresolved) > 0,
        "sessions": unresolved,
    }


@router.get("/action/reentry/{user_id}")
async def get_reentry_sessions(
    user_id: str,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Get unresolved action sessions for re-entry prompting.

    Called when user opens the app. Returns priority-ordered list of
    unresolved sessions with pending interventions and re-entry prompts.
    """
    uid = getattr(request.state, "user_id", None)
    if uid is None:
        raise ValidationError("User identity required")

    unresolved = await get_unresolved_sessions(uid, db)
    return {
        "has_unresolved": len(unresolved) > 0,
        "sessions": unresolved,
    }


@router.post("/action/{action_session_id}/reentry/dismiss")
async def dismiss_reentry(
    action_session_id: str,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Dismiss a re-entry prompt for an action session.

    After 3 dismissals, the session is suppressed from future re-entry prompts.
    """
    uid = getattr(request.state, "user_id", None)
    if uid is None:
        raise ValidationError("User identity required")

    suppressed = await record_reentry_dismissal(action_session_id, db)
    return {
        "session_id": action_session_id,
        "suppressed": suppressed,
    }