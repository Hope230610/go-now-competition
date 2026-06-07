"""Circulation stage: adaptive refresh.

Recomputes PreferenceProfile, updates BehavioralRuntimeState transitions,
and persists all refreshed state. Requires governance_validation pass.
Failure: use stale state.

Governance: bounded updates enforced — delta limits and damping applied.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.services.orchestration.circulation_job import CirculationJob
from app.services.orchestration.refresh_bounds import BoundedUpdateProcessor

logger = structlog.get_logger(__name__)


async def adaptive_refresh_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Recompute and persist refreshed behavioral state.

    Applies RemediationDirectives from observatory when present.
    All updates are bounded by delta limits and damping.
    """
    gov = context.get("governance_validation", {})
    if not gov.get("passed", False):
        logger.warning(
            "adaptive_refresh.skipped_governance",
            job_id=job.job_id[:8],
            user_id=job.user_id,
        )
        return {"refreshed": False, "reason": "governance_failed"}

    session_count = context.get("session_count", 0)
    damping = context.get("damping_factor", 1.0)

    directives = context.get("remediation_directives", [])
    if directives:
        from app.services.orchestration.remediation import RemediationAction
        for d in directives:
            if hasattr(d, "action") and d.action == RemediationAction.REDUCE_INTERVENTION_FREQUENCY:
                damping = min(damping, 0.5)
            elif hasattr(d, "action") and d.action == RemediationAction.ACTIVATE_COOLDOWN:
                damping = 0.3

    processor = BoundedUpdateProcessor(
        damping_factor=damping,
        session_count=session_count,
    )

    longitudinal_state = context.get("longitudinal_state", {})
    updated_signals = context.get("updated_signals", {})

    applied_updates = []
    for signal_key, signal_data in updated_signals.items():
        current = longitudinal_state.get(signal_key, {})
        current_value = current.get("session", {}).get("value", 0.5)
        proposed_value = signal_data.get("value", current_value)

        bounded = processor.process_signal_update(
            signal_key=signal_key,
            current_value=current_value,
            proposed_value=proposed_value,
            current_confidence=current.get("long", {}).get("confidence", 0.0),
            is_long_term=True,
        )
        applied_updates.append({
            "signal_key": signal_key,
            "raw_value": bounded.raw_value,
            "clamped_value": bounded.clamped_value,
            "delta": bounded.clamped_delta,
            "damping": bounded.damping_applied,
        })

    result = {
        "refreshed": True,
        "updates_applied": len(applied_updates),
        "updates": applied_updates,
    }
    context["adaptive_refresh"] = result
    return result
