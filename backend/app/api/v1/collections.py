"""Collection API — POI bookmarks."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, SessionNotFoundError
from app.db import get_async_session
from app.models.discovery.place import Place
from app.models.user.user_collection import UserCollection
from app.repositories.collection import CollectionRepository
from app.repositories.emotion_session import EmotionSessionRepository
from app.schemas.collection import (
    CollectionCreateRequest,
    CollectionListResponse,
    CollectionResponse,
)
from app.services.event_service import EventService

router = APIRouter()


@router.post(
    "/sessions/{session_id}/collections",
    response_model=CollectionResponse,
    status_code=201,
)
async def create_collection(
    session_id: str,
    body: CollectionCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Collect (bookmark) a POI. Idempotent — returns existing if already collected."""
    user_id = request.state.user_id

    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    # Resolve place by public_id
    place_result = await db.execute(
        select(Place).where(Place.public_id == body.place_id)
    )
    place = place_result.scalar_one_or_none()
    if place is None:
        raise NotFoundError(f"Place {body.place_id} not found")

    collection_repo = CollectionRepository(db)
    collection = await collection_repo.create(
        user_id=user_id,
        place_id=place.id,
        session_id=session.id,
    )

    # Emit event
    event_service = EventService(db)
    await event_service.ingest_event(
        session_id=session.id,
        user_id=user_id,
        event_type="place_collected",
        event_data={"place_id": body.place_id},
    )

    return CollectionResponse(
        id=str(collection.public_id),
        place_id=body.place_id,
        place_name=place.name,
        place_type=place.place_type,
        tags=place.tags if isinstance(place.tags, list) else None,
        collected_at=collection.collected_at.isoformat(),
    )


@router.get(
    "/user/collections",
    response_model=CollectionListResponse,
)
async def list_collections(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """List all collected places for the current user."""
    user_id = request.state.user_id

    collection_repo = CollectionRepository(db)
    collections = await collection_repo.get_by_user(user_id)

    # Batch-load place data
    place_ids = [c.place_id for c in collections]
    place_map = {}
    if place_ids:
        result = await db.execute(
            select(Place).where(Place.id.in_(place_ids))
        )
        for p in result.scalars().all():
            place_map[p.id] = p

    items = []
    for c in collections:
        place = place_map.get(c.place_id)
        items.append(
            CollectionResponse(
                id=str(c.public_id),
                place_id=str(place.public_id) if place else str(c.place_id),
                place_name=place.name if place else None,
                place_type=place.place_type if place else None,
                tags=place.tags if place and isinstance(place.tags, list) else None,
                collected_at=c.collected_at.isoformat(),
            )
        )

    return CollectionListResponse(collections=items, total=len(items))


@router.delete(
    "/sessions/{session_id}/collections/{collection_id}",
    status_code=204,
)
async def delete_collection(
    session_id: str,
    collection_id: str,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Soft-delete a collection."""
    user_id = request.state.user_id

    session_repo = EmotionSessionRepository(db)
    session = await session_repo.get_by_public_id(session_id)
    if session is None:
        raise SessionNotFoundError(session_id)

    # Find collection by public_id
    result = await db.execute(
        select(UserCollection).where(
            and_(
                UserCollection.public_id == collection_id,
                UserCollection.user_id == user_id,
                UserCollection.soft_deleted_at.is_(None),
            )
        )
    )
    collection = result.scalar_one_or_none()
    if collection is None:
        raise NotFoundError(f"Collection {collection_id} not found")

    collection_repo = CollectionRepository(db)
    await collection_repo.soft_delete(
        user_id=user_id,
        collection_id=collection.id,
    )

    # Emit event
    event_service = EventService(db)
    await event_service.ingest_event(
        session_id=session.id,
        user_id=user_id,
        event_type="place_uncollected",
        event_data={"collection_id": collection_id, "place_id": str(collection.place_id)},
    )
