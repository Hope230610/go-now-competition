"""Place tags API endpoints (P2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.db import get_async_session
from app.repositories.place_repository import PlaceRepository
from app.schemas.place_tags import PlaceTagUpdateRequest, PlaceTagUpdateResponse
from app.services.place_tag_service import PlaceTagService

router = APIRouter()


@router.patch("/{place_id}/tags", response_model=PlaceTagUpdateResponse)
async def update_place_tags(
    place_id: int,
    body: PlaceTagUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Update contextual attributes for a place's emotion association."""
    # Verify place exists
    place_repo = PlaceRepository(db)
    place = await place_repo.find_by_id(place_id)
    if place is None:
        raise NotFoundError(f"Place {place_id} not found")

    service = PlaceTagService(db)
    attrs = body.contextual_attrs.model_dump(exclude_none=True)
    result = await service.update_tags(place_id, attrs)

    if result is None:
        raise NotFoundError(f"Place {place_id} has no emotion associations")

    return PlaceTagUpdateResponse(
        place_id=place_id,
        contextual_attrs=body.contextual_attrs,
    )
