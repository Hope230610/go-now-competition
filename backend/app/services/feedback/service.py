"""FeedbackService — route event persistence with idempotency."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import RouteEvent

logger = logging.getLogger(__name__)

_IDEMPOTENCY_WINDOW = timedelta(seconds=1)


class FeedbackService:
    """Persist route behavior events with idempotency protection."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def record_event(
        self,
        user_id: int,
        route_id: str,
        event_type: str,
        poi_id: str | None = None,
        metadata: dict | None = None,
    ) -> tuple[RouteEvent, bool]:
        """Record a route event. Returns (event, was_created).

        Idempotent: duplicate events within 1 second are deduplicated.
        """
        # Check for recent duplicate
        cutoff = datetime.now(timezone.utc) - _IDEMPOTENCY_WINDOW
        stmt = select(RouteEvent).where(
            RouteEvent.user_id == user_id,
            RouteEvent.route_id == route_id,
            RouteEvent.event_type == event_type,
            RouteEvent.created_at >= cutoff,
        )
        if poi_id is not None:
            stmt = stmt.where(RouteEvent.poi_id == poi_id)

        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing is not None:
            logger.info(
                "FeedbackService: duplicate event suppressed (route=%s, type=%s)",
                route_id, event_type,
            )
            return existing, False

        event = RouteEvent(
            user_id=user_id,
            route_id=route_id,
            event_type=event_type,
            poi_id=poi_id,
            metadata_=metadata,
        )
        self.db.add(event)
        await self.db.flush()
        await self.db.refresh(event)

        logger.info(
            "FeedbackService: event recorded (route=%s, type=%s, user=%s)",
            route_id, event_type, user_id,
        )
        return event, True

    async def get_route_history(
        self, user_id: int, limit: int = 20
    ) -> list[dict]:
        """Get route event summary for a user.

        Returns list of dicts with route_id, event_types, first/last event time.
        """
        stmt = (
            select(
                RouteEvent.route_id,
                func.array_agg(RouteEvent.event_type).label("event_types"),
                func.min(RouteEvent.created_at).label("first_event_at"),
                func.max(RouteEvent.created_at).label("last_event_at"),
            )
            .where(RouteEvent.user_id == user_id)
            .group_by(RouteEvent.route_id)
            .order_by(func.max(RouteEvent.created_at).desc())
            .limit(limit)
        )

        result = await self.db.execute(stmt)
        rows = result.all()

        return [
            {
                "route_id": row.route_id,
                "event_types": list(set(row.event_types)),
                "first_event_at": row.first_event_at.isoformat() if row.first_event_at else None,
                "last_event_at": row.last_event_at.isoformat() if row.last_event_at else None,
            }
            for row in rows
        ]

    async def get_completion_rate(
        self, user_id: int, route_id: str, total_pois: int
    ) -> float:
        """Calculate route completion rate (arrived POIs / total POIs)."""
        if total_pois <= 0:
            return 0.0

        stmt = (
            select(func.count())
            .select_from(RouteEvent)
            .where(
                RouteEvent.user_id == user_id,
                RouteEvent.route_id == route_id,
                RouteEvent.event_type == "poi_arrive",
            )
        )
        result = await self.db.execute(stmt)
        arrived_count = result.scalar() or 0

        return min(1.0, arrived_count / total_pois)
