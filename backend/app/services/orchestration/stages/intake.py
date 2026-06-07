"""Circulation stage: intake.

Normalizes raw behavior events into the circulation context.
Event is already persisted by BehaviorEventService — this stage
just loads it into the pipeline context.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def intake_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Load behavior events into circulation context."""
    events = context.get("raw_events", [])

    normalized = []
    for event in events:
        if isinstance(event, dict):
            normalized.append({
                "event_id": event.get("event_id"),
                "event_type": event.get("event_type"),
                "place_id": event.get("place_id"),
                "event_data": event.get("event_data", {}),
                "created_at": event.get("created_at"),
            })
        else:
            normalized.append({
                "event_id": getattr(event, "id", None),
                "event_type": getattr(event, "event_type", None),
                "place_id": getattr(event, "place_id", None),
                "event_data": getattr(event, "event_data", None) or {},
                "created_at": getattr(event, "created_at", None),
            })

    context["intake_events"] = normalized
    return normalized
