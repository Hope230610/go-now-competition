"""Repository for RecommendationExplainability entity (immutable audit trail)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.recommendation_explainability import (
    RecommendationExplainability,
)


class RecommendationExplainabilityRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        *,
        session_id: int,
        recommendation_item_id: int,
        scene_resolution_log_id: int | None = None,
        reasoning_chain: dict,
        rationale_key: str | None = None,
    ) -> RecommendationExplainability:
        record = RecommendationExplainability(
            session_id=session_id,
            recommendation_item_id=recommendation_item_id,
            scene_resolution_log_id=scene_resolution_log_id,
            reasoning_chain=reasoning_chain,
            rationale_key=rationale_key,
        )
        self.db.add(record)
        await self.db.flush()
        return record

    async def get_by_item_id(
        self, recommendation_item_id: int
    ) -> RecommendationExplainability | None:
        result = await self.db.execute(
            select(RecommendationExplainability).where(
                RecommendationExplainability.recommendation_item_id
                == recommendation_item_id
            )
        )
        return result.scalar_one_or_none()

    async def get_scene_rationale_counts(
        self,
        days: int = 30,
    ) -> dict[str, dict[str, int]]:
        """Get aggregated scene and rationale counts for analytics."""
        from datetime import datetime, timezone, timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        result = await self.db.execute(
            select(
                RecommendationExplainability.rationale_key,
                func.count().label("count"),
            ).where(
                RecommendationExplainability.created_at > cutoff,
                RecommendationExplainability.rationale_key.isnot(None),
            ).group_by(RecommendationExplainability.rationale_key)
        )
        rationale_counts = {row.rationale_key: row.count for row in result}

        result2 = await self.db.execute(
            select(RecommendationExplainability)
            .where(RecommendationExplainability.created_at > cutoff)
        )
        scene_counts: dict[str, int] = {}
        for record in result2.scalars():
            chain = record.reasoning_chain or {}
            scene_id = chain.get("scene_id")
            if scene_id:
                scene_counts[scene_id] = scene_counts.get(scene_id, 0) + 1

        return {
            "scene_counts": scene_counts,
            "rationale_counts": rationale_counts,
        }
