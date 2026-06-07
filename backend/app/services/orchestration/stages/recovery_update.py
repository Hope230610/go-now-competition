"""Circulation stage: recovery cycle profile update.

Recomputes RecoveryCycleProfile from session pair data.
Failure: use stale profile.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def recovery_update_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Update recovery cycle profile from session data."""
    session_data = context.get("session_pair_data", [])
    current_profile = context.get("recovery_profile", {})

    if not session_data:
        return current_profile

    from app.services.recovery_cycle.recovery_profile_manager import RecoveryProfileManager

    manager = RecoveryProfileManager()
    updated = manager.compute_updated_profile(
        sessions=session_data,
        current_velocity=current_profile.get("recovery_velocity", 0.0),
        current_relapse_interval=current_profile.get("relapse_interval", 0.0),
        current_resilience=current_profile.get("resilience_score", 0.0),
    )
    context["updated_recovery_profile"] = updated
    return updated
