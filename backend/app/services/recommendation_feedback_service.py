"""RecommendationFeedbackService — explicit and implicit feedback collection (P2)."""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.recommendation_feedback import RecommendationFeedbackRepository

logger = structlog.get_logger(__name__)

# Feedback value mappings
EXPLICIT_VALUES = {
    "like": 1.0,
    "dislike": 0.0,
    "skip": 0.2,
    # Place-level feedback (Section 7)
    "place_confirmed": 1.0,
    "place_wrong": 0.0,
    "place_visited": 0.8,
}

IMPLICIT_VALUES = {
    "click_through": 0.5,
}

MIN_DWELL_SECONDS = 3.0


class RecommendationFeedbackService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._repo = RecommendationFeedbackRepository(db)

    async def submit_explicit_feedback(
        self,
        *,
        user_id: int,
        session_id: int,
        recommendation_item_id: int,
        feedback_action: str,
        correct_place_name: str | None = None,
    ) -> dict:
        """Submit explicit feedback (like/dislike/skip/place_confirmed/place_wrong/place_visited)."""
        if feedback_action not in EXPLICIT_VALUES:
            raise ValueError(f"Invalid explicit action: {feedback_action}")

        feedback_value = EXPLICIT_VALUES[feedback_action]

        # Check for duplicate within 24h
        recent_count = await self._repo.count_recent_by_item(
            user_id, recommendation_item_id, hours=24
        )
        metadata_ = None
        if recent_count > 0:
            metadata_ = {"is_duplicate": True}

        # Store correct_place_name in metadata for place_wrong feedback
        if feedback_action == "place_wrong" and correct_place_name:
            metadata_ = metadata_ or {}
            metadata_["correct_place_name"] = correct_place_name

        fb = await self._repo.create_feedback(
            user_id=user_id,
            session_id=session_id,
            recommendation_item_id=recommendation_item_id,
            feedback_type="explicit",
            feedback_action=feedback_action,
            feedback_value=feedback_value,
            metadata_=metadata_,
        )

        logger.info(
            "feedback.explicit.submitted",
            user_id=user_id,
            item_id=recommendation_item_id,
            action=feedback_action,
            is_duplicate=metadata_ is not None,
        )

        return {
            "id": fb.id,
            "public_id": str(fb.public_id),
            "feedback_type": "explicit",
            "feedback_action": feedback_action,
            "feedback_value": feedback_value,
            "created_at": fb.created_at.isoformat() if fb.created_at else None,
        }

    async def submit_implicit_feedback(
        self,
        *,
        user_id: int,
        session_id: int,
        recommendation_item_id: int,
        feedback_action: str,
        dwell_seconds: float | None = None,
    ) -> dict | None:
        """Submit implicit feedback (click_through, dwell).

        Returns None if dwell is below threshold.
        """
        if feedback_action == "dwell":
            if dwell_seconds is None or dwell_seconds < MIN_DWELL_SECONDS:
                logger.info(
                    "feedback.implicit.discarded_below_threshold",
                    user_id=user_id,
                    dwell_seconds=dwell_seconds,
                )
                return None
            feedback_value = min(dwell_seconds / 60.0, 1.0)
        elif feedback_action == "click_through":
            feedback_value = IMPLICIT_VALUES.get("click_through", 0.5)
            dwell_seconds = None
        else:
            raise ValueError(f"Invalid implicit action: {feedback_action}")

        fb = await self._repo.create_feedback(
            user_id=user_id,
            session_id=session_id,
            recommendation_item_id=recommendation_item_id,
            feedback_type="implicit",
            feedback_action=feedback_action,
            feedback_value=feedback_value,
            dwell_seconds=dwell_seconds,
        )

        logger.info(
            "feedback.implicit.submitted",
            user_id=user_id,
            item_id=recommendation_item_id,
            action=feedback_action,
            value=feedback_value,
        )

        return {
            "id": fb.id,
            "public_id": str(fb.public_id),
            "feedback_type": "implicit",
            "feedback_action": feedback_action,
            "feedback_value": feedback_value,
            "created_at": fb.created_at.isoformat() if fb.created_at else None,
        }

    async def get_feedback_stats(self, user_id: int) -> dict:
        """Get aggregated feedback statistics for a user."""
        feedbacks = await self._repo.get_by_user(user_id)
        total = len(feedbacks)

        if total == 0:
            return {
                "total_feedbacks": 0,
                "success_rate": 0.0,
                "place_type_success": {},
                "data_points_by_type": {},
            }

        positive = sum(1 for fb in feedbacks if fb.feedback_value >= 0.5)
        success_rate = positive / total if total > 0 else 0.0

        return {
            "total_feedbacks": total,
            "success_rate": round(success_rate, 4),
            "place_type_success": {},
            "data_points_by_type": {},
        }
