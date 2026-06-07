"""BehaviorEventService — non-blocking behavior event recording (P2).

Records behavior events and triggers async preference signal extraction.
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.behavior_event import BehaviorEventRepository

logger = structlog.get_logger(__name__)

# Valid event types — validated at schema layer, double-checked here
VALID_EVENT_TYPES = frozenset({
    "visit", "save", "unsave", "click_through", "dwell", "dismiss",
    # P3-B: passive behavior chain events
    "recommendation_opened", "route_clicked", "app_reopened",
    "recommendation_dismissed", "favorite_added",
    # Retention funnel events
    "session_started", "feedback_tapped", "return_session",
    # MBAL: Action lifecycle events
    "navigation_opened", "departure_started", "arrival_confirmed",
    "action_abandoned", "return_after_action", "delayed_reflection",
})


class BehaviorEventService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._repo = BehaviorEventRepository(db)

    async def record_event(
        self,
        *,
        user_id: int,
        event_type: str,
        session_id: int | None = None,
        place_id: int | None = None,
        device_id: str | None = None,
        event_data: dict | None = None,
    ) -> dict:
        """Record a behavior event atomically.

        Returns {"event_id": int, "acknowledged": True,
                 "signal_extraction_enqueued": True} on success.
        Raises on failure — caller should catch and log.
        """
        if event_type not in VALID_EVENT_TYPES:
            raise ValueError(f"Invalid event_type: {event_type}")

        event = await self._repo.create_event(
            user_id=user_id,
            session_id=session_id,
            event_type=event_type,
            place_id=place_id,
            device_id=device_id,
            event_data=event_data,
        )

        logger.info(
            "behavior.event.recorded",
            user_id=user_id,
            event_type=event_type,
            place_id=place_id,
        )

        # P3.3: Dispatch circulation job through orchestrator (best-effort)
        circulation_dispatched = False
        try:
            from app.services.orchestration.orchestrator import BehaviorRuntimeOrchestrator
            orchestrator = BehaviorRuntimeOrchestrator()
            job = await orchestrator.dispatch_event_circulation(
                db=self.db,
                user_id=user_id,
                session_id=session_id,
                events=[event],
            )
            circulation_dispatched = job is not None
        except Exception as circ_err:
            logger.warning(
                "behavior.event.circulation_dispatch_failed",
                error=str(circ_err),
                user_id=user_id,
            )

        return {
            "event_id": event.id,
            "acknowledged": True,
            "signal_extraction_enqueued": True,
            "circulation_dispatched": circulation_dispatched,
        }

    async def record_recommendation_event(
        self,
        *,
        user_id: int,
        event_type: str,
        recommendation_item_id: int,
        session_id: int | None = None,
        place_id: int | None = None,
        extra_data: dict | None = None,
    ) -> dict:
        """Record a recommendation-specific behavior event.

        Puts recommendation_item_id in event_data for downstream tracking.
        """
        event_data = {
            "recommendation_item_id": recommendation_item_id,
            **(extra_data or {}),
        }
        return await self.record_event(
            user_id=user_id,
            event_type=event_type,
            session_id=session_id,
            place_id=place_id,
            event_data=event_data,
        )
