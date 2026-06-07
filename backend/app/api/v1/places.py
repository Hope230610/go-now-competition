"""Places API endpoints — POST /places/nearby."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.places import NearbyRequest, NearbyResponse, PlaceResponse, TieredNearbyResponse
from app.services.nearby_search import NearbySearchService

router = APIRouter()


def _place_to_response(result) -> PlaceResponse:
    return PlaceResponse(
        id=result.place.id,
        public_id=str(result.place.public_id),
        name=result.place.name,
        address=result.place.address,
        latitude=result.place.latitude,
        longitude=result.place.longitude,
        place_type=result.place.place_type,
        avg_stay_minutes=result.place.avg_stay_minutes,
        city_id=result.place.city_id,
        distance_km=result.distance_km,
        emotion_match_score=result.emotion_match_score,
        ranking_score=result.ranking_score,
        primary_emotion=result.primary_emotion,
        emotion_reason=result.emotion_reason,
    )


@router.post("/nearby", response_model=NearbyResponse)
async def search_nearby(
    body: NearbyRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Find nearby places ranked by emotion match + proximity."""
    service = NearbySearchService(db)
    results = await service.search(
        lat=body.lat,
        lng=body.lng,
        radius_km=body.radius_km,
        emotion_filter=body.emotion_filter,
        city_id=body.city_id,
        limit=body.limit,
    )
    return NearbyResponse(
        places=[_place_to_response(r) for r in results],
        total=len(results),
        city_id=body.city_id,
    )


@router.post("/nearby/tiered", response_model=TieredNearbyResponse)
async def search_nearby_tiered(
    body: NearbyRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Find nearby places in proximity tiers: close / nearby / accessible."""
    service = NearbySearchService(db)
    tiered = await service.search_tiered(
        lat=body.lat,
        lng=body.lng,
        city_id=body.city_id,
        emotion_filter=body.emotion_filter,
    )
    return TieredNearbyResponse(
        close=[_place_to_response(r) for r in tiered.get("close", [])],
        nearby=[_place_to_response(r) for r in tiered.get("nearby", [])],
        accessible=[_place_to_response(r) for r in tiered.get("accessible", [])],
    )
