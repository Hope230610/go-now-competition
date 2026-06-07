"""Event API endpoints — behavioral event ingestion."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SessionNotFoundError, ValidationError
from app.db import get_async_session
from app.repositories.emotion_session import EmotionSessionRepository
from app.schemas.event import EventIngestRequest, EventIngestResponse
from app.services.event_service import EventService, ALLOWED_EVENT_TYPES

router = APIRouter()


@router.post("", response_model=EventIngestResponse, status_code=202)
async def ingest_event(
    session_id: str,
    body: EventIngestRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Ingest a behavioral event for a session.

    Valid event types: recommendation_delivered, recommendation_clicked, feedback_submitted.
    """
    if body.event_type not in ALLOWED_EVENT_TYPES:
        raise ValidationError(
            f"Invalid event_type '{body.event_type}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_EVENT_TYPES))}"
        )

    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    trace_id = getattr(request.state, "request_id", None)

    event_service = EventService(db)
    await event_service.ingest_event(
        session_id=session.id,
        user_id=session.user_id,
        trace_id=trace_id,
        event_type=body.event_type,
        event_data=body.event_data,
    )

    return EventIngestResponse(acknowledged=True)
