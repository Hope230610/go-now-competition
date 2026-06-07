"""Repository for PlaceScene junction entity."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place_scene import PlaceScene


class PlaceSceneRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_by_scene(self, scene_id: str) -> list[PlaceScene]:
        result = await self.db.execute(
            select(PlaceScene).where(
                PlaceScene.scene_id == scene_id
            ).order_by(PlaceScene.affinity.desc())
        )
        return list(result.scalars().all())

    async def find_by_place(self, place_id: int) -> list[PlaceScene]:
        result = await self.db.execute(
            select(PlaceScene).where(
                PlaceScene.place_id == place_id
            ).order_by(PlaceScene.affinity.desc())
        )
        return list(result.scalars().all())

    async def get_affinity(self, place_id: int, scene_id: str) -> float | None:
        result = await self.db.execute(
            select(PlaceScene).where(
                PlaceScene.place_id == place_id,
                PlaceScene.scene_id == scene_id,
            )
        )
        record = result.scalar_one_or_none()
        return record.affinity if record else None

    async def upsert_affinity(
        self,
        *,
        place_id: int,
        scene_id: str,
        affinity: float,
        source: str = "seed",
    ) -> PlaceScene:
        existing = await self._find_pair(place_id, scene_id)
        if existing:
            existing.affinity = affinity
            existing.source = source
            await self.db.flush()
            return existing
        record = PlaceScene(
            place_id=place_id,
            scene_id=scene_id,
            affinity=affinity,
            source=source,
        )
        self.db.add(record)
        await self.db.flush()
        return record

    async def _find_pair(self, place_id: int, scene_id: str) -> PlaceScene | None:
        result = await self.db.execute(
            select(PlaceScene).where(
                PlaceScene.place_id == place_id,
                PlaceScene.scene_id == scene_id,
            )
        )
        return result.scalar_one_or_none()
