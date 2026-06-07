"""BehavioralRuntimeState — typed state machine for behavioral circulation.

Defines discrete runtime states and deterministic transitions.
Enforces:
- 15-minute minimum interval between transitions (governance overrides excepted)
- 24h transition counter with damping activation at 3+
- Audit-logged transitions with trace_id

Governance: state transitions are audit-logged for governance review.
Discrete states enable explainable runtime behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum

import structlog

logger = structlog.get_logger(__name__)


class BehavioralState(StrEnum):
    """Discrete behavioral runtime states."""

    EXPLORATION = "exploration"
    RECOVERY = "recovery"
    HESITATION = "hesitation"
    OVERLOAD = "overload"
    REPETITION_RISK = "repetition_risk"
    EMOTIONAL_DRIFT = "emotional_drift"
    FROZEN = "frozen"
    VALIDATION_NEEDED = "validation_needed"
    INTERVENTION_COOLDOWN = "intervention_cooldown"


class TransitionTrigger(StrEnum):
    """Events that trigger state transitions."""

    REPETITION_DETECTED = "repetition_detected"
    FATIGUE_RISING = "fatigue_rising"
    EMOTION_STAGNANT = "emotion_stagnant"
    VELOCITY_STALLS = "velocity_stalls"
    RELAPSE_DETECTED = "relapse_detected"
    INTERVENTION_EFFECTIVE = "intervention_effective"
    NO_INTERVENTION_RESPONSE = "no_intervention_response"
    GOVERNANCE_OVERRIDE = "governance_override"
    NOVELTY_INTERVENTION = "novelty_intervention"
    REALITY_CORRECTION = "reality_correction"
    GOVERNANCE_PASS = "governance_pass"
    SESSION_START = "session_start"
    EMOTION_IMPROVED = "emotion_improved"
    ACTIVATION_SUCCESS = "activation_success"


# (current_state, trigger) → next_state
# Only defined transitions are valid; undefined combinations are no-ops
TRANSITION_TABLE: dict[tuple[BehavioralState, TransitionTrigger], BehavioralState] = {
    # From exploration
    (BehavioralState.EXPLORATION, TransitionTrigger.REPETITION_DETECTED): BehavioralState.REPETITION_RISK,
    (BehavioralState.EXPLORATION, TransitionTrigger.FATIGUE_RISING): BehavioralState.OVERLOAD,
    (BehavioralState.EXPLORATION, TransitionTrigger.EMOTION_STAGNANT): BehavioralState.EMOTIONAL_DRIFT,

    # From recovery
    (BehavioralState.RECOVERY, TransitionTrigger.VELOCITY_STALLS): BehavioralState.HESITATION,
    (BehavioralState.RECOVERY, TransitionTrigger.RELAPSE_DETECTED): BehavioralState.RECOVERY,
    (BehavioralState.RECOVERY, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.EXPLORATION,

    # From hesitation
    (BehavioralState.HESITATION, TransitionTrigger.INTERVENTION_EFFECTIVE): BehavioralState.EXPLORATION,
    (BehavioralState.HESITATION, TransitionTrigger.NO_INTERVENTION_RESPONSE): BehavioralState.FROZEN,
    (BehavioralState.HESITATION, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.RECOVERY,

    # From overload
    (BehavioralState.OVERLOAD, TransitionTrigger.GOVERNANCE_OVERRIDE): BehavioralState.RECOVERY,
    (BehavioralState.OVERLOAD, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.EXPLORATION,

    # From repetition_risk
    (BehavioralState.REPETITION_RISK, TransitionTrigger.NOVELTY_INTERVENTION): BehavioralState.EXPLORATION,
    (BehavioralState.REPETITION_RISK, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.EXPLORATION,

    # From emotional_drift
    (BehavioralState.EMOTIONAL_DRIFT, TransitionTrigger.REALITY_CORRECTION): BehavioralState.EXPLORATION,
    (BehavioralState.EMOTIONAL_DRIFT, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.EXPLORATION,

    # From frozen
    (BehavioralState.FROZEN, TransitionTrigger.INTERVENTION_EFFECTIVE): BehavioralState.EXPLORATION,
    (BehavioralState.FROZEN, TransitionTrigger.SESSION_START): BehavioralState.HESITATION,

    # From validation_needed — always resolves to previous state (handled by governance_pass)
    (BehavioralState.VALIDATION_NEEDED, TransitionTrigger.GOVERNANCE_PASS): BehavioralState.EXPLORATION,

    # From intervention_cooldown
    (BehavioralState.INTERVENTION_COOLDOWN, TransitionTrigger.SESSION_START): BehavioralState.EXPLORATION,
    (BehavioralState.INTERVENTION_COOLDOWN, TransitionTrigger.EMOTION_IMPROVED): BehavioralState.EXPLORATION,

    # Activation success from any non-exploration state
    (BehavioralState.RECOVERY, TransitionTrigger.ACTIVATION_SUCCESS): BehavioralState.EXPLORATION,
    (BehavioralState.HESITATION, TransitionTrigger.ACTIVATION_SUCCESS): BehavioralState.EXPLORATION,
    (BehavioralState.OVERLOAD, TransitionTrigger.ACTIVATION_SUCCESS): BehavioralState.EXPLORATION,
}

MIN_TRANSITION_INTERVAL = timedelta(minutes=15)
DAMPING_THRESHOLD = 3  # transitions in 24h
DAMPING_FACTOR = 0.5
TRANSITION_WINDOW = timedelta(hours=24)


@dataclass
class TransitionRecord:
    """A single state transition record for audit trail."""

    previous_state: BehavioralState
    new_state: BehavioralState
    trigger: TransitionTrigger
    timestamp: datetime
    damping_factor: float
    trace_id: str = ""
    governance_override: bool = False


@dataclass
class RuntimeStateMachine:
    """Per-user behavioral runtime state machine.

    Tracks current state, transition history, and damping state.
    All transitions are deterministic and audit-logged.
    """

    user_id: int
    current_state: BehavioralState = BehavioralState.EXPLORATION
    entered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    transition_count_24h: int = 0
    last_transition_at: datetime | None = None
    damping_active: bool = False
    transitions: list[TransitionRecord] = field(default_factory=list)
    previous_state: BehavioralState | None = None

    def attempt_transition(
        self,
        trigger: TransitionTrigger,
        trace_id: str = "",
        governance_override: bool = False,
    ) -> TransitionRecord | None:
        """Attempt a state transition.

        Returns the TransitionRecord if transition occurred, None if blocked
        by timing constraints or no matching transition defined.
        """
        key = (self.current_state, trigger)
        target = TRANSITION_TABLE.get(key)

        if target is None:
            logger.debug(
                "state_machine.no_transition",
                user_id=self.user_id,
                current=self.current_state.value,
                trigger=trigger.value,
            )
            return None

        now = datetime.now(timezone.utc)

        # Enforce minimum interval (governance overrides bypass this)
        if not governance_override and self.last_transition_at is not None:
            elapsed = now - self.last_transition_at
            if elapsed < MIN_TRANSITION_INTERVAL:
                logger.debug(
                    "state_machine.interval_blocked",
                    user_id=self.user_id,
                    elapsed_s=elapsed.total_seconds(),
                    required_s=MIN_TRANSITION_INTERVAL.total_seconds(),
                )
                return None

        # Update 24h transition count
        self._refresh_transition_count(now)

        # Self-transition (recovery → recovery on relapse) — just reset timer
        if target == self.current_state and trigger == TransitionTrigger.RELAPSE_DETECTED:
            record = TransitionRecord(
                previous_state=self.current_state,
                new_state=self.current_state,
                trigger=trigger,
                timestamp=now,
                damping_factor=self._current_damping_factor(),
                trace_id=trace_id,
                governance_override=governance_override,
            )
            self.last_transition_at = now
            self.entered_at = now
            self.transitions.append(record)
            return record

        damping = self._current_damping_factor()

        record = TransitionRecord(
            previous_state=self.current_state,
            new_state=target,
            trigger=trigger,
            timestamp=now,
            damping_factor=damping,
            trace_id=trace_id,
            governance_override=governance_override,
        )

        self.previous_state = self.current_state
        self.current_state = target
        self.entered_at = now
        self.last_transition_at = now
        self.transition_count_24h += 1
        self.damping_active = self.transition_count_24h >= DAMPING_THRESHOLD
        self.transitions.append(record)

        logger.info(
            "state_machine.transition",
            user_id=self.user_id,
            from_state=record.previous_state.value,
            to_state=record.new_state.value,
            trigger=trigger.value,
            damping=damping,
            governance_override=governance_override,
            trace_id=trace_id[:8] if trace_id else "",
        )

        return record

    def get_damping_factor(self) -> float:
        """Current damping multiplier for update bounding."""
        return self._current_damping_factor()

    def _current_damping_factor(self) -> float:
        if self.transition_count_24h >= DAMPING_THRESHOLD:
            return DAMPING_FACTOR
        return 1.0

    def _refresh_transition_count(self, now: datetime) -> None:
        """Reset transition count if the 24h window has passed."""
        if self.last_transition_at is None:
            self.transition_count_24h = 0
            self.damping_active = False
            return

        if now - self.last_transition_at > TRANSITION_WINDOW:
            self.transition_count_24h = 0
            self.damping_active = False

    @property
    def state_duration(self) -> timedelta:
        return datetime.now(timezone.utc) - self.entered_at
