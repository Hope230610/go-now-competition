"""RemediationDirective — maps degradation signals to corrective actions.

Governance: all directives must be within permitted intervention scope.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RemediationAction(StrEnum):
    """Corrective actions triggered by observatory degradation detection."""

    INCREASE_NOVELTY_BOOST = "increase_novelty_boost"
    REDUCE_INTERVENTION_FREQUENCY = "reduce_intervention_frequency"
    FORCE_RECOVERY_STATE = "force_recovery_state"
    EXPAND_EXPLORATION = "expand_exploration"
    ACTIVATE_COOLDOWN = "activate_cooldown"
    DECAY_STALE_SIGNALS = "decay_stale_signals"


@dataclass
class RemediationDirective:
    """A corrective action dispatched by the observatory."""

    action: RemediationAction
    reason: str
    severity: str  # "warning" | "critical"
    signal_key: str | None = None
    parameters: dict | None = None


def resolve_directives(
    health_signals: dict,
) -> list[RemediationDirective]:
    """Map degradation health signals to remediation directives.

    Args:
        health_signals: dict with degradation signal flags

    Returns:
        List of RemediationDirectives to apply
    """
    directives = []

    if health_signals.get("recommendation_loop"):
        severity = health_signals["recommendation_loop"].get("severity", "warning")
        directives.append(RemediationDirective(
            action=RemediationAction.INCREASE_NOVELTY_BOOST,
            reason="recommendation_loop_detected",
            severity=severity,
        ))

    if health_signals.get("fatigue_cascade"):
        severity = health_signals["fatigue_cascade"].get("severity", "warning")
        directives.append(RemediationDirective(
            action=RemediationAction.REDUCE_INTERVENTION_FREQUENCY,
            reason="fatigue_cascade_detected",
            severity=severity,
        ))

    if health_signals.get("emotional_recurrence"):
        directives.append(RemediationDirective(
            action=RemediationAction.FORCE_RECOVERY_STATE,
            reason="emotional_recurrence_detected",
            severity="warning",
        ))

    if health_signals.get("motivation_decay"):
        directives.append(RemediationDirective(
            action=RemediationAction.EXPAND_EXPLORATION,
            reason="motivation_decay_detected",
            severity="warning",
        ))

    critical_signals = [
        k for k, v in health_signals.items()
        if isinstance(v, dict) and v.get("severity") == "critical"
    ]
    if critical_signals:
        directives.append(RemediationDirective(
            action=RemediationAction.ACTIVATE_COOLDOWN,
            reason=f"critical_degradation: {','.join(critical_signals)}",
            severity="critical",
        ))

    return directives
