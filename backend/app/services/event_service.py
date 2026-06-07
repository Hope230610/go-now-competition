"""EventService — ingests behavioral events and updates Recommendation lifecycle."""

from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import RecommendationStatus
from app.repositories.behavior_state import BehaviorStateRepository
from app.repositories.interaction_log import InteractionLogRepository
from app.repositories.recommendation import RecommendationRepository

logger = structlog.get_logger(__name__)

ALLOWED_EVENT_TYPES = frozenset({
    "recommendation_delivered",
    "recommendation_clicked",
    "recommendation_saved",
    "recommendation_unsaved",
    "feedback_submitted",
    "place_collected",
    "place_uncollected",
    "result_page_viewed",
    "scroll_back_detected",
    "text_selection_detected",
    # MBAL: Action lifecycle events
    "navigation_opened",
    "departure_started",
    "arrival_confirmed",
    "action_abandoned",
    "return_after_action",
    "delayed_reflection",
})

# Behavior state transition rules for collection events
_COLLECTION_STATE_TRANSITIONS = {
    "frozen": "resistant",
    "resistant": "activated",
    "activated": "exploring",
}


class EventService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._log_repo = InteractionLogRepository(db)
        self._rec_repo = RecommendationRepository(db)

    async def ingest_event(
        self,
        *,
        session_id: int,
        user_id: int | None = None,
        trace_id: str | None = None,
        event_type: str,
        event_data: dict | None = None,
    ) -> None:
        if event_type not in ALLOWED_EVENT_TYPES:
            raise ValueError(f"Invalid event_type: {event_type}")

        await self._log_repo.create_event(
            session_id=session_id,
            user_id=user_id,
            trace_id=trace_id,
            event_type=event_type,
            event_data=event_data,
        )

        # Handle recommendation lifecycle events
        if event_type in ("recommendation_delivered", "recommendation_clicked"):
            await self._handle_recommendation_event(session_id, event_type)

        # Handle save/unsave events
        if event_type in ("recommendation_saved", "recommendation_unsaved"):
            await self._handle_save_event(session_id, event_type)

        # Handle collection behavior state transitions
        if event_type == "place_collected" and user_id:
            await self._handle_collection_behavior(user_id)

        # Handle action lifecycle events
        if event_type in (
            "navigation_opened", "departure_started",
            "arrival_confirmed", "action_abandoned", "delayed_reflection",
        ):
            await self._handle_action_event(session_id, event_type)

        await self.db.flush()
        logger.info(
            "event.ingested",
            session_id=session_id,
            event_type=event_type,
        )

    async def _handle_recommendation_event(
        self, session_id: int, event_type: str
    ) -> None:
        """Update recommendation lifecycle state."""
        rec = await self._rec_repo.get_by_session_id(session_id)
        if rec is None:
            return

        now = datetime.now(timezone.utc)

        if event_type == "recommendation_delivered":
            if rec.status == RecommendationStatus.GENERATED:
                rec.status = RecommendationStatus.DELIVERED
                rec.delivered_at = now

        elif event_type == "recommendation_clicked":
            if rec.status in (RecommendationStatus.DELIVERED, RecommendationStatus.VIEWED):
                rec.status = RecommendationStatus.ACTED_ON
                rec.acted_at = now
            # Write viewed_at if not already set (fixes Break Point #3)
            if rec.viewed_at is None:
                rec.viewed_at = now

    async def _handle_save_event(
        self, session_id: int, event_type: str
    ) -> None:
        """Handle recommendation save/unsave events."""
        rec = await self._rec_repo.get_by_session_id(session_id)
        if rec is None:
            return

        # Store save state in recommendation metadata for future reference
        # The actual collection is handled by place_collected/place_uncollected events
        logger.info(
            "recommendation.save_event",
            session_id=session_id,
            event_type=event_type,
        )

    async def _handle_action_event(
        self, session_id: int, event_type: str
    ) -> None:
        """Update recommendation lifecycle for action-phase events."""
        rec = await self._rec_repo.get_by_session_id(session_id)
        if rec is None:
            return

        now = datetime.now(timezone.utc)

        _ACTION_LIFECYCLE_MAP = {
            "navigation_opened": RecommendationStatus.NAVIGATING,
            "departure_started": RecommendationStatus.DEPARTED,
            "arrival_confirmed": RecommendationStatus.ARRIVED,
            "action_abandoned": RecommendationStatus.ACTION_ABANDONED,
            "delayed_reflection": RecommendationStatus.COMPLETED,
        }

        target_status = _ACTION_LIFECYCLE_MAP.get(event_type)
        if target_status and rec.status in (
            RecommendationStatus.ACTED_ON,
            RecommendationStatus.NAVIGATING,
            RecommendationStatus.DEPARTED,
            RecommendationStatus.ARRIVED,
        ):
            rec.status = target_status

    async def _handle_collection_behavior(self, user_id: int) -> None:
        """Update behavior state on place_collected event.

        Transitions: frozen→resistant→activated→exploring
        Already exploring: increment momentum.
        """
        behavior_repo = BehaviorStateRepository(self.db)
        state = await behavior_repo.get_by_user_id(user_id)

        if state is None:
            # First collection ever — create resistant state
            await behavior_repo.upsert(
                user_id=user_id,
                current_state="resistant",
                momentum=0.1,
                resistance_level=0.4,
                activation_capacity=0.6,
            )
            return

        current = state.current_state
        next_state = _COLLECTION_STATE_TRANSITIONS.get(current)

        if next_state:
            await behavior_repo.upsert(
                user_id=user_id,
                current_state=next_state,
                momentum=min(state.momentum + 0.1, 1.0),
                resistance_level=max(state.resistance_level - 0.1, 0.0),
                activation_capacity=min(state.activation_capacity + 0.1, 1.0),
            )
        elif current == "exploring":
            # Already exploring — just boost momentum
            await behavior_repo.upsert(
                user_id=user_id,
                current_state="exploring",
                momentum=min(state.momentum + 0.05, 1.0),
                resistance_level=state.resistance_level,
                activation_capacity=min(state.activation_capacity + 0.05, 1.0),
            )
