"""SceneFeedbackService — 场景反馈循环服务。

Handles scene-level feedback aggregation and scene_place affinity updates
based on user feedback signals.
"""

from __future__ import annotations

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recommendation.recommendation_feedback import RecommendationFeedback
from app.repositories.place_scene import PlaceSceneRepository

logger = structlog.get_logger(__name__)

POSITIVE_FEEDBACK_THRESHOLD = 0.5
MIN_FEEDBACKS_FOR_AGGREGATION = 5
AFFINITY_BOOST = 0.05
AFFINITY_DECAY = 0.03
AFFINITY_CAP = 1.0
AFFINITY_FLOOR = 0.1


class SceneFeedbackService:
    """Aggregate scene-level feedback and update place-scene affinities."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._place_scene_repo = PlaceSceneRepository(db)

    async def get_scene_stats(
        self, user_id: int
    ) -> list[dict]:
        """Get per-scene feedback statistics for a user.

        Returns list of {scene_id, total, positive_rate, avg_dwell} dicts.
        Only includes scenes with >= MIN_FEEDBACKS_FOR_AGGREGATION feedbacks.
        """
        result = await self.db.execute(
            select(
                RecommendationFeedback.scene_id,
                func.count().label("total"),
                func.avg(RecommendationFeedback.feedback_value).label("avg_value"),
                func.avg(RecommendationFeedback.dwell_seconds).label("avg_dwell"),
            ).where(
                RecommendationFeedback.user_id == user_id,
                RecommendationFeedback.scene_id.isnot(None),
            ).group_by(RecommendationFeedback.scene_id)
        )

        stats = []
        for row in result:
            if row.total >= MIN_FEEDBACKS_FOR_AGGREGATION:
                positive_count = await self._count_positive(
                    user_id, row.scene_id
                )
                stats.append({
                    "scene_id": row.scene_id,
                    "total_feedbacks": row.total,
                    "positive_rate": round(positive_count / row.total, 3),
                    "avg_dwell_seconds": (
                        round(row.avg_dwell, 1) if row.avg_dwell else None
                    ),
                })

        return stats

    async def update_affinity_from_feedback(
        self,
        *,
        place_id: int,
        scene_id: str,
        feedback_value: float,
    ) -> float | None:
        """Update scene_place affinity based on feedback.

        Positive feedback (>= 0.5): boost affinity by AFFINITY_BOOST
        Negative feedback (< 0.5): decay affinity by AFFINITY_DECAY

        Returns new affinity or None if no association exists.
        """
        current = await self._place_scene_repo.get_affinity(place_id, scene_id)
        if current is None:
            return None

        if feedback_value >= POSITIVE_FEEDBACK_THRESHOLD:
            new_affinity = min(AFFINITY_CAP, current + AFFINITY_BOOST)
        else:
            new_affinity = max(AFFINITY_FLOOR, current - AFFINITY_DECAY)

        await self._place_scene_repo.upsert_affinity(
            place_id=place_id,
            scene_id=scene_id,
            affinity=new_affinity,
            source="feedback",
        )

        logger.info(
            "scene_feedback.affinity_updated",
            place_id=place_id,
            scene_id=scene_id,
            old_affinity=current,
            new_affinity=new_affinity,
            feedback_value=feedback_value,
        )

        return new_affinity

    async def _count_positive(self, user_id: int, scene_id: str) -> int:
        """Count positive feedbacks for a scene."""
        result = await self.db.execute(
            select(func.count()).select_from(RecommendationFeedback).where(
                RecommendationFeedback.user_id == user_id,
                RecommendationFeedback.scene_id == scene_id,
                RecommendationFeedback.feedback_value >= POSITIVE_FEEDBACK_THRESHOLD,
            )
        )
        return result.scalar() or 0
