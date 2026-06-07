"""FeedbackAggregator — computes success rates from feedback for scoring (P2).

Queries RecommendationFeedback + Recommendation tables to produce
per-activity_type success rates with explicit/implicit weighting.
Consumed by ScoringService via PipelineAdapter.

Section 7: Also computes per-place confirmation_rate and visit_rate
for POIRetrievalService ranking adjustment.
"""

from __future__ import annotations

from datetime import timedelta, datetime, timezone

import structlog
from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

MIN_DATA_POINTS = 10
AGGREGATION_WINDOW_DAYS = 90

# Place-level feedback actions (Section 7)
_PLACE_FEEDBACK_ACTIONS = {"place_confirmed", "place_wrong", "place_visited"}


async def compute_success_rates(
    db: AsyncSession,
    user_id: int,
) -> dict:
    """Compute weighted success rates for all activity_types.

    Returns:
        {
            "success_rate": float,  # global success rate
            "place_type_success": {
                "outdoor": 0.72,
                "indoor": 0.65,
                ...
            }
        }

    Falls back to empty dict on any error (ScoringService defaults to 0.0).
    """
    try:
        from app.models.recommendation.recommendation_feedback import (
            RecommendationFeedback,
        )
        from app.models.recommendation.recommendation_item import (
            RecommendationItem,
        )

        cutoff = datetime.now(timezone.utc) - timedelta(
            days=AGGREGATION_WINDOW_DAYS
        )

        # Aggregate per-activity_type from recommendation_feedback + items
        # We need to join feedback -> recommendation_item -> get activity_type
        # from metadata_.space_archetype or similar
        # NOTE: Select specific columns instead of the full model to avoid
        # referencing columns (like scene_id) that may not exist in the DB yet.
        stmt = (
            select(
                RecommendationFeedback.id,
                RecommendationFeedback.user_id,
                RecommendationFeedback.feedback_type,
                RecommendationFeedback.feedback_value,
                RecommendationFeedback.feedback_action,
                RecommendationFeedback.metadata_,
                RecommendationFeedback.recommendation_item_id,
                RecommendationFeedback.created_at,
            )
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
        result = await db.execute(stmt)
        feedbacks = list(result.all())

        if not feedbacks:
            return {"success_rate": 0.0, "place_type_success": {}}

        # Global success rate
        total_weighted = 0.0
        positive_weighted = 0.0
        for fb in feedbacks:
            weight = 1.0 if fb.feedback_type == "explicit" else 0.3
            total_weighted += weight
            if fb.feedback_value >= 0.5:
                positive_weighted += weight

        global_rate = (
            positive_weighted / total_weighted if total_weighted > 0 else 0.0
        )

        # Per-place-type aggregation
        # Use feedback metadata or item metadata to derive activity_type
        place_type_data: dict[str, list[tuple[float, float]]] = {}
        for fb in feedbacks:
            # Try to get activity_type from metadata
            activity_type = None
            if fb.metadata_ and isinstance(fb.metadata_, dict):
                activity_type = fb.metadata_.get("place_type")

            if activity_type is None:
                activity_type = "unknown"

            weight = 1.0 if fb.feedback_type == "explicit" else 0.3
            place_type_data.setdefault(activity_type, []).append(
                (fb.feedback_value, weight)
            )

        place_type_success = {}
        for ptype, values in place_type_data.items():
            if len(values) < MIN_DATA_POINTS:
                continue
            tw = sum(w for _, w in values)
            pw = sum(v * w for v, w in values)
            place_type_success[ptype] = round(pw / tw, 4) if tw > 0 else 0.0

        return {
            "success_rate": round(global_rate, 4),
            "place_type_success": place_type_success,
        }

    except Exception as e:
        # Rollback to clear the failed transaction state in asyncpg.
        # Without this, every subsequent query on this session fails
        # with InFailedSQLTransactionError.
        await db.rollback()
        logger.warning(
            "feedback_aggregator.error",
            user_id=user_id,
            error=str(e),
        )
        return {"success_rate": 0.0, "place_type_success": {}}


async def compute_place_quality(
    db: AsyncSession,
    place_id: int | None = None,
    place_name: str | None = None,
) -> dict[str, float]:
    """Compute per-place quality signals from feedback (Section 7).

    Returns:
        {
            "confirmation_rate": float,  # place_confirmed / (confirmed + wrong)
            "visit_rate": float,         # place_visited / total place feedbacks
        }

    Used by POIRetrievalService as a +/-0.15 ranking adjustment.
    Prefers place_id; falls back to place_name match in metadata.
    """
    try:
        from app.models.recommendation.recommendation_feedback import (
            RecommendationFeedback,
        )
        from app.models.recommendation.recommendation_item import (
            RecommendationItem,
        )

        cutoff = datetime.now(timezone.utc) - timedelta(days=AGGREGATION_WINDOW_DAYS)

        stmt = (
            select(
                RecommendationFeedback.id,
                RecommendationFeedback.feedback_action,
                RecommendationFeedback.recommendation_item_id,
                RecommendationFeedback.created_at,
            )
            .join(
                RecommendationItem,
                RecommendationFeedback.recommendation_item_id == RecommendationItem.id,
            )
            .where(RecommendationFeedback.created_at >= cutoff)
            .where(RecommendationFeedback.feedback_action.in_(list(_PLACE_FEEDBACK_ACTIONS)))
        )

        if place_id is not None:
            stmt = stmt.where(RecommendationItem.place_id == place_id)
        elif place_name:
            stmt = stmt.where(
                RecommendationItem.metadata_.op("->>")("location_name") == place_name
            )
        else:
            return {"confirmation_rate": 0.0, "visit_rate": 0.0}

        result = await db.execute(stmt)
        feedbacks = list(result.all())

        if not feedbacks:
            return {"confirmation_rate": 0.0, "visit_rate": 0.0}

        confirmed = sum(1 for fb in feedbacks if fb.feedback_action == "place_confirmed")
        wrong = sum(1 for fb in feedbacks if fb.feedback_action == "place_wrong")
        visited = sum(1 for fb in feedbacks if fb.feedback_action == "place_visited")
        total = len(feedbacks)

        confirmation_denom = confirmed + wrong
        confirmation_rate = confirmed / confirmation_denom if confirmation_denom > 0 else 0.0
        visit_rate = visited / total if total > 0 else 0.0

        return {
            "confirmation_rate": round(confirmation_rate, 4),
            "visit_rate": round(visit_rate, 4),
        }

    except Exception as e:
        await db.rollback()
        logger.warning(
            "feedback_aggregator.place_quality.error",
            place_id=place_id,
            place_name=place_name,
            error=str(e),
        )
        return {"confirmation_rate": 0.0, "visit_rate": 0.0}


async def compute_rank_selection_rate(
    db: AsyncSession,
    user_id: int,
) -> dict:
    """Compute per-rank selection rates from Top-K selection feedback.

    Returns:
        {
            "rank_selection_rate": {1: float, 2: float, 3: float},
            "rank_divergence_signal": bool,
            "total_selection_events": int,
        }
    """
    try:
        from app.models.recommendation.recommendation_feedback import (
            RecommendationFeedback,
        )

        cutoff_90d = datetime.now(timezone.utc) - timedelta(days=AGGREGATION_WINDOW_DAYS)
        cutoff_30d = datetime.now(timezone.utc) - timedelta(days=30)

        stmt = (
            select(RecommendationFeedback)
            .where(RecommendationFeedback.user_id == user_id)
            .where(RecommendationFeedback.created_at >= cutoff_90d)
            .where(RecommendationFeedback.metadata_.has_key("selection_context"))
        )

        result = await db.execute(stmt)
        feedbacks = result.scalars().all()

        rank_counts: dict[int, int] = {1: 0, 2: 0, 3: 0}
        rank_counts_30d: dict[int, int] = {1: 0, 2: 0, 3: 0}

        for fb in feedbacks:
            ctx = (fb.metadata_ or {}).get("selection_context", {})
            rank = ctx.get("selected_rank")
            if rank in (1, 2, 3):
                rank_counts[rank] += 1
                if fb.created_at >= cutoff_30d:
                    rank_counts_30d[rank] += 1

        total = sum(rank_counts.values())
        total_30d = sum(rank_counts_30d.values())

        rank_selection_rate = {
            r: round(count / total, 4) if total > 0 else 0.0
            for r, count in rank_counts.items()
        }

        rank1_rate_30d = rank_counts_30d[1] / total_30d if total_30d > 0 else 0.0
        rank_divergence = total_30d >= 10 and rank1_rate_30d < 0.5

        if rank_divergence:
            logger.info(
                "feedback_aggregator.rank_divergence",
                user_id=user_id,
                rank1_rate_30d=round(rank1_rate_30d, 4),
                total_30d=total_30d,
            )

        return {
            "rank_selection_rate": rank_selection_rate,
            "rank_divergence_signal": rank_divergence,
            "total_selection_events": total,
        }

    except Exception as e:
        await db.rollback()
        logger.warning(
            "feedback_aggregator.rank_selection.error",
            user_id=user_id,
            error=str(e),
        )
        return {
            "rank_selection_rate": {1: 0.0, 2: 0.0, 3: 0.0},
            "rank_divergence_signal": False,
            "total_selection_events": 0,
        }