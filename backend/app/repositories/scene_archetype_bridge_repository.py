# -*- coding: utf-8 -*-
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.scene_archetype_bridge import SceneArchetypeBridge


class SceneArchetypeBridgeRepository:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_archetype_for_scene(self, scene_id: str) -> list[SceneArchetypeBridge]:
        stmt = (select(SceneArchetypeBridge)
                .where(SceneArchetypeBridge.scene_id == scene_id)
                .order_by(SceneArchetypeBridge.coverage.desc()))
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_scenes_for_archetype(self, archetype_id: str) -> list[SceneArchetypeBridge]:
        stmt = (select(SceneArchetypeBridge)
                .where(SceneArchetypeBridge.archetype_id == archetype_id))
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_mappings(self) -> list[SceneArchetypeBridge]:
        stmt = select(SceneArchetypeBridge).order_by(SceneArchetypeBridge.scene_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def upsert(self, scene_id: str, archetype_id: str,
                     coverage: float, mapping_type: str) -> SceneArchetypeBridge:
        stmt = (pg_insert(SceneArchetypeBridge)
                .values(scene_id=scene_id, archetype_id=archetype_id,
                        coverage=coverage, mapping_type=mapping_type)
                .on_conflict_do_update(
                    index_elements=[SceneArchetypeBridge.scene_id,
                                    SceneArchetypeBridge.archetype_id],
                    set_={'coverage': coverage, 'mapping_type': mapping_type})
                .returning(SceneArchetypeBridge))
        result = await self._session.execute(stmt)
        row = result.scalar_one()
        await self._session.flush()
        return row
