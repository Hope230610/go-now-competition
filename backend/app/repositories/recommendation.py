"""Minimal repository for Recommendation."""

from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.enums import FeedbackStatus
from app.models import Recommendation
from app.models.emotion.emotion_session import EmotionSession


class RecommendationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        session_id: int,
        user_id: int,
        strategy_used: str,
        total_items: int,
    ) -> Recommendation:
        rec = Recommendation(
            session_id=session_id,
            user_id=user_id,
            strategy_used=strategy_used,
            total_items=total_items,
        )
        self.db.add(rec)
        await self.db.flush()
        return rec

    async def get_by_id(self, recommendation_id: int) -> Recommendation | None:
        result = await self.db.execute(
            select(Recommendation).where(Recommendation.id == recommendation_id)
        )
        return result.scalar_one_or_none()

    async def get_by_session_id(self, session_id: int) -> Recommendation | None:
        result = await self.db.execute(
            select(Recommendation).where(Recommendation.session_id == session_id)
        )
        return result.scalar_one_or_none()

    async def get_pending_feedback(self, user_id: int) -> Recommendation | None:
        from sqlalchemy.orm import joinedload
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        result = await self.db.execute(
            select(Recommendation)
            .options(joinedload(Recommendation.session))
            .where(
                Recommendation.user_id == user_id,
                Recommendation.feedback_status == FeedbackStatus.PENDING,
                Recommendation.created_at > cutoff,
            )
            .order_by(Recommendation.created_at.desc())
            .limit(1)
        )
        return result.unique().scalar_one_or_none()

    async def get_by_public_id(self, public_id: str) -> Recommendation | None:
        result = await self.db.execute(
            select(Recommendation).where(Recommendation.public_id == public_id)
        )
        return result.scalar_one_or_none()

    async def get_completed_outings(
        self, user_id: int, limit: int = 20, offset: int = 0
    ) -> list[Recommendation]:
        """Fetch user's completed outings (went_out=True, feedback submitted)."""
        result = await self.db.execute(
            select(Recommendation)
            .options(
                joinedload(Recommendation.items),
                joinedload(Recommendation.session),
            )
            .where(
                Recommendation.user_id == user_id,
                Recommendation.went_outcome == True,  # noqa: E712
                Recommendation.feedback_status == FeedbackStatus.COMPLETED,
            )
            .order_by(Recommendation.feedback_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().unique().all())

    async def get_last_successful_outing(
        self, user_id: int, lookback_days: int = 14
    ) -> Recommendation | None:
        """Fetch the most recent successful outing for memory recall.

        Success = went_outcome=True AND mood_after NOT IN ('worse', None).
        Joins EmotionSession → EmotionAnalysis for emotion context.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
        result = await self.db.execute(
            select(Recommendation)
            .options(
                joinedload(Recommendation.items),
                joinedload(Recommendation.session)
                .joinedload(EmotionSession.emotion_analysis),
            )
            .where(
                Recommendation.user_id == user_id,
                Recommendation.went_outcome == True,  # noqa: E712
                Recommendation.mood_after.notin_(["worse", None]),
                Recommendation.feedback_at > cutoff,
                Recommendation.feedback_status == FeedbackStatus.COMPLETED,
            )
            .order_by(Recommendation.feedback_at.desc())
            .limit(1)
        )
        return result.unique().scalar_one_or_none()

    async def get_outing_count(self, user_id: int) -> int:
        """Count user's completed outings."""
        result = await self.db.execute(
            select(func.count(Recommendation.id)).where(
                Recommendation.user_id == user_id,
                Recommendation.went_outcome == True,  # noqa: E712
                Recommendation.feedback_status == FeedbackStatus.COMPLETED,
            )
        )
        return result.scalar_one()
