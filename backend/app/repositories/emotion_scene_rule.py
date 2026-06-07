"""Repository for EmotionSceneRule entity."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.emotion_scene_rule import EmotionSceneRule


class EmotionSceneRuleRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all(self) -> list[EmotionSceneRule]:
        result = await self.db.execute(
            select(EmotionSceneRule).order_by(
                EmotionSceneRule.emotion_tag,
                EmotionSceneRule.intensity_min,
            )
        )
        return list(result.scalars().all())

    async def get_by_emotion_tag(self, emotion_tag: str) -> list[EmotionSceneRule]:
        result = await self.db.execute(
            select(EmotionSceneRule).where(
                EmotionSceneRule.emotion_tag == emotion_tag
            ).order_by(EmotionSceneRule.base_confidence.desc())
        )
        return list(result.scalars().all())

    async def find_matching_rules(
        self,
        emotion_tag: str,
        intensity: float,
    ) -> list[EmotionSceneRule]:
        """Find rules where emotion_tag matches and intensity is within range."""
        result = await self.db.execute(
            select(EmotionSceneRule).where(
                EmotionSceneRule.emotion_tag == emotion_tag,
                EmotionSceneRule.intensity_min <= intensity,
                EmotionSceneRule.intensity_max >= intensity,
            ).order_by(EmotionSceneRule.base_confidence.desc())
        )
        return list(result.scalars().all())

    async def create(
        self,
        *,
        emotion_tag: str,
        intensity_min: float = 0.0,
        intensity_max: float = 10.0,
        scene_id: str,
        base_confidence: float = 0.5,
        weight: float = 1.0,
    ) -> EmotionSceneRule:
        rule = EmotionSceneRule(
            emotion_tag=emotion_tag,
            intensity_min=intensity_min,
            intensity_max=intensity_max,
            scene_id=scene_id,
            base_confidence=base_confidence,
            weight=weight,
        )
        self.db.add(rule)
        await self.db.flush()
        return rule

    async def delete_by_id(self, rule_id: int) -> bool:
        result = await self.db.execute(
            select(EmotionSceneRule).where(EmotionSceneRule.id == rule_id)
        )
        rule = result.scalar_one_or_none()
        if rule:
            await self.db.delete(rule)
            await self.db.flush()
            return True
        return False
