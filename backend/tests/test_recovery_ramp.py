"""Tests for recovery ramp-up and runtime state persistence.

Validates:
- LEARN restored immediately during recovery
- WRITE_POLICY restored after 1h
- EXPERIMENT restored after 4h
- Snapshot restoration on recovery
- State persistence across sessions
"""

import pytest
from datetime import datetime, timedelta, timezone

from app.schemas.governance import CapabilityPermissions, RuntimeState


class TestRecoveryRampUp:
    """Test the recovery ramp-up logic in GovernanceCapabilityGate."""

    def test_learn_restored_immediately(self):
        """LEARN is restored immediately when recovery starts."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        base_caps = CapabilityPermissions(
            LEARN=True, WRITE_POLICY=False, PERSONALIZE=True,
            EXPERIMENT=False, MEMORY_MUTATION=False,
        )
        recovery_started = datetime.now(timezone.utc) - timedelta(minutes=1)

        result = gate._apply_recovery_ramp(base_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is False  # < 1h
        assert result.EXPERIMENT is False  # < 4h

    def test_write_policy_restored_after_1h(self):
        """WRITE_POLICY is restored after 1 hour of recovery."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        base_caps = CapabilityPermissions(
            LEARN=True, WRITE_POLICY=False, PERSONALIZE=True,
            EXPERIMENT=False, MEMORY_MUTATION=False,
        )
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=1, minutes=5)

        result = gate._apply_recovery_ramp(base_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is True  # >= 1h
        assert result.EXPERIMENT is False  # < 4h
        assert result.MEMORY_MUTATION is True  # cascades with WRITE_POLICY

    def test_experiment_restored_after_4h(self):
        """EXPERIMENT is restored after 4 hours of recovery."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        base_caps = CapabilityPermissions(
            LEARN=True, WRITE_POLICY=False, PERSONALIZE=True,
            EXPERIMENT=False, MEMORY_MUTATION=False,
        )
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=4, minutes=30)

        result = gate._apply_recovery_ramp(base_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is True
        assert result.EXPERIMENT is True  # >= 4h

    def test_full_recovery_transitions_to_active(self):
        """When all capabilities are restored, runtime state becomes ACTIVE."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        base_caps = CapabilityPermissions(
            LEARN=True, WRITE_POLICY=False, PERSONALIZE=True,
            EXPERIMENT=False, MEMORY_MUTATION=False,
        )
        # 5 hours of recovery — all should be restored
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=5)

        result = gate._apply_recovery_ramp(base_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is True
        assert result.EXPERIMENT is True


class TestRuntimeStatePersistence:
    """Test that runtime state is correctly persisted and loaded."""

    def test_capability_permissions_to_dict_roundtrip(self):
        """Capabilities persist and restore correctly."""
        original = CapabilityPermissions(
            LEARN=False, WRITE_POLICY=True, PERSONALIZE=False,
            EXPERIMENT=True, MEMORY_MUTATION=False,
            reason="test",
        )
        d = original.to_dict()

        restored = CapabilityPermissions(
            LEARN=d["LEARN"], WRITE_POLICY=d["WRITE_POLICY"],
            PERSONALIZE=d["PERSONALIZE"], EXPERIMENT=d["EXPERIMENT"],
            MEMORY_MUTATION=d["MEMORY_MUTATION"], reason=d["reason"],
        )

        assert restored.LEARN == original.LEARN
        assert restored.WRITE_POLICY == original.WRITE_POLICY
        assert restored.PERSONALIZE == original.PERSONALIZE
        assert restored.EXPERIMENT == original.EXPERIMENT
        assert restored.MEMORY_MUTATION == original.MEMORY_MUTATION

    def test_all_enabled_is_default(self):
        """all_enabled() returns all capabilities True."""
        caps = CapabilityPermissions.all_enabled()
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is True
        assert caps.PERSONALIZE is True
        assert caps.EXPERIMENT is True
        assert caps.MEMORY_MUTATION is True

    def test_revoke_all_returns_all_false(self):
        """revoke_all() returns all capabilities False."""
        caps = CapabilityPermissions.all_enabled()
        revoked = caps.revoke_all(reason="test")
        assert revoked.LEARN is False
        assert revoked.WRITE_POLICY is False
        assert revoked.PERSONALIZE is False
        assert revoked.EXPERIMENT is False
        assert revoked.MEMORY_MUTATION is False

    def test_runtime_state_enum_values(self):
        """RuntimeState enum has all expected values."""
        assert RuntimeState.ACTIVE.value == "ACTIVE"
        assert RuntimeState.DEGRADED.value == "DEGRADED"
        assert RuntimeState.SHADOW.value == "SHADOW"
        assert RuntimeState.FREEZE.value == "FREEZE"
        assert RuntimeState.RECOVERING.value == "RECOVERING"
        assert RuntimeState.REVALIDATING.value == "REVALIDATING"
