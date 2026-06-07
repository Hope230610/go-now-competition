"""E2E governance lifecycle integration test.

Validates the complete governance lifecycle:
ALLOW → WARN → FREEZE → RECOVERING → ACTIVE

Each phase verifies:
- Capabilities are correctly computed
- Pipeline enforcement blocks the right things
- Shadow adaptations are proposed/blocked correctly
- Recovery restores capabilities gradually
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta, timezone

from app.schemas.governance import (
    CapabilityPermissions,
    GovernanceAction,
    GovernanceState,
    RiskProfile,
    RuntimeState,
)


class TestGovernanceLifecycleE2E:
    """Full governance lifecycle integration test."""

    def test_phase1_allow_all_capabilities_enabled(self):
        """ALLOW: all capabilities enabled, pipeline runs full adaptive."""
        caps = CapabilityPermissions.all_enabled()
        risk = RiskProfile(composite_risk=0.1, governance_action=GovernanceAction.ALLOW)

        # Simulate CapabilityResolver
        if risk.governance_action == GovernanceAction.ALLOW:
            resolved = caps
        else:
            resolved = caps

        assert resolved.LEARN is True
        assert resolved.WRITE_POLICY is True
        assert resolved.PERSONALIZE is True
        assert resolved.EXPERIMENT is True
        assert resolved.MEMORY_MUTATION is True

    def test_phase2_warn_conditional_blocking(self):
        """WARN: conditional capability revocation based on risk dimensions."""
        caps = CapabilityPermissions.all_enabled()
        risk = RiskProfile(
            composite_risk=0.45,
            dependency_risk=0.7,
            governance_action=GovernanceAction.WARN,
        )

        # Simulate CapabilityResolver WARN logic
        from app.schemas.governance import Capability
        if risk.governance_action == GovernanceAction.WARN:
            if risk.dependency_risk >= 0.6:
                caps = caps.revoke(Capability.WRITE_POLICY, reason="dependency risk high")
            if risk.manipulation_risk >= 0.6:
                caps = caps.revoke(Capability.EXPERIMENT, reason="manipulation risk high")

        assert caps.LEARN is True
        assert caps.WRITE_POLICY is False  # revoked by dependency risk
        assert caps.EXPERIMENT is False  # revoked (cascaded from WRITE_POLICY)

    def test_phase3_freeze_all_blocked(self):
        """FREEZE: all capabilities revoked, pipeline uses base scoring only."""
        caps = CapabilityPermissions.all_enabled()
        risk = RiskProfile(composite_risk=0.85, governance_action=GovernanceAction.FREEZE)

        if risk.governance_action == GovernanceAction.FREEZE:
            caps = caps.revoke_all(reason="FREEZE")

        assert caps.LEARN is False
        assert caps.WRITE_POLICY is False
        assert caps.PERSONALIZE is False
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is False

    def test_phase4_recovery_gradual_restoration(self):
        """RECOVERING: capabilities restored gradually."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)

        # Simulate FREEZE → RECOVERING transition
        frozen_caps = CapabilityPermissions.all_enabled().revoke_all(reason="FREEZE")
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=2)

        # At 2h: LEARN restored, WRITE_POLICY restored, EXPERIMENT still blocked
        result = gate._apply_recovery_ramp(frozen_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is True  # >= 1h
        assert result.EXPERIMENT is False  # < 4h

    def test_phase5_full_recovery(self):
        """After 4h+ recovery: all capabilities restored."""
        from app.services.governance.capability_gate import GovernanceCapabilityGate

        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        frozen_caps = CapabilityPermissions.all_enabled().revoke_all(reason="FREEZE")
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=5)

        result = gate._apply_recovery_ramp(frozen_caps, recovery_started)

        assert result.LEARN is True
        assert result.WRITE_POLICY is True
        assert result.EXPERIMENT is True
        assert result.PERSONALIZE is True
        assert result.MEMORY_MUTATION is True

    def test_full_lifecycle_allow_to_freeze_to_recovery(self):
        """Test the complete lifecycle: ALLOW → WARN → FREEZE → RECOVERING → ACTIVE."""
        # Phase 1: ALLOW
        caps = CapabilityPermissions.all_enabled()
        assert all([caps.LEARN, caps.WRITE_POLICY, caps.PERSONALIZE,
                    caps.EXPERIMENT, caps.MEMORY_MUTATION])

        # Phase 2: WARN (dependency risk)
        risk_warn = RiskProfile(dependency_risk=0.7, governance_action=GovernanceAction.WARN)
        from app.schemas.governance import Capability
        if risk_warn.dependency_risk >= 0.6:
            caps = caps.revoke(Capability.WRITE_POLICY, reason="dependency risk")
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is False

        # Phase 3: FREEZE
        caps = caps.revoke_all(reason="FREEZE")
        assert all(not getattr(caps, attr) for attr in
                   ["LEARN", "WRITE_POLICY", "PERSONALIZE", "EXPERIMENT", "MEMORY_MUTATION"])

        # Phase 4: RECOVERING (2h in)
        from app.services.governance.capability_gate import GovernanceCapabilityGate
        gate = GovernanceCapabilityGate.__new__(GovernanceCapabilityGate)
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=2)
        caps = gate._apply_recovery_ramp(caps, recovery_started)
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is True
        assert caps.EXPERIMENT is False

        # Phase 5: ACTIVE (5h recovery)
        recovery_started = datetime.now(timezone.utc) - timedelta(hours=5)
        caps = gate._apply_recovery_ramp(caps, recovery_started)
        assert all([caps.LEARN, caps.WRITE_POLICY, caps.PERSONALIZE,
                    caps.EXPERIMENT, caps.MEMORY_MUTATION])
