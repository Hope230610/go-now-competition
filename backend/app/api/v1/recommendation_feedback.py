"""Recommendation feedback API endpoints (P2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, SessionNotFoundError, ValidationError
from app.db import get_async_session
from app.repositories.emotion_session import EmotionSessionRepository
from app.repositories.recommendation import RecommendationRepository
from app.schemas.recommendation_feedback import (
    ExplicitFeedbackRequest,
    FeedbackStatsResponse,
    ImplicitFeedbackRequest,
    RecommendationFeedbackResponse,
)
from app.services.recommendation_feedback_service import RecommendationFeedbackService

router = APIRouter()


@router.post(
    "/sessions/{session_id}/recommendations/{item_id}/feedback",
    response_model=RecommendationFeedbackResponse,
    status_code=201,
)
async def submit_explicit_feedback(
    session_id: str,
    item_id: str,
    body: ExplicitFeedbackRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Submit explicit feedback (like/dislike/skip) for a recommendation item."""
    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    # Resolve recommendation_item by public_id
    rec_repo = RecommendationRepository(db)
    rec = await rec_repo.get_by_session_id(session.id)
    if rec is None:
        raise NotFoundError("Recommendation not found for this session")

    # Find the item by public_id
    item = None
    for ri in rec.items:
        if str(ri.public_id) == item_id:
            item = ri
            break
    if item is None:
        raise NotFoundError(f"Recommendation item {item_id} not found")

    service = RecommendationFeedbackService(db)
    try:
        result = await service.submit_explicit_feedback(
            user_id=session.user_id,
            session_id=session.id,
            recommendation_item_id=item.id,
            feedback_action=body.feedback_action.value,
            correct_place_name=body.correct_place_name,
        )
    except ValueError as e:
        raise ValidationError(str(e))

    return result


@router.post(
    "/sessions/{session_id}/recommendations/{item_id}/implicit",
    status_code=202,
)
async def submit_implicit_feedback(
    session_id: str,
    item_id: str,
    body: ImplicitFeedbackRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Submit implicit feedback (click-through, dwell) for a recommendation item."""
    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    rec_repo = RecommendationRepository(db)
    rec = await rec_repo.get_by_session_id(session.id)
    if rec is None:
        raise NotFoundError("Recommendation not found for this session")

    item = None
    for ri in rec.items:
        if str(ri.public_id) == item_id:
            item = ri
            break
    if item is None:
        raise NotFoundError(f"Recommendation item {item_id} not found")

    service = RecommendationFeedbackService(db)
    try:
        result = await service.submit_implicit_feedback(
            user_id=session.user_id,
            session_id=session.id,
            recommendation_item_id=item.id,
            feedback_action=body.feedback_action.value,
            dwell_seconds=body.dwell_seconds,
        )
    except ValueError as e:
        raise ValidationError(str(e))

    if result is None:
        # Dwell below threshold — still accepted, just not persisted
        return {"acknowledged": True, "discarded": True}

    return result


@router.get(
    "/users/{user_id}/feedback/stats",
    response_model=FeedbackStatsResponse,
)
async def get_feedback_stats(
    user_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Get aggregated feedback statistics for a user."""
    service = RecommendationFeedbackService(db)
    stats = await service.get_feedback_stats(user_id)
    return stats


@router.get(
    "/users/{user_id}/feedback/scene-stats",
)
async def get_scene_feedback_stats(
    user_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Get per-scene feedback statistics (Reality Layer V1)."""
    from app.services.scene_feedback import SceneFeedbackService
    from app.schemas.explainability import SceneStatsResponse

    service = SceneFeedbackService(db)
    raw_stats = await service.get_scene_stats(user_id)

    # Fetch scene names from registry
    from app.services.scene_registry import SceneRegistry
    registry = SceneRegistry(db)
    scenes = await registry.get_all()
    name_map = {s["scene_id"]: s["name_zh"] for s in scenes}

    return [
        SceneStatsResponse(
            scene_id=s["scene_id"],
            scene_name=name_map.get(s["scene_id"], s["scene_id"]),
            total_feedbacks=s["total_feedbacks"],
            positive_rate=s["positive_rate"],
            avg_dwell_seconds=s["avg_dwell_seconds"],
        )
        for s in raw_stats
    ]
