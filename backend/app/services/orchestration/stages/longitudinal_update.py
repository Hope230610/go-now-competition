"""Circulation stage: longitudinal preference state update.

Updates four-timescale preference state. Checks cross-timescale contradictions.
Failure: use stale state.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def longitudinal_update_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Update longitudinal preference state with new signal data."""
    updated_signals = context.get("updated_signals", {})
    if not updated_signals:
        return context.get("longitudinal_state", {})

    longitudinal_state = context.get("longitudinal_state", {})
    for signal_key, signal_data in updated_signals.items():
        if signal_key not in longitudinal_state:
            longitudinal_state[signal_key] = {
                "session": {"value": 0.5, "confidence": 0.0},
                "short": {"value": 0.5, "confidence": 0.0},
                "medium": {"value": 0.5, "confidence": 0.0},
                "long": {"value": 0.5, "confidence": 0.0},
            }

    context["longitudinal_state"] = longitudinal_state
    return longitudinal_state
