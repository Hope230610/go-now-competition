"""Circulation stage: temporal profile update.

Updates temporal behavior profiles. Failure: use stale profile.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def temporal_update_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Update temporal behavioral profile."""
    current_profile = context.get("temporal_profile", {})
    session_timestamps = context.get("session_timestamps", [])

    if not session_timestamps:
        return current_profile

    from app.services.temporal_intelligence.time_of_day_learner import learn_time_of_day
    from app.services.temporal_intelligence.day_of_week_learner import learn_day_of_week

    current_hour = context.get("current_hour", 12)
    current_dow = context.get("current_day_of_week", 0)

    updated = dict(current_profile)
    if session_timestamps:
        updated["time_of_day_matrix"] = learn_time_of_day(session_timestamps)
        updated["day_of_week_matrix"] = learn_day_of_week(session_timestamps)

    context["updated_temporal_profile"] = updated
    return updated
