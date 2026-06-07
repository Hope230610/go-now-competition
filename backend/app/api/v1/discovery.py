"""Discovery API endpoints — GET /discovery/feed."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.discovery import DiscoveryFeedResponse
from app.services.discovery.feed_aggregator import get_discovery_feed

router = APIRouter()


@router.get("/feed", response_model=DiscoveryFeedResponse)
async def discovery_feed(
    request: Request,
    emotion: str | None = Query(None, description="Current user emotion"),
    intensity: int | None = Query(None, ge=1, le=10, description="Emotion intensity"),
    lat: float | None = Query(None, ge=-90, le=90, description="User latitude"),
    lng: float | None = Query(None, ge=-180, le=180, description="User longitude"),
    radius_km: float = Query(5.0, ge=0.1, le=20.0, description="Nearby search radius"),
    city_id: int | None = Query(None, description="City ID for scoping"),
    limit: int = Query(20, ge=1, le=50, description="Max nearby places"),
    db: AsyncSession = Depends(get_async_session),
):
    """Return hybrid emotional discovery feed with three sections.

    Section 1: Space curation from archetypes (rule-based, no LLM)
    Section 2: Ambient memory from user history
    Section 3: Contextual suggestion from time + behavior state
    """
    user_id = request.state.user_id
    return await get_discovery_feed(
        db,
        user_id,
        emotion=emotion,
        intensity=intensity,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        city_id=city_id,
        limit=limit,
    )
