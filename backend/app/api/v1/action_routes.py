"""Action Intelligence API endpoints — route action tracking and user action profiles.

Endpoints:
    POST /route-actions/start
    POST /route-actions/complete
    POST /route-actions/abandon
    GET  /users/action-profile
    GET  /users/action-insights
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.services.action_intelligence.feature_flag import is_action_intelligence_enabled
from app.services.action_intelligence.learning_pipeline import LearningPipeline
from app.services.feedback.service import FeedbackService

router = APIRouter()


# --- Request/Response Models ---

class RouteActionRequest(BaseModel):
    route_id: str


class RouteCompleteRequest(BaseModel):
    route_id: str
    feedback_score: int | None = Field(default=None, ge=1, le=5)


class RouteAbandonRequest(BaseModel):
    route_id: str
    reason: str | None = None


class ActionProfileResponse(BaseModel):
    user_id: str
    archetype: str
    accept_rate: float
    start_rate: float
    completion_rate: float
    total_routes_viewed: int
    total_routes_accepted: int
    total_routes_completed: int


class ActionInsightsResponse(BaseModel):
    total_routes_viewed: int
    total_routes_accepted: int
    total_routes_started: int
    total_routes_completed: int
    total_routes_abandoned: int
    accept_rate: float
    start_rate: float
    completion_rate: float
    avg_completion_rate: float
    peak_action_hours: list[int]
    preferred_scenes: list[str]
    abandonment_triggers: list[str]
    streak_current: int
    streak_longest: int


# --- Feature Flag Guard ---

def _require_action_intelligence() -> None:
    if not is_action_intelligence_enabled():
        raise HTTPException(status_code=404, detail="Action Intelligence is not enabled")


# --- Endpoints ---

@router.post("/route-actions/start", status_code=201)
async def start_route(
    body: RouteActionRequest,
    user_id: int = 1,  # TODO: replace with auth dependency
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Record that a user started following a route."""
    _require_action_intelligence()

    feedback = FeedbackService(db)
    event, was_created = await feedback.record_event(
        user_id=user_id,
        route_id=body.route_id,
        event_type="route_start",
    )

    # Trigger learning pipeline
    pipeline = LearningPipeline(db)
    await pipeline.process_event(user_id, body.route_id, "route_start")

    return {
        "event_id": str(event.id),
        "route_id": body.route_id,
        "created": was_created,
    }


@router.post("/route-actions/complete", status_code=201)
async def complete_route(
    body: RouteCompleteRequest,
    user_id: int = 1,  # TODO: replace with auth dependency
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Record that a user completed a route."""
    _require_action_intelligence()

    metadata = {}
    if body.feedback_score is not None:
        metadata["feedback_score"] = body.feedback_score

    feedback = FeedbackService(db)
    event, was_created = await feedback.record_event(
        user_id=user_id,
        route_id=body.route_id,
        event_type="route_complete",
        metadata=metadata if metadata else None,
    )

    # Trigger learning pipeline
    pipeline = LearningPipeline(db)
    await pipeline.process_event(user_id, body.route_id, "route_complete")

    return {
        "event_id": str(event.id),
        "route_id": body.route_id,
        "created": was_created,
    }


@router.post("/route-actions/abandon", status_code=201)
async def abandon_route(
    body: RouteAbandonRequest,
    user_id: int = 1,  # TODO: replace with auth dependency
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Record that a user abandoned a route."""
    _require_action_intelligence()

    metadata = {}
    if body.reason is not None:
        metadata["reason"] = body.reason

    feedback = FeedbackService(db)
    event, was_created = await feedback.record_event(
        user_id=user_id,
        route_id=body.route_id,
        event_type="route_abort",
        metadata=metadata if metadata else None,
    )

    # Trigger learning pipeline
    pipeline = LearningPipeline(db)
    await pipeline.process_event(user_id, body.route_id, "route_abort")

    return {
        "event_id": str(event.id),
        "route_id": body.route_id,
        "created": was_created,
    }


@router.get("/users/action-profile")
async def get_action_profile(
    user_id: int = 1,  # TODO: replace with auth dependency
    db: AsyncSession = Depends(get_async_session),
) -> ActionProfileResponse:
    """Get user's action archetype and behavioral statistics."""
    _require_action_intelligence()

    pipeline = LearningPipeline(db)
    profile = await pipeline.get_action_profile(user_id)

    return ActionProfileResponse(
        user_id=profile.user_id,
        archetype=profile.archetype.value,
        accept_rate=profile.accept_rate,
        start_rate=profile.start_rate,
        completion_rate=profile.completion_rate,
        total_routes_viewed=profile.total_routes_viewed,
        total_routes_accepted=profile.total_routes_accepted,
        total_routes_completed=profile.total_routes_completed,
    )


@router.get("/users/action-insights")
async def get_action_insights(
    user_id: int = 1,  # TODO: replace with auth dependency
    db: AsyncSession = Depends(get_async_session),
) -> ActionInsightsResponse:
    """Get detailed behavioral insights for a user."""
    _require_action_intelligence()

    pipeline = LearningPipeline(db)
    pattern = await pipeline.get_behavior_pattern(user_id)

    return ActionInsightsResponse(
        total_routes_viewed=pattern.total_routes_viewed,
        total_routes_accepted=pattern.total_routes_accepted,
        total_routes_started=pattern.total_routes_started,
        total_routes_completed=pattern.total_routes_completed,
        total_routes_abandoned=pattern.total_routes_abandoned,
        accept_rate=pattern.accept_rate,
        start_rate=pattern.start_rate,
        completion_rate=pattern.completion_rate,
        avg_completion_rate=pattern.avg_completion_rate,
        peak_action_hours=pattern.peak_action_hours,
        preferred_scenes=pattern.preferred_scenes,
        abandonment_triggers=pattern.abandonment_triggers,
        streak_current=pattern.streak_current,
        streak_longest=pattern.streak_longest,
    )
