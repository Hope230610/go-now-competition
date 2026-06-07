# -*- coding: utf-8 -*-
"""Graph Traversal Service - Emotion -> Need -> Scene traversal."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.emotion_space_repository import EmotionSpaceRepository


@dataclass(frozen=True)
class NeedVector:
    recovery: float = 0.0
    exploration: float = 0.0
    connection: float = 0.0
    release: float = 0.0

    def as_dict(self) -> dict[str, float]:
        return {
            "recovery": self.recovery,
            "exploration": self.exploration,
            "connection": self.connection,
            "release": self.release,
        }

    def normalize(self) -> "NeedVector":
        s = self.recovery + self.exploration + self.connection + self.release
        if s <= 0:
            return NeedVector(0.25, 0.25, 0.25, 0.25)
        return NeedVector(
            self.recovery / s, self.exploration / s,
            self.connection / s, self.release / s,
        )


@dataclass
class TraversalResult:
    need_vector: dict[str, float]
    atmosphere_preference: str | None
    scenes: list[dict]
    path: list[dict]
    needs_resolved: int
    scenes_matched: int


class GraphTraversalService:
    """Traverses the Emotion Space Map graph for recommendation input."""

    def __init__(self, session: AsyncSession) -> None:
        self._repo = EmotionSpaceRepository(session)

    async def compute_need_vector(self, emotion_tags: list[str]) -> dict[str, float]:
        if not emotion_tags:
            return NeedVector().normalize().as_dict()

        edges = await self._repo.get_all_emotion_need_edges()
        relevant = [e for e in edges if e.emotion_tag in emotion_tags]
        if not relevant:
            return NeedVector().normalize().as_dict()

        scores = {"recovery": 0.0, "exploration": 0.0, "connection": 0.0, "release": 0.0}
        for e in relevant:
            if e.need_type in scores:
                scores[e.need_type] += e.weight

        total = sum(scores.values()) or 1.0
        return {k: round(v / total, 4) for k, v in scores.items()}

    async def derive_atmosphere_preference(
        self, valence: float, arousal: float,
    ) -> str | None:
        if valence < -0.3:
            return "safety" if arousal < 0.5 else "release"
        if valence > 0.3:
            return "exploration" if arousal > 0.5 else "connection"
        return "observation" if arousal < 0.3 else "exploration"

    async def traverse(
        self,
        emotion_tags: list[str],
        valence: float = 0.0,
        arousal: float = 0.5,
        top_n_needs: int = 2,
        top_n_scenes: int = 3,
    ) -> TraversalResult:
        need_vec = await self.compute_need_vector(emotion_tags)
        atm_pref = await self.derive_atmosphere_preference(valence, arousal)

        path_data = await self._repo.get_traversal_path(
            emotion_tags, top_n_needs=top_n_needs, top_n_scenes=top_n_scenes,
        )

        return TraversalResult(
            need_vector=need_vec,
            atmosphere_preference=atm_pref,
            scenes=path_data.get("scenes", []),
            path=path_data.get("path", []),
            needs_resolved=len(path_data.get("needs", [])),
            scenes_matched=len(path_data.get("scenes", [])),
        )
