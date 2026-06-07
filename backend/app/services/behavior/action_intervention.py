"""Action intervention timing rules for MBAL.

Defines when and how the AI should intervene during action execution.
All interventions respect the existing governance pressure ceiling system.

Silence conditions:
- During first 5 minutes after navigation opens
- If user has already confirmed arrival
- If user explicitly dismissed a previous same-type intervention
- If behavioral state is frozen or overload
- If action session is older than 24 hours
"""

from __future__ import annotations

import enum
from datetime import datetime, timedelta, timezone

import structlog

logger = structlog.get_logger(__name__)


class ActionInterventionType(str, enum.Enum):
    DEPARTURE_HESITATION = "departure_hesitation"
    ABANDONMENT_RECOVERY = "abandonment_recovery"
    ARRIVAL_REFLECTION = "arrival_reflection"
    NEXT_DAY_CONTINUATION = "next_day_continuation"


# Timing rules: (trigger_hours_after_event, pressure_level)
_INTERVENTION_TIMING: dict[ActionInterventionType, dict] = {
    ActionInterventionType.DEPARTURE_HESITATION: {
        "hours_after": 10 / 60,  # 10 minutes
        "pressure_level": "low",
        "copy_tone": "gentle, no urgency",
    },
    ActionInterventionType.ABANDONMENT_RECOVERY: {
        "hours_after": 2.0,
        "pressure_level": "very_low",
        "copy_tone": "non-guilt-inducing, no obligation",
    },
    ActionInterventionType.ARRIVAL_REFLECTION: {
        "hours_after": 0.5,  # 30 minutes
        "pressure_level": "low",
        "copy_tone": "warm, curious, no obligation",
    },
    ActionInterventionType.NEXT_DAY_CONTINUATION: {
        "hours_after": 24.0,
        "pressure_level": "very_low",
        "copy_tone": "soft contextual reference",
    },
}

# Cooldown between action interventions (minutes)
_ACTION_INTERVENTION_COOLDOWN_MINUTES = 30

# Action session max age for interventions (hours)
_ACTION_SESSION_MAX_AGE_HOURS = 24


def evaluate_action_intervention(
    *,
    action_state: str,
    navigation_opened_at: datetime | None,
    departure_confirmed_at: datetime | None,
    arrival_confirmed_at: datetime | None,
    abandoned_at: datetime | None,
    current_time: datetime | None = None,
    behavior_state: str | None = None,
    last_action_intervention_at: datetime | None = None,
    dismissed_interventions: list[str] | None = None,
) -> ActionInterventionType | None:
    """Evaluate whether an action intervention should be triggered.

    Returns the intervention type if one should fire, None if silence.
    """
    now = current_time or datetime.now(timezone.utc)
    dismissed = set(dismissed_interventions or [])

    # Silence: frozen or overload state
    if behavior_state in ("frozen", "overload"):
        logger.debug("action_intervention.silenced", reason="frozen_or_overload")
        return None

    # Silence: action session older than 24h
    if navigation_opened_at and (now - navigation_opened_at) > timedelta(hours=_ACTION_SESSION_MAX_AGE_HOURS):
        logger.debug("action_intervention.silenced", reason="session_stale")
        return None

    # Silence: cooldown not elapsed
    if last_action_intervention_at:
        cooldown_elapsed = (now - last_action_intervention_at) >= timedelta(minutes=_ACTION_INTERVENTION_COOLDOWN_MINUTES)
        if not cooldown_elapsed:
            logger.debug("action_intervention.silenced", reason="cooldown")
            return None

    # Silence: arrival already confirmed
    if arrival_confirmed_at:
        return None

    # Evaluate each intervention type in priority order
    if action_state == "NAVIGATING" and navigation_opened_at:
        elapsed = (now - navigation_opened_at).total_seconds() / 3600
        rule = _INTERVENTION_TIMING[ActionInterventionType.DEPARTURE_HESITATION]

        # Silence: first 5 minutes
        if elapsed < 5 / 60:
            return None

        if elapsed >= rule["hours_after"]:
            if ActionInterventionType.DEPARTURE_HESITATION.value not in dismissed:
                return ActionInterventionType.DEPARTURE_HESITATION

    if action_state == "ABANDONED" and abandoned_at:
        elapsed = (now - abandoned_at).total_seconds() / 3600
        rule = _INTERVENTION_TIMING[ActionInterventionType.ABANDONMENT_RECOVERY]

        if elapsed >= rule["hours_after"]:
            if ActionInterventionType.ABANDONMENT_RECOVERY.value not in dismissed:
                return ActionInterventionType.ABANDONMENT_RECOVERY

    if action_state in ("DEPARTED", "ARRIVED") and (departure_confirmed_at or arrival_confirmed_at):
        reference_time = arrival_confirmed_at or departure_confirmed_at
        elapsed = (now - reference_time).total_seconds() / 3600
        rule = _INTERVENTION_TIMING[ActionInterventionType.ARRIVAL_REFLECTION]

        if elapsed >= rule["hours_after"]:
            if ActionInterventionType.ARRIVAL_REFLECTION.value not in dismissed:
                return ActionInterventionType.ARRIVAL_REFLECTION

    # Next-day continuation: check if it's next morning after an unreflected session
    if action_state in ("ARRIVED", "DEPARTED", "NAVIGATING") and navigation_opened_at:
        hours_since_nav = (now - navigation_opened_at).total_seconds() / 3600
        if hours_since_nav >= 24:
            # Only in morning hours (6am-10am)
            if 6 <= now.hour <= 10:
                if ActionInterventionType.NEXT_DAY_CONTINUATION.value not in dismissed:
                    return ActionInterventionType.NEXT_DAY_CONTINUATION

    return None
