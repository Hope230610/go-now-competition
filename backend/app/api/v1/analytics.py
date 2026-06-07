"""Analytics API endpoints for Reality Layer."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.repositories.recommendation_explainability import (
    RecommendationExplainabilityRepository,
)
from app.schemas.explainability import RecommendationReasonsResponse

router = APIRouter()


@router.get(
    "/recommendation-reasons",
    response_model=RecommendationReasonsResponse,
)
async def get_recommendation_reasons(
    days: int = Query(default=30, ge=1, le=365, description="Lookback period in days"),
    db: AsyncSession = Depends(get_async_session),
):
    """Get aggregated scene and rationale counts for analytics."""
    repo = RecommendationExplainabilityRepository(db)
    counts = await repo.get_scene_rationale_counts(days=days)
    total = sum(counts["scene_counts"].values())
    return RecommendationReasonsResponse(
        scene_counts=counts["scene_counts"],
        rationale_counts=counts["rationale_counts"],
        total_recommendations=total,
    )
