"""Feedback API endpoints — post-session feedback and timeline."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SessionNotFoundError, ValidationError
from app.db import get_async_session
from app.repositories.emotion_session import EmotionSessionRepository
from app.repositories.interaction_log import InteractionLogRepository
from app.schemas.event import SessionTimelineResponse, EventRecord
from app.schemas.feedback import FeedbackSubmitRequest, FeedbackSubmitResponse
from app.services.feedback_service import FeedbackService

router = APIRouter()


@router.post("", response_model=FeedbackSubmitResponse, status_code=201)
async def submit_feedback(
    session_id: str,
    body: FeedbackSubmitRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Submit user feedback for a recommendation."""
    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    feedback_service = FeedbackService(db)
    try:
        await feedback_service.submit_feedback(
            session_id=session.id,
            user_id=session.user_id,
            recommendation_item_id=body.recommendation_item_id,
            went_out=body.went_out,
            satisfaction=body.satisfaction,
            mood_after=body.mood_after,
            selection_context=body.selection_context.model_dump() if body.selection_context else None,
        )
    except ValueError as e:
        raise ValidationError(str(e))

    return FeedbackSubmitResponse(acknowledged=True)


@router.get("/timeline", response_model=SessionTimelineResponse)
async def get_timeline(
    session_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Get the event timeline for a session."""
    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    log_repo = InteractionLogRepository(db)
    events_data = await log_repo.get_timeline(session.id)

    return SessionTimelineResponse(
        session_id=session_id,
        events=[EventRecord(**e) for e in events_data],
    )
