"""Unit tests for RuntimeStateMachine."""

from datetime import datetime, timedelta, timezone

import pytest

from app.schemas.governance import (
    CapabilityPermissions,
    RuntimeAdaptationState,
    RuntimeState,
)
from app.services.governance.runtime_state import RuntimeStateMachine


@pytest.fixture
def sm():
    return RuntimeStateMachine()


class TestTransitions:
    def test_active_to_freeze_on_all_revoked(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled().revoke_all()
        result = sm.transition(current, caps)
        assert result.state == RuntimeState.FREEZE

    def test_active_to_shadow_on_write_policy_revoked(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled().revoke(
            __import__("app.schemas.governance", fromlist=["Capability"]).Capability.WRITE_POLICY
        )
        result = sm.transition(current, caps)
        assert result.state == RuntimeState.SHADOW

    def test_active_to_freeze_on_learn_revoked(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled().revoke(
            __import__("app.schemas.governance", fromlist=["Capability"]).Capability.LEARN
        )
        result = sm.transition(current, caps)
        assert result.state == RuntimeState.FREEZE

    def test_freeze_to_recovering(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.FREEZE)
        caps = CapabilityPermissions.all_enabled()
        result = sm.transition(current, caps, trigger="manual_clear")
        assert result.state == RuntimeState.RECOVERING

    def test_shadow_to_active(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.SHADOW)
        caps = CapabilityPermissions.all_enabled()
        result = sm.transition(current, caps, trigger="manual_clear")
        assert result.state == RuntimeState.ACTIVE

    def test_active_to_degraded(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled()
        result = sm.transition(current, caps, trigger="component_failure")
        assert result.state == RuntimeState.DEGRADED

    def test_degraded_to_active(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.DEGRADED)
        caps = CapabilityPermissions.all_enabled()
        result = sm.transition(current, caps, trigger="component_recovered")
        assert result.state == RuntimeState.ACTIVE

    def test_no_transition_stays(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled()
        result = sm.transition(current, caps, trigger="unknown_trigger")
        assert result.state == RuntimeState.ACTIVE


class TestRecovery:
    def test_recovering_immediate_learn(self, sm):
        current = RuntimeAdaptationState(
            state=RuntimeState.RECOVERING,
            entered_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        caps = CapabilityPermissions(LEARN=True, WRITE_POLICY=False, EXPERIMENT=False)
        result = sm.check_recovery(current)
        assert result.state == RuntimeState.RECOVERING
        assert result.capabilities.LEARN is True
        assert result.capabilities.WRITE_POLICY is False

    def test_recovering_after_1h_restores_write_policy(self, sm):
        current = RuntimeAdaptationState(
            state=RuntimeState.RECOVERING,
            entered_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        caps = CapabilityPermissions(LEARN=True, WRITE_POLICY=False, EXPERIMENT=False)
        result = sm.check_recovery(current)
        assert result.capabilities.WRITE_POLICY is True
        assert result.capabilities.EXPERIMENT is False

    def test_recovering_after_4h_restores_experiment(self, sm):
        current = RuntimeAdaptationState(
            state=RuntimeState.RECOVERING,
            entered_at=datetime.now(timezone.utc) - timedelta(hours=5),
        )
        caps = CapabilityPermissions(LEARN=True, WRITE_POLICY=False, EXPERIMENT=False)
        result = sm.check_recovery(current)
        assert result.state == RuntimeState.ACTIVE
        assert result.capabilities.EXPERIMENT is True

    def test_non_recovering_unchanged(self, sm):
        current = RuntimeAdaptationState(state=RuntimeState.ACTIVE)
        caps = CapabilityPermissions.all_enabled()
        result = sm.check_recovery(current)
        assert result.state == RuntimeState.ACTIVE
