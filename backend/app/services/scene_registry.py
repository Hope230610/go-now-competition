"""SceneRegistry — 场景注册表服务，提供场景缓存和候选解析。

Loads scenes into memory at startup, provides fast lookups,
and supports get_scene_candidates for emotion-to-scene resolution.
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.scene import SceneRepository

logger = structlog.get_logger(__name__)

# Default scene for fallback when no rules match
DEFAULT_SCENE_ID = "quiet_recovery"
DEFAULT_CONFIDENCE = 0.3


class SceneRegistry:
    """In-memory scene registry with caching and candidate resolution."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._repo = SceneRepository(db)
        self._cache: dict[str, dict] = {}
        self._loaded = False

    async def _ensure_loaded(self) -> None:
        if not self._loaded:
            await self.refresh()

    async def refresh(self) -> None:
        """Reload all scenes from database into memory cache."""
        scenes = await self._repo.get_all()
        self._cache.clear()
        for scene in scenes:
            self._cache[scene.scene_id] = {
                "scene_id": scene.scene_id,
                "name_zh": scene.name_zh,
                "name_en": scene.name_en,
                "emotional_needs": scene.emotional_needs or [],
                "energy_requirement": scene.energy_requirement,
                "social_pressure": scene.social_pressure,
                "expected_duration_minutes": scene.expected_duration_minutes,
                "weather_suitability": scene.weather_suitability or ["any"],
                "spatial_type": scene.spatial_type,
            }
        self._loaded = True
        logger.info("scene_registry.refreshed", count=len(self._cache))

    async def get_all(self) -> list[dict]:
        """Return all cached scenes."""
        await self._ensure_loaded()
        return list(self._cache.values())

    async def get_by_id(self, scene_id: str) -> dict | None:
        """Return a single scene by scene_id."""
        await self._ensure_loaded()
        return self._cache.get(scene_id)

    async def get_by_emotion_tag(self, emotion_tag: str) -> list[dict]:
        """Find scenes whose emotional_needs include the given tag."""
        await self._ensure_loaded()
        return [
            s for s in self._cache.values()
            if emotion_tag in s["emotional_needs"]
        ]

    async def get_scene_candidates(
        self,
        emotion_tags: list[str],
        intensity: float = 5.0,
    ) -> list[dict]:
        """Resolve scene candidates from emotion tags.

        Returns ranked list of {scene_id, name_zh, score} dicts.
        """
        await self._ensure_loaded()
        candidates: dict[str, float] = {}

        for tag in emotion_tags:
            for scene_id, scene in self._cache.items():
                if tag in scene["emotional_needs"]:
                    candidates[scene_id] = candidates.get(scene_id, 0.0) + 1.0

        if not candidates:
            # Fallback to default scene
            default = self._cache.get(DEFAULT_SCENE_ID)
            if default:
                return [{
                    "scene_id": DEFAULT_SCENE_ID,
                    "name_zh": default["name_zh"],
                    "score": DEFAULT_CONFIDENCE,
                }]
            return []

        # Normalize scores to 0-1 range
        max_score = max(candidates.values()) if candidates else 1.0
        ranked = [
            {
                "scene_id": sid,
                "name_zh": self._cache[sid]["name_zh"],
                "score": round(score / max_score, 3),
            }
            for sid, score in sorted(
                candidates.items(), key=lambda x: x[1], reverse=True
            )
        ]
        return ranked[:3]  # Top 3 candidates
