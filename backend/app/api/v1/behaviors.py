"""Behavior events API endpoints (P2)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SessionNotFoundError, ValidationError
from app.db import get_async_session
from app.repositories.behavior_event import BehaviorEventRepository
from app.repositories.emotion_session import EmotionSessionRepository
from app.schemas.behavior_event import (
    BehaviorEventType,
    UserBehaviorEventCreate,
    UserBehaviorEventResponse,
)
from app.services.behavior_event_service import BehaviorEventService

router = APIRouter()


@router.post("", status_code=202)
async def record_behavior_event(
    session_id: str,
    body: UserBehaviorEventCreate,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Record a user behavior event (visit, save, unsave, etc.)."""
    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    service = BehaviorEventService(db)
    try:
        result = await service.record_event(
            user_id=session.user_id,
            event_type=body.event_type.value,
            session_id=session.id,
            place_id=body.place_id,
            device_id=body.device_id,
            event_data=body.event_data,
        )
    except ValueError as e:
        raise ValidationError(str(e))

    return result


@router.get("/user/{user_id}", response_model=list[UserBehaviorEventResponse])
async def get_user_behaviors(
    user_id: int,
    event_type: BehaviorEventType | None = Query(default=None),
    place_id: int | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    db: AsyncSession = Depends(get_async_session),
):
    """Get paginated behavior events for a user."""
    repo = BehaviorEventRepository(db)
    events = await repo.get_by_user(
        user_id,
        event_type=event_type.value if event_type else None,
        place_id=place_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return events
