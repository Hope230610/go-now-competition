"""RuntimeStateMachine — formalizes runtime adaptation state transitions.

Pure computation module. No DB access. Stateless.

Defines transitions between ACTIVE, DEGRADED, SHADOW, FREEZE,
RECOVERING, REVALIDATING based on capability changes.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog

from app.schemas.governance import (
    Capability,
    CapabilityPermissions,
    RuntimeAdaptationState,
    RuntimeState,
)

logger = structlog.get_logger(__name__)

# Recovery timing constants
RECOVERY_LEARN_DELAY_HOURS: float = 0.0    # Immediate
RECOVERY_WRITE_POLICY_DELAY_HOURS: float = 1.0
RECOVERY_EXPERIMENT_DELAY_HOURS: float = 4.0

# Transition rules: (current_state, trigger) → next_state
_TRANSITIONS: dict[tuple[RuntimeState, str], RuntimeState] = {
    # Capability-based transitions
    (RuntimeState.ACTIVE, "all_revoked"): RuntimeState.FREEZE,
    (RuntimeState.ACTIVE, "write_policy_revoked"): RuntimeState.SHADOW,
    (RuntimeState.ACTIVE, "learn_revoked"): RuntimeState.FREEZE,
    (RuntimeState.ACTIVE, "partial_revocation"): RuntimeState.SHADOW,
    # Component failure
    (RuntimeState.ACTIVE, "component_failure"): RuntimeState.DEGRADED,
    (RuntimeState.SHADOW, "component_failure"): RuntimeState.DEGRADED,
    # Recovery
    (RuntimeState.FREEZE, "manual_clear"): RuntimeState.RECOVERING,
    (RuntimeState.SHADOW, "manual_clear"): RuntimeState.ACTIVE,
    (RuntimeState.RECOVERING, "ramp_complete"): RuntimeState.ACTIVE,
    (RuntimeState.DEGRADED, "component_recovered"): RuntimeState.ACTIVE,
    # Revalidation
    (RuntimeState.RECOVERING, "risk_reassessment"): RuntimeState.REVALIDATING,
    (RuntimeState.REVALIDATING, "assessment_complete"): RuntimeState.ACTIVE,
}


class RuntimeStateMachine:
    """Manages runtime adaptation state transitions.

    Stateless. Pure computation.
    """

    def transition(
        self,
        current: RuntimeAdaptationState,
        capabilities: CapabilityPermissions,
        trigger: str = "",
    ) -> RuntimeAdaptationState:
        """Compute next state based on current state and capabilities.

        Args:
            current: Current runtime adaptation state.
            capabilities: New capability permissions.
            trigger: Optional explicit trigger override.

        Returns:
            New RuntimeAdaptationState.
        """
        # Determine trigger from capabilities if not provided
        if not trigger:
            trigger = self._infer_trigger(current.state, capabilities)

        # Look up transition
        next_state = _TRANSITIONS.get((current.state, trigger))

        if next_state is None:
            # No defined transition — stay in current state
            logger.debug(
                "runtime_state_no_transition",
                current=current.state.value,
                trigger=trigger,
            )
            return RuntimeAdaptationState(
                state=current.state,
                capabilities=capabilities,
                entered_at=current.entered_at,
                reason=current.reason,
                recovery_path=current.recovery_path,
            )

        # Compute recovery path for RECOVERING state
        recovery_path = None
        if next_state == RuntimeState.RECOVERING:
            recovery_path = self._compute_recovery_path(capabilities)

        logger.info(
            "runtime_state_transition",
            from_state=current.state.value,
            to_state=next_state.value,
            trigger=trigger,
        )

        return RuntimeAdaptationState(
            state=next_state,
            capabilities=capabilities,
            entered_at=datetime.now(timezone.utc),
            reason=trigger,
            recovery_path=recovery_path,
        )

    def check_recovery(
        self,
        state: RuntimeAdaptationState,
    ) -> RuntimeAdaptationState:
        """Check if RECOVERING state should advance based on timing.

        Called periodically to check if capability restoration
        milestones have been reached.
        """
        if state.state != RuntimeState.RECOVERING:
            return state

        now = datetime.now(timezone.utc)
        elapsed = now - state.entered_at

        # Progressive capability restoration
        caps = CapabilityPermissions(
            LEARN=True,  # Restored immediately
            WRITE_POLICY=elapsed >= timedelta(hours=RECOVERY_WRITE_POLICY_DELAY_HOURS),
            PERSONALIZE=True,
            EXPERIMENT=elapsed >= timedelta(hours=RECOVERY_EXPERIMENT_DELAY_HOURS),
            MEMORY_MUTATION=True,
        )

        # Check if fully recovered
        if caps.WRITE_POLICY and caps.EXPERIMENT:
            logger.info("runtime_recovery_complete", elapsed_hours=elapsed.total_seconds() / 3600)
            return RuntimeAdaptationState(
                state=RuntimeState.ACTIVE,
                capabilities=caps,
                entered_at=now,
                reason="recovery_ramp_complete",
            )

        return RuntimeAdaptationState(
            state=RuntimeState.RECOVERING,
            capabilities=caps,
            entered_at=state.entered_at,
            reason=state.reason,
            recovery_path=self._compute_recovery_path(caps),
        )

    def _infer_trigger(
        self,
        current: RuntimeState,
        capabilities: CapabilityPermissions,
    ) -> str:
        """Infer trigger from capability state."""
        all_revoked = not any([
            capabilities.LEARN, capabilities.WRITE_POLICY,
            capabilities.PERSONALIZE, capabilities.EXPERIMENT,
            capabilities.MEMORY_MUTATION,
        ])
        if all_revoked:
            return "all_revoked"

        if not capabilities.LEARN:
            return "learn_revoked"

        if not capabilities.WRITE_POLICY:
            return "write_policy_revoked"

        # Partial revocation
        if not capabilities.EXPERIMENT or not capabilities.MEMORY_MUTATION:
            return "partial_revocation"

        return "capabilities_ok"

    def _compute_recovery_path(
        self,
        current_caps: CapabilityPermissions,
    ) -> str:
        """Compute human-readable recovery path."""
        missing = []
        if not current_caps.WRITE_POLICY:
            missing.append(f"WRITE_POLICY in {RECOVERY_WRITE_POLICY_DELAY_HOURS}h")
        if not current_caps.EXPERIMENT:
            missing.append(f"EXPERIMENT in {RECOVERY_EXPERIMENT_DELAY_HOURS}h")
        if not current_caps.LEARN:
            missing.append("LEARN requires manual clear")
        return f"Recovery: {', '.join(missing)}" if missing else "Fully recovered"
