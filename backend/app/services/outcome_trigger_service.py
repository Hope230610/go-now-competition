"""OutcomeTriggerService — creates PendingEvaluation at recommendation time.

Invoked by PipelineAdapter._persist_results() after RecommendationItem
persistence. Creates a PendingEvaluation in the same transaction.

Skips for fallback/degraded recommendations (no full pipeline execution).
"""

from __future__ import annotations

import structlog

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.runtime.pending_evaluation import PendingEvaluation

logger = structlog.get_logger(__name__)

# Default evaluation windows
DEFAULT_WINDOWS = ["24h", "7d"]


class OutcomeTriggerService:
    """Creates PendingEvaluation records at recommendation persistence time."""

    async def create_pending_evaluations(
        self,
        db: AsyncSession,
        *,
        recommendation_item_ids: list[int],
        user_id: int,
        valence: float,
        is_fallback: bool = False,
    ) -> int:
        """Create PendingEvaluation for each recommendation item.

        Returns the number of pending evaluations created.
        Skips silently if is_fallback=True (degraded pipeline path).
        """
        if is_fallback:
            logger.debug("outcome_trigger.skip", reason="fallback_path")
            return 0

        if not recommendation_item_ids:
            return 0

        # Clamp valence to valid range
        valence = max(-1.0, min(1.0, valence))

        count = 0
        for window in DEFAULT_WINDOWS:
            for item_id in recommendation_item_ids:
                pe = PendingEvaluation(
                    recommendation_item_id=item_id,
                    user_id=user_id,
                    valence_at_recommendation=valence,
                    evaluation_window=window,
                    status="pending",
                )
                db.add(pe)
                count += 1

        logger.info(
            "outcome_trigger.created",
            user_id=user_id,
            item_count=len(recommendation_item_ids),
            evaluations_created=count,
        )
        return count
