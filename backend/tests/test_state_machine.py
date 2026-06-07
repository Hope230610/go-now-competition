"""Tests for BehavioralRuntimeState — state machine transitions and damping.

Tests all transition paths, damping activation, 15-minute interval enforcement,
and governance override bypass.
"""

import pytest
from datetime import datetime, timedelta, timezone

from app.services.orchestration.state_machine import (
    BehavioralState,
    RuntimeStateMachine,
    TransitionTrigger,
    DAMPING_THRESHOLD,
    DAMPING_FACTOR,
    MIN_TRANSITION_INTERVAL,
)


def _make_machine(state: BehavioralState = BehavioralState.EXPLORATION) -> RuntimeStateMachine:
    return RuntimeStateMachine(user_id=1, current_state=state)


class TestTransitionPaths:
    def test_exploration_to_repetition_risk(self):
        m = _make_machine(BehavioralState.EXPLORATION)
        record = m.attempt_transition(TransitionTrigger.REPETITION_DETECTED)
        assert record is not None
        assert record.new_state == BehavioralState.REPETITION_RISK

    def test_exploration_to_overload(self):
        m = _make_machine(BehavioralState.EXPLORATION)
        record = m.attempt_transition(TransitionTrigger.FATIGUE_RISING)
        assert record is not None
        assert record.new_state == BehavioralState.OVERLOAD

    def test_exploration_to_emotional_drift(self):
        m = _make_machine(BehavioralState.EXPLORATION)
        record = m.attempt_transition(TransitionTrigger.EMOTION_STAGNANT)
        assert record is not None
        assert record.new_state == BehavioralState.EMOTIONAL_DRIFT

    def test_recovery_to_hesitation(self):
        m = _make_machine(BehavioralState.RECOVERY)
        record = m.attempt_transition(TransitionTrigger.VELOCITY_STALLS)
        assert record is not None
        assert record.new_state == BehavioralState.HESITATION

    def test_recovery_relapse_stays_in_recovery(self):
        m = _make_machine(BehavioralState.RECOVERY)
        record = m.attempt_transition(TransitionTrigger.RELAPSE_DETECTED)
        assert record is not None
        assert record.new_state == BehavioralState.RECOVERY

    def test_recovery_improved_to_exploration(self):
        m = _make_machine(BehavioralState.RECOVERY)
        record = m.attempt_transition(TransitionTrigger.EMOTION_IMPROVED)
        assert record is not None
        assert record.new_state == BehavioralState.EXPLORATION

    def test_hesitation_to_exploration(self):
        m = _make_machine(BehavioralState.HESITATION)
        record = m.attempt_transition(TransitionTrigger.INTERVENTION_EFFECTIVE)
        assert record is not None
        assert record.new_state == BehavioralState.EXPLORATION

    def test_hesitation_to_frozen(self):
        m = _make_machine(BehavioralState.HESITATION)
        record = m.attempt_transition(TransitionTrigger.NO_INTERVENTION_RESPONSE)
        assert record is not None
        assert record.new_state == BehavioralState.FROZEN

    def test_overload_to_recovery(self):
        m = _make_machine(BehavioralState.OVERLOAD)
        record = m.attempt_transition(TransitionTrigger.GOVERNANCE_OVERRIDE)
        assert record is not None
        assert record.new_state == BehavioralState.RECOVERY

    def test_repetition_risk_to_exploration(self):
        m = _make_machine(BehavioralState.REPETITION_RISK)
        record = m.attempt_transition(TransitionTrigger.NOVELTY_INTERVENTION)
        assert record is not None
        assert record.new_state == BehavioralState.EXPLORATION

    def test_emotional_drift_to_exploration(self):
        m = _make_machine(BehavioralState.EMOTIONAL_DRIFT)
        record = m.attempt_transition(TransitionTrigger.REALITY_CORRECTION)
        assert record is not None
        assert record.new_state == BehavioralState.EXPLORATION

    def test_frozen_to_exploration(self):
        m = _make_machine(BehavioralState.FROZEN)
        record = m.attempt_transition(TransitionTrigger.INTERVENTION_EFFECTIVE)
        assert record is not None
        assert record.new_state == BehavioralState.EXPLORATION

    def test_frozen_to_hesitation(self):
        m = _make_machine(BehavioralState.FROZEN)
        record = m.attempt_transition(TransitionTrigger.SESSION_START)
        assert record is not None
        assert record.new_state == BehavioralState.HESITATION

    def test_invalid_transition_returns_none(self):
        m = _make_machine(BehavioralState.EXPLORATION)
        record = m.attempt_transition(TransitionTrigger.GOVERNANCE_OVERRIDE)
        assert record is None


class TestDamping:
    def test_no_damping_below_threshold(self):
        m = _make_machine()
        for _ in range(DAMPING_THRESHOLD - 1):
            m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, governance_override=True)
            m.current_state = BehavioralState.EXPLORATION
        assert m.get_damping_factor() == 1.0

    def test_damping_activates_at_threshold(self):
        m = _make_machine()
        for _ in range(DAMPING_THRESHOLD):
            m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, governance_override=True)
            m.current_state = BehavioralState.EXPLORATION
        assert m.get_damping_factor() == DAMPING_FACTOR


class TestIntervalEnforcement:
    def test_transition_within_interval_is_blocked(self):
        m = _make_machine()
        m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, governance_override=True)
        m.current_state = BehavioralState.EXPLORATION
        record = m.attempt_transition(TransitionTrigger.FATIGUE_RISING)
        assert record is None

    def test_governance_override_bypasses_interval(self):
        m = _make_machine()
        m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, governance_override=True)
        m.current_state = BehavioralState.EXPLORATION
        record = m.attempt_transition(
            TransitionTrigger.FATIGUE_RISING,
            governance_override=True,
        )
        assert record is not None


class TestAuditTrail:
    def test_transition_recorded(self):
        m = _make_machine()
        m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, trace_id="test-trace")
        assert len(m.transitions) == 1
        assert m.transitions[0].previous_state == BehavioralState.EXPLORATION
        assert m.transitions[0].new_state == BehavioralState.REPETITION_RISK
        assert m.transitions[0].trace_id == "test-trace"

    def test_previous_state_tracked(self):
        m = _make_machine()
        m.attempt_transition(TransitionTrigger.REPETITION_DETECTED, governance_override=True)
        assert m.previous_state == BehavioralState.EXPLORATION
        assert m.current_state == BehavioralState.REPETITION_RISK
