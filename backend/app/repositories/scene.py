"""Repository for Scene entity."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.scene import Scene


class SceneRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all(self) -> list[Scene]:
        result = await self.db.execute(select(Scene).order_by(Scene.scene_id))
        return list(result.scalars().all())

    async def get_by_id(self, scene_id: str) -> Scene | None:
        result = await self.db.execute(
            select(Scene).where(Scene.scene_id == scene_id)
        )
        return result.scalar_one_or_none()

    async def get_by_emotion_tag(self, emotion_tag: str) -> list[Scene]:
        """Find scenes that include the given emotion tag in emotional_needs."""
        result = await self.db.execute(
            select(Scene).where(
                Scene.emotional_needs.contains([emotion_tag])
            ).order_by(Scene.scene_id)
        )
        return list(result.scalars().all())

    async def create(
        self,
        *,
        scene_id: str,
        name_zh: str,
        name_en: str,
        emotional_needs: list[str],
        energy_requirement: str = "low",
        social_pressure: str = "none",
        expected_duration_minutes: dict | None = None,
        weather_suitability: list[str] | None = None,
        spatial_type: str = "both",
        description: str | None = None,
    ) -> Scene:
        scene = Scene(
            scene_id=scene_id,
            name_zh=name_zh,
            name_en=name_en,
            emotional_needs=emotional_needs,
            energy_requirement=energy_requirement,
            social_pressure=social_pressure,
            expected_duration_minutes=expected_duration_minutes,
            weather_suitability=weather_suitability or ["any"],
            spatial_type=spatial_type,
            description=description,
        )
        self.db.add(scene)
        await self.db.flush()
        return scene

    async def update(self, scene: Scene, **kwargs) -> Scene:
        for key, value in kwargs.items():
            if hasattr(scene, key):
                setattr(scene, key, value)
        await self.db.flush()
        return scene
