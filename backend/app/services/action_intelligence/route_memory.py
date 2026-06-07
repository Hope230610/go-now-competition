"""RouteMemoryService — derive RouteMemory from route_events aggregation."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import RouteEvent
from app.services.action_intelligence.models import RouteMemory

logger = logging.getLogger(__name__)

# Event type constants
_ROUTE_VIEW = "route_view"
_ROUTE_SELECT = "route_select"
_ROUTE_START = "route_start"
_POI_ARRIVE = "poi_arrive"
_ROUTE_COMPLETE = "route_complete"
_ROUTE_ABORT = "route_abort"


class RouteMemoryService:
    """Derive lifecycle-aware RouteMemory records from route_events."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def materialize(self, user_id: int, route_id: str) -> RouteMemory | None:
        """Aggregate route_events into a RouteMemory.

        Returns None if no events exist for this route.
        """
        stmt = (
            select(RouteEvent)
            .where(
                RouteEvent.user_id == user_id,
                RouteEvent.route_id == route_id,
            )
            .order_by(RouteEvent.created_at.asc())
        )
        result = await self.db.execute(stmt)
        events = list(result.scalars().all())

        if not events:
            return None

        return self._build_memory(user_id, route_id, events)

    async def list_memories(
        self, user_id: int, limit: int = 50
    ) -> list[RouteMemory]:
        """List recent route memories for a user.

        Aggregates events per route_id, returns sorted by generated_at desc.
        """
        # Get distinct route_ids ordered by latest event
        stmt = (
            select(RouteEvent.route_id)
            .where(RouteEvent.user_id == user_id)
            .group_by(RouteEvent.route_id)
            .order_by(RouteEvent.created_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        route_ids = [row[0] for row in result.all()]

        memories: list[RouteMemory] = []
        for rid in route_ids:
            memory = await self.materialize(user_id, rid)
            if memory is not None:
                memories.append(memory)

        return memories

    def _build_memory(
        self, user_id: int, route_id: str, events: list[RouteEvent]
    ) -> RouteMemory:
        """Build a RouteMemory from an ordered list of events."""
        memory = RouteMemory(
            user_id=str(user_id),
            route_id=route_id,
        )

        poi_arrive_count = 0
        total_dwell = 0
        metadata_route_id = None

        for event in events:
            meta = event.metadata_ or {}

            if event.event_type == _ROUTE_VIEW:
                memory.generated_at = event.created_at
                memory.emotion = meta.get("emotion", "")
                memory.goal = meta.get("goal", "")
                memory.scene = meta.get("scene", "")
                memory.route_features = meta.get("route_features", {})
                metadata_route_id = meta.get("route_id")

            elif event.event_type == _ROUTE_SELECT:
                memory.accepted_at = event.created_at

            elif event.event_type == _ROUTE_START:
                memory.started_at = event.created_at

            elif event.event_type == _POI_ARRIVE:
                poi_arrive_count += 1
                dwell = meta.get("dwell_minutes")
                if dwell is not None:
                    total_dwell += dwell

            elif event.event_type == _ROUTE_COMPLETE:
                memory.completed_at = event.created_at
                fs = meta.get("feedback_score")
                if fs is not None:
                    memory.feedback_score = float(fs)

            elif event.event_type == _ROUTE_ABORT:
                memory.abandoned_at = event.created_at

        # Compute derived fields
        if memory.started_at and memory.completed_at:
            delta = memory.completed_at - memory.started_at
            memory.travel_time = int(delta.total_seconds() / 60)

        memory.stay_duration = total_dwell if total_dwell > 0 else None

        # Completion rate from poi_arrive count vs total POIs from features
        route_features = memory.route_features or {}
        total_pois = route_features.get("stop_count", 0)
        if total_pois > 0:
            memory.completion_rate = min(1.0, poi_arrive_count / total_pois)
        elif poi_arrive_count > 0:
            memory.completion_rate = 1.0

        return memory
