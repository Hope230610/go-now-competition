# -*- coding: utf-8 -*-
from __future__ import annotations

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.emotion_space_edges import (
    AtmosphereEmotionEdge, EmotionNeedEdge, NeedSceneEdge, PlaceAtmosphereEdge,
)

logger = structlog.get_logger(__name__)


class EmotionSpaceRepository:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- Getters ---

    async def get_place_atmosphere_edges(self, place_id: int) -> list[PlaceAtmosphereEdge]:
        stmt = select(PlaceAtmosphereEdge).where(PlaceAtmosphereEdge.place_id == place_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_atmosphere_emotion_edges(self, atmosphere_id: str) -> list[AtmosphereEmotionEdge]:
        stmt = select(AtmosphereEmotionEdge).where(AtmosphereEmotionEdge.atmosphere_id == atmosphere_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_emotion_need_edges(self, emotion_tag: str) -> list[EmotionNeedEdge]:
        stmt = select(EmotionNeedEdge).where(EmotionNeedEdge.emotion_tag == emotion_tag)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_need_scene_edges(self, need_type: str) -> list[NeedSceneEdge]:
        stmt = select(NeedSceneEdge).where(NeedSceneEdge.need_type == need_type)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_all_emotion_need_edges(self) -> list[EmotionNeedEdge]:
        return list((await self._session.execute(select(EmotionNeedEdge))).scalars().all())

    async def get_all_need_scene_edges(self) -> list[NeedSceneEdge]:
        return list((await self._session.execute(select(NeedSceneEdge))).scalars().all())

    # --- Adders ---

    async def add_place_atmosphere_edge(self, place_id, atmosphere_id, weight=0.5,
                                        source='seed', explainability_template=None):
        edge = PlaceAtmosphereEdge(place_id=place_id, atmosphere_id=atmosphere_id,
                                   weight=weight, source=source,
                                   explainability_template=explainability_template)
        self._session.add(edge)
        await self._session.flush()
        return edge

    async def add_atmosphere_emotion_edge(self, atmosphere_id, emotion_tag, weight=0.5,
                                          direction='neutral'):
        edge = AtmosphereEmotionEdge(atmosphere_id=atmosphere_id, emotion_tag=emotion_tag,
                                     weight=weight, direction=direction)
        self._session.add(edge)
        await self._session.flush()
        return edge

    async def add_emotion_need_edge(self, emotion_tag, need_type, weight=0.5):
        edge = EmotionNeedEdge(emotion_tag=emotion_tag, need_type=need_type, weight=weight)
        self._session.add(edge)
        await self._session.flush()
        return edge

    async def add_need_scene_edge(self, need_type, scene_id, weight=0.5):
        edge = NeedSceneEdge(need_type=need_type, scene_id=scene_id, weight=weight)
        self._session.add(edge)
        await self._session.flush()
        return edge

    # --- Weight update (bypasses ImmutableRecordMixin via Core-level update) ---

    async def update_weight(self, model_class, edge_id: int, new_weight: float) -> None:
        stmt = (update(model_class)
                .where(model_class.id == edge_id)
                .values(weight=max(0.0, min(1.0, new_weight))))
        await self._session.execute(stmt)
        await self._session.flush()
        logger.info('esm_edge_weight_updated', model=model_class.__name__,
                     edge_id=edge_id, new_weight=new_weight)

    # --- Traversal ---

    async def get_traversal_path(self, emotion_tags: list[str],
                                  top_n_needs: int = 2,
                                  top_n_scenes: int = 3) -> dict:
        if not emotion_tags:
            return {'needs': [], 'scenes': [], 'path': []}

        # Step 1: emotion -> need
        ene_stmt = select(EmotionNeedEdge).where(EmotionNeedEdge.emotion_tag.in_(emotion_tags))
        ene_rows = (await self._session.execute(ene_stmt)).scalars().all()

        need_scores: dict[str, float] = {}
        need_sources: dict[str, list[str]] = {}
        for e in ene_rows:
            need_scores[e.need_type] = need_scores.get(e.need_type, 0.0) + e.weight
            need_sources.setdefault(e.need_type, []).append(e.emotion_tag)

        sorted_needs = sorted(need_scores.items(), key=lambda x: x[1], reverse=True)[:top_n_needs]

        # Step 2: need -> scene
        nse_stmt = select(NeedSceneEdge).where(NeedSceneEdge.need_type.in_([n for n, _ in sorted_needs]))
        nse_rows = (await self._session.execute(nse_stmt)).scalars().all()

        scene_scores: dict[str, float] = {}
        scene_needs: dict[str, str] = {}
        for e in nse_rows:
            scene_scores[e.scene_id] = scene_scores.get(e.scene_id, 0.0) + e.weight
            scene_needs[e.scene_id] = e.need_type

        sorted_scenes = sorted(scene_scores.items(), key=lambda x: x[1], reverse=True)[:top_n_scenes]

        return {
            'needs': [{'need_type': n, 'score': s, 'sources': need_sources.get(n, [])}
                      for n, s in sorted_needs],
            'scenes': [{'scene_id': sid, 'score': s, 'need_type': scene_needs.get(sid)}
                       for sid, s in sorted_scenes],
            'path': [{'emotion': et} for et in emotion_tags],
        }
