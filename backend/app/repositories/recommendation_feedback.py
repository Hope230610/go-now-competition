"""Repository for RecommendationFeedback — per-item feedback persistence and aggregation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recommendation.recommendation_feedback import RecommendationFeedback


class RecommendationFeedbackRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_feedback(
        self,
        *,
        user_id: int,
        session_id: int,
        recommendation_item_id: int,
        feedback_type: str,
        feedback_action: str,
        feedback_value: float,
        dwell_seconds: float | None = None,
        metadata_: dict | None = None,
    ) -> RecommendationFeedback:
        fb = RecommendationFeedback(
            user_id=user_id,
            session_id=session_id,
            recommendation_item_id=recommendation_item_id,
            feedback_type=feedback_type,
            feedback_action=feedback_action,
            feedback_value=feedback_value,
            dwell_seconds=dwell_seconds,
            metadata_=metadata_,
        )
        self.db.add(fb)
        await self.db.flush()
        return fb

    async def get_by_item(
        self, recommendation_item_id: int
    ) -> list[RecommendationFeedback]:
        stmt = (
            select(RecommendationFeedback)
            .where(
                RecommendationFeedback.recommendation_item_id
                == recommendation_item_id
            )
            .order_by(RecommendationFeedback.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_user(
        self,
        user_id: int,
        *,
        feedback_type: str | None = None,
    ) -> list[RecommendationFeedback]:
        stmt = (
            select(RecommendationFeedback)
            .where(RecommendationFeedback.user_id == user_id)
        )
        if feedback_type is not None:
            stmt = stmt.where(
                RecommendationFeedback.feedback_type == feedback_type
            )
        stmt = stmt.order_by(RecommendationFeedback.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count_recent_by_item(
        self, user_id: int, recommendation_item_id: int, hours: int = 24
    ) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        stmt = (
            select(func.count())
            .select_from(RecommendationFeedback)
            .where(
                and_(
                    RecommendationFeedback.user_id == user_id,
                    RecommendationFeedback.recommendation_item_id
                    == recommendation_item_id,
                    RecommendationFeedback.created_at >= cutoff,
                )
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar() or 0

    async def aggregate_success_rate(
        self,
        user_id: int,
        activity_type: str,
        days: int = 90,
    ) -> dict:
        """Compute weighted success rate for a user + activity_type.

        Uses explicit feedback at 1.0x and implicit at 0.3x weighting.
        Returns dict with success_rate, total_count, and breakdown.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        # Get all feedbacks for this user within the time window
        # We need to join with RecommendationItem to get activity_type
        from app.models.recommendation.recommendation_item import RecommendationItem

        stmt = (
            select(RecommendationFeedback)
            .join(
                RecommendationItem,
                RecommendationFeedback.recommendation_item_id
                == RecommendationItem.id,
            )
            .where(
                and_(
                    RecommendationFeedback.user_id == user_id,
                    RecommendationFeedback.created_at >= cutoff,
                )
            )
        )
        result = await self.db.execute(stmt)
        feedbacks = list(result.scalars().all())

        if not feedbacks:
            return {
                "success_rate": 0.0,
                "total_count": 0,
                "weighted_positive": 0.0,
                "weighted_total": 0.0,
            }

        weighted_positive = 0.0
        weighted_total = 0.0

        for fb in feedbacks:
            weight = 1.0 if fb.feedback_type == "explicit" else 0.3
            weighted_total += weight
            # Positive = feedback_value >= 0.5 (like, click_through, high dwell)
            if fb.feedback_value >= 0.5:
                weighted_positive += weight

        success_rate = (
            weighted_positive / weighted_total if weighted_total > 0 else 0.0
        )

        return {
            "success_rate": round(success_rate, 4),
            "total_count": len(feedbacks),
            "weighted_positive": round(weighted_positive, 4),
            "weighted_total": round(weighted_total, 4),
        }
