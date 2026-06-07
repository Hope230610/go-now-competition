"""Repository for UserCollection — POI bookmarks."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user.user_collection import UserCollection


class CollectionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        *,
        user_id: int,
        place_id: int,
        session_id: int | None = None,
    ) -> UserCollection:
        """Create a new collection. Returns existing if already collected.

        If a soft-deleted row exists for the same user+place, reactivates it
        instead of INSERTing (which would violate the unique constraint).
        """
        existing = await self.get_active(user_id=user_id, place_id=place_id)
        if existing:
            return existing

        # Check for a soft-deleted row and reactivate it
        soft_deleted = await self._get_soft_deleted(user_id=user_id, place_id=place_id)
        if soft_deleted is not None:
            soft_deleted.soft_deleted_at = None
            soft_deleted.session_id = session_id
            soft_deleted.collected_at = datetime.now(timezone.utc)
            await self.db.flush()
            return soft_deleted

        collection = UserCollection(
            user_id=user_id,
            place_id=place_id,
            session_id=session_id,
        )
        self.db.add(collection)
        await self.db.flush()
        return collection

    async def _get_soft_deleted(
        self,
        *,
        user_id: int,
        place_id: int,
    ) -> UserCollection | None:
        """Get a soft-deleted collection for reactivation."""
        result = await self.db.execute(
            select(UserCollection).where(
                and_(
                    UserCollection.user_id == user_id,
                    UserCollection.place_id == place_id,
                    UserCollection.soft_deleted_at.isnot(None),
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_active(
        self,
        *,
        user_id: int,
        place_id: int,
    ) -> UserCollection | None:
        """Get an active (non-deleted) collection for a user+place."""
        result = await self.db.execute(
            select(UserCollection).where(
                and_(
                    UserCollection.user_id == user_id,
                    UserCollection.place_id == place_id,
                    UserCollection.soft_deleted_at.is_(None),
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_by_user(
        self,
        user_id: int,
        *,
        include_deleted: bool = False,
    ) -> Sequence[UserCollection]:
        """Get all collections for a user, sorted by collected_at DESC."""
        conditions = [UserCollection.user_id == user_id]
        if not include_deleted:
            conditions.append(UserCollection.soft_deleted_at.is_(None))

        result = await self.db.execute(
            select(UserCollection)
            .where(and_(*conditions))
            .order_by(UserCollection.collected_at.desc())
        )
        return result.scalars().all()

    async def get_by_ids(
        self,
        user_id: int,
        place_ids: list[int],
    ) -> set[int]:
        """Return the set of place_ids that the user has collected."""
        if not place_ids:
            return set()

        result = await self.db.execute(
            select(UserCollection.place_id).where(
                and_(
                    UserCollection.user_id == user_id,
                    UserCollection.place_id.in_(place_ids),
                    UserCollection.soft_deleted_at.is_(None),
                )
            )
        )
        return set(result.scalars().all())

    async def soft_delete(
        self,
        *,
        user_id: int,
        collection_id: int,
    ) -> UserCollection | None:
        """Soft-delete a collection. Returns None if not found."""
        result = await self.db.execute(
            select(UserCollection).where(
                and_(
                    UserCollection.id == collection_id,
                    UserCollection.user_id == user_id,
                    UserCollection.soft_deleted_at.is_(None),
                )
            )
        )
        collection = result.scalar_one_or_none()
        if collection is None:
            return None

        collection.soft_deleted_at = datetime.now(timezone.utc)
        await self.db.flush()
        return collection
