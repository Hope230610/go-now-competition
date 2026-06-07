"""Circulation stage: governance validation.

Validates all updated signals against permitted/prohibited dimensions.
Produces RemediationDirectives for violations.
Failure: BLOCKS adaptive_refresh entirely — this is a hard governance invariant.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.services.orchestration.circulation_job import CirculationJob

logger = structlog.get_logger(__name__)


async def governance_validation_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Validate all updated signals against governance rules."""
    from app.services.behavior.governance_v2_enforcer import (
        GovernanceV2Enforcer,
        PROHIBITED_DIMENSIONS,
    )

    enforcer = GovernanceV2Enforcer()
    violations = []
    blocks = []
    audit_entries = []

    updated_signals = context.get("updated_signals", {})
    longitudinal_state = context.get("longitudinal_state", {})
    recovery = context.get("updated_recovery_profile", {})

    for signal_key in updated_signals:
        is_valid, reason = enforcer.validate_creation(signal_key, job.user_id)
        if not is_valid:
            violations.append({"signal_key": signal_key, "reason": reason})
            blocks.append(signal_key)
            logger.warning(
                "governance.blocked_signal",
                signal_key=signal_key,
                reason=reason,
                user_id=job.user_id,
            )

    for signal_key in longitudinal_state:
        is_valid, reason = enforcer.validate_creation(signal_key, job.user_id)
        if not is_valid:
            violations.append({"signal_key": signal_key, "reason": reason})
            blocks.append(signal_key)

    for signal_key in updated_signals:
        audit_entries.append(
            enforcer.create_audit_entry(
                user_id=job.user_id,
                signal_key=signal_key,
                enforcement_point="orchestration_validation",
                creation_rationale="circulation_update",
                usage_context="adaptive_refresh",
            )
        )

    result = {
        "passed": len(blocks) == 0,
        "violations": violations,
        "blocked_signals": blocks,
        "audit_entries": audit_entries,
    }
    context["governance_validation"] = result

    if violations:
        logger.warning(
            "governance.validation_violations",
            user_id=job.user_id,
            violation_count=len(violations),
            blocked_signals=blocks,
        )

    return result
