"""Circulation stage: behavioral interpretation of behavior events.

Wraps BehavioralInterpretation layer. Deterministic, auditable.
Failure: mark degraded, continue with no interpretation.
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def interpretation_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Interpret behavior events into higher-level signals."""
    from app.services.behavioral_interpretation.interpreter import interpret_events

    events = context.get("intake_events", [])
    if not events:
        return None

    interpretations = interpret_events(events)
    context["interpretations"] = interpretations
    return interpretations
