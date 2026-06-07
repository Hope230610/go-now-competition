"""FeedbackService — processes user feedback and updates behavior statistics."""

from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import FeedbackStatus
from app.repositories.interaction_log import InteractionLogRepository
from app.repositories.recommendation import RecommendationRepository

logger = structlog.get_logger(__name__)


class FeedbackService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._log_repo = InteractionLogRepository(db)
        self._rec_repo = RecommendationRepository(db)

    async def submit_feedback(
        self,
        *,
        session_id: int,
        user_id: int,
        recommendation_item_id: str,
        went_out: bool,
        satisfaction: int | None = None,
        mood_after: str | None = None,
        selection_context: dict | None = None,
    ) -> None:
        rec = await self._rec_repo.get_by_session_id(session_id)
        if rec is None:
            raise ValueError(f"No recommendation found for session {session_id}")

        now = datetime.now(timezone.utc)

        # Build complete event_data with behavioral context
        # (fixes Break Points #4-6: BehaviorAggregator reads archetype/emotion/intervention_type)
        first_item = rec.items[0] if rec.items else None
        item_meta = first_item.metadata_ if first_item and first_item.metadata_ else {}

        emotion_label = None
        if rec.session and rec.session.emotion_analysis:
            emotion_label = rec.session.emotion_analysis.primary_emotion

        intervention_type = None
        if rec.session and rec.session.experiment_context:
            intervention_type = rec.session.experiment_context.get("variant")

        await self._log_repo.create_event(
            session_id=session_id,
            user_id=user_id,
            event_type="feedback_submitted",
            event_data={
                "recommendation_item_id": recommendation_item_id,
                "went_out": went_out,
                "satisfaction": satisfaction,
                "mood_after": mood_after,
                # Behavioral context (consumed by BehaviorAggregator.extract_patterns)
                "archetype": item_meta.get("space_archetype"),
                "emotion": emotion_label,
                "intervention_type": intervention_type,
                "place_type": item_meta.get("activity_type"),
                # Top-K selection context
                "selection_context": selection_context,
            },
        )

        rec.went_outcome = went_out
        rec.satisfaction = satisfaction
        rec.mood_after = mood_after
        rec.feedback_at = now
        rec.feedback_status = FeedbackStatus.COMPLETED

        if went_out and satisfaction is not None:
            rec.outcome_score = satisfaction / 5.0
        elif went_out:
            rec.outcome_score = 0.5
        else:
            rec.outcome_score = 0.0

        await self.db.flush()
        logger.info(
            "feedback.submitted",
            session_id=session_id,
            went_out=went_out,
            satisfaction=satisfaction,
        )

        # Backfill BehaviorPolicyLog outcome (Behavior Control Layer v1)
        try:
            from app.repositories.behavior_policy_log import BehaviorPolicyLogRepository
            bpl_repo = BehaviorPolicyLogRepository(self.db)
            await bpl_repo.update_outcome(
                session_id=session_id,
                went_outcome=went_out,
                satisfaction=satisfaction,
                mood_after=mood_after,
            )
        except Exception as e:
            logger.warning(
                "behavior_policy_log.backfill_failed",
                session_id=session_id,
                error=str(e),
                exc_info=True,
            )

        # Phase A: Close the causal loop — recompute behavioral state
        try:
            from app.services.behavior.behavior_aggregator import compute as compute_behavior
            from app.repositories.behavior_state import BehaviorStateRepository

            state_data = await compute_behavior(self.db, user_id)

            # Update trajectory: append current state, trim to last 10
            state_repo = BehaviorStateRepository(self.db)
            existing = await state_repo.get_by_user_id(user_id)
            existing_trajectory = (existing.trajectory if existing and existing.trajectory else [])

            new_entry = {
                "state": state_data["current_state"],
                "timestamp": now.isoformat(),
                "emotion": state_data.get("last_emotion"),
                "archetype": state_data.get("last_archetype"),
                "outcome": "success" if went_out else "no_go",
                "place_type_success": state_data.get("place_type_success", {}),
                "intervention_type_success": state_data.get("intervention_type_success", {}),
            }
            updated_trajectory = list(existing_trajectory) + [new_entry]
            updated_trajectory = updated_trajectory[-10:]  # keep last 10

            await state_repo.upsert(
                user_id=user_id,
                current_state=state_data["current_state"],
                momentum=state_data["momentum"],
                resistance_level=state_data["resistance_level"],
                activation_capacity=state_data["activation_capacity"],
                last_emotion=state_data.get("last_emotion"),
                last_archetype=state_data.get("last_archetype"),
                last_intervention=state_data.get("last_intervention"),
                recent_patterns=state_data.get("recent_patterns", []),
                trajectory=updated_trajectory,
                success_signal=state_data["success_signal"],
            )
            logger.info(
                "behavior.state.updated",
                user_id=user_id,
                new_state=state_data["current_state"],
                momentum=state_data["momentum"],
            )
        except Exception as e:
            logger.error(
                "behavior.state.update_failed",
                user_id=user_id,
                error=str(e),
                exc_info=True,
            )
