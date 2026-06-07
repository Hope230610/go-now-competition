# -*- coding: utf-8 -*-
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.infra.scoring_weight_config import ScoringWeightConfig


class ScoringWeightConfigRepository:

    DEFAULT_WEIGHTS: dict[str, float] = {
        'affinity': 0.25,
        'need_match': 0.20,
        'atmosphere_fit': 0.15,
        'preference': 0.15,
        'popularity': 0.10,
        'freshness': 0.10,
    }

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_weights(self) -> dict[str, float]:
        stmt = select(ScoringWeightConfig)
        rows = (await self._session.execute(stmt)).scalars().all()
        if not rows:
            return dict(self.DEFAULT_WEIGHTS)
        return {r.dimension: r.weight for r in rows}

    async def get_weight(self, dimension: str) -> float | None:
        stmt = select(ScoringWeightConfig).where(ScoringWeightConfig.dimension == dimension)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return row.weight if row else self.DEFAULT_WEIGHTS.get(dimension)

    async def update_weight(self, dimension: str, weight: float,
                            updated_by: str) -> ScoringWeightConfig:
        min_b, max_b = 0.05, 0.40
        if weight < min_b or weight > max_b:
            raise ValueError(f'Weight {weight} out of bounds [{min_b}, {max_b}] for {dimension}')
        stmt = (pg_insert(ScoringWeightConfig)
                .values(dimension=dimension, weight=weight, min_bound=min_b,
                        max_bound=max_b, updated_by=updated_by)
                .on_conflict_do_update(
                    index_elements=['dimension'],
                    set_={'weight': weight, 'updated_by': updated_by})
                .returning(ScoringWeightConfig))
        result = await self._session.execute(stmt)
        await self._session.flush()
        return result.scalar_one()

    async def validate_sum(self) -> bool:
        weights = await self.get_weights()
        return abs(sum(weights.values()) - 0.95) <= 0.01

    async def initialize_defaults(self) -> None:
        stmt = select(ScoringWeightConfig).limit(1)
        exists = (await self._session.execute(stmt)).scalar_one_or_none()
        if exists:
            return
        for dim, w in self.DEFAULT_WEIGHTS.items():
            self._session.add(ScoringWeightConfig(
                dimension=dim, weight=w, min_bound=0.05, max_bound=0.40))
        await self._session.flush()
