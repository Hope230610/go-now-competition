"""Repository for BehaviorAffordance entity."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.behavior_affordance import BehaviorAffordance


class BehaviorAffordanceRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_by_place(self, place_id: int) -> list[BehaviorAffordance]:
        result = await self.db.execute(
            select(BehaviorAffordance).where(
                BehaviorAffordance.place_id == place_id
            ).order_by(BehaviorAffordance.confidence.desc())
        )
        return list(result.scalars().all())

    async def find_by_affordance_type(
        self, affordance_type: str
    ) -> list[BehaviorAffordance]:
        result = await self.db.execute(
            select(BehaviorAffordance).where(
                BehaviorAffordance.affordance_type == affordance_type
            ).order_by(BehaviorAffordance.confidence.desc())
        )
        return list(result.scalars().all())

    async def create(
        self,
        *,
        place_id: int,
        affordance_type: str,
        confidence: float = 0.8,
        source: str = "seed",
    ) -> BehaviorAffordance:
        record = BehaviorAffordance(
            place_id=place_id,
            affordance_type=affordance_type,
            confidence=confidence,
            source=source,
        )
        self.db.add(record)
        await self.db.flush()
        return record
