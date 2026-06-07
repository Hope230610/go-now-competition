"""Repository for Place contextual attributes (P2)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place import PlaceEmotion


class PlaceTagRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def update_contextual_attrs(
        self, place_id: int, attrs: dict
    ) -> PlaceEmotion | None:
        """Update contextual_attrs for the first PlaceEmotion of a place."""
        stmt = (
            select(PlaceEmotion)
            .where(PlaceEmotion.place_id == place_id)
            .limit(1)
        )
        result = await self.db.execute(stmt)
        pe = result.scalar_one_or_none()
        if pe is None:
            return None
        pe.contextual_attrs = attrs
        await self.db.flush()
        return pe

    async def get_contextual_attrs(self, place_id: int) -> dict | None:
        stmt = (
            select(PlaceEmotion.contextual_attrs)
            .where(PlaceEmotion.place_id == place_id)
            .limit(1)
        )
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()
        return row

    async def get_all_by_place(self, place_id: int) -> list[PlaceEmotion]:
        stmt = (
            select(PlaceEmotion)
            .where(PlaceEmotion.place_id == place_id)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
