"""Circulation stage: observability.

Emits structlog entries, recomputes health score, checks for behavioral
loops and learning instability. Includes action-phase metrics (MBAL).
Failure: log error, no-op.

Governance: observability entries must pseudonymize user_id.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.services.orchestration.circulation_job import CirculationJob

logger = structlog.get_logger(__name__)

# MBAL: Action lifecycle event types for metrics
_ACTION_EVENT_TYPES = frozenset({
    "navigation_opened", "departure_started", "arrival_confirmed",
    "action_abandoned", "return_after_action", "delayed_reflection",
})


async def observability_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Emit observability data for this circulation run."""
    state_transition = context.get("state_transition")
    gov = context.get("governance_validation", {})
    gov_reward = context.get("governance_reward", {})
    degraded = context.get("degraded_stages", set())

    anon_user = f"anon_{job.user_id % 10000:04d}"

    log_entry = {
        "event": "behavioral_circulation",
        "trace_id": f"{anon_user}:{job.session_id or 'none'}:{int(job.created_at.timestamp())}",
        "user_pseudonym": anon_user,
        "stages_completed": context.get("stages_completed", []),
        "stages_degraded": list(degraded),
        "state_transition": state_transition,
        "damping_active": context.get("damping_active", False),
        "governance_blocks": gov.get("blocked_signals", []),
        "governance_reward_rejections": gov_reward.get("rejections", []),
        "governance_reward_paused": gov_reward.get("pauses", []),
        "health_score": context.get("health_score", None),
    }

    # MBAL: Action-phase metrics
    action_metrics = _compute_action_metrics(context)
    if action_metrics:
        log_entry["action_metrics"] = action_metrics

    logger.info(**log_entry)

    health_score = _compute_health_score(context)
    context["health_score"] = health_score
    return {
        "log_emitted": True,
        "health_score": health_score,
        "action_metrics": action_metrics,
    }


def _compute_action_metrics(context: dict[str, Any]) -> dict | None:
    """Compute action-phase metrics from intake events."""
    events = context.get("intake_events", [])
    action_events = [
        e for e in events
        if _get_event_type(e) in _ACTION_EVENT_TYPES
    ]

    if not action_events:
        return None

    event_counts = {}
    for e in action_events:
        et = _get_event_type(e)
        event_counts[et] = event_counts.get(et, 0) + 1

    # Action completion indicators
    has_navigation = "navigation_opened" in event_counts
    has_departure = "departure_started" in event_counts
    has_arrival = "arrival_confirmed" in event_counts or "delayed_reflection" in event_counts
    has_abandonment = "action_abandoned" in event_counts

    return {
        "total_action_events": len(action_events),
        "event_type_counts": event_counts,
        "has_navigation": has_navigation,
        "has_departure": has_departure,
        "has_arrival": has_arrival,
        "has_abandonment": has_abandonment,
        "action_completion_detected": has_arrival,
    }


def _compute_health_score(context: dict[str, Any]) -> float:
    """Compute a simple health score from circulation state."""
    score = 1.0

    degraded = context.get("degraded_stages", set())
    score -= len(degraded) * 0.1

    gov = context.get("governance_validation", {})
    if gov.get("blocked_signals"):
        score -= 0.2

    gov_reward = context.get("governance_reward", {})
    if gov_reward.get("rejections"):
        score -= 0.15
    if gov_reward.get("pauses"):
        score -= 0.25

    reality = context.get("reality_alignment", {})
    if reality.get("loop_detected"):
        score -= 0.3

    return round(max(0.0, min(1.0, score)), 2)


def _get_event_type(e: Any) -> str | None:
    """Get event_type from either dict or object."""
    if isinstance(e, dict):
        return e.get("event_type")
    return getattr(e, "event_type", None)
