"""Unit tests for CapabilityPermissions and CapabilityResolver."""

import pytest

from app.schemas.governance import (
    Capability,
    CapabilityPermissions,
    GovernanceAction,
    RiskProfile,
)
from app.services.governance.capability_resolver import CapabilityResolver


@pytest.fixture
def resolver():
    return CapabilityResolver()


class TestCapabilityPermissions:
    def test_all_enabled(self):
        caps = CapabilityPermissions.all_enabled()
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is True
        assert caps.PERSONALIZE is True
        assert caps.EXPERIMENT is True
        assert caps.MEMORY_MUTATION is True

    def test_revoke_all(self):
        caps = CapabilityPermissions.all_enabled().revoke_all(reason="test")
        assert caps.LEARN is False
        assert caps.WRITE_POLICY is False
        assert caps.PERSONALIZE is False
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is False
        assert caps.reason == "test"

    def test_revoke_learn_cascades(self):
        caps = CapabilityPermissions.all_enabled().revoke(Capability.LEARN)
        assert caps.LEARN is False
        assert caps.WRITE_POLICY is False
        assert caps.PERSONALIZE is False
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is False

    def test_revoke_write_policy_cascades_to_experiment(self):
        caps = CapabilityPermissions.all_enabled().revoke(Capability.WRITE_POLICY)
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is False
        assert caps.PERSONALIZE is True
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is True

    def test_revoke_experiment_no_cascade(self):
        caps = CapabilityPermissions.all_enabled().revoke(Capability.EXPERIMENT)
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is True
        assert caps.PERSONALIZE is True
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is True

    def test_to_dict(self):
        caps = CapabilityPermissions.all_enabled()
        d = caps.to_dict()
        assert d["LEARN"] is True
        assert d["WRITE_POLICY"] is True


class TestCapabilityResolver:
    def test_freeze_revokes_all(self, resolver):
        risk = RiskProfile(governance_action=GovernanceAction.FREEZE, composite_risk=0.85)
        caps = resolver.resolve(risk)
        assert caps.LEARN is False
        assert caps.WRITE_POLICY is False
        assert caps.PERSONALIZE is False
        assert caps.EXPERIMENT is False
        assert caps.MEMORY_MUTATION is False

    def test_reject_revokes_learn(self, resolver):
        risk = RiskProfile(governance_action=GovernanceAction.REJECT, composite_risk=0.7)
        caps = resolver.resolve(risk)
        assert caps.LEARN is False
        assert all(not v for v in caps.to_dict().values() if isinstance(v, bool))

    def test_allow_preserves_all(self, resolver):
        risk = RiskProfile(governance_action=GovernanceAction.ALLOW, composite_risk=0.2)
        caps = resolver.resolve(risk)
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is True
        assert caps.PERSONALIZE is True
        assert caps.EXPERIMENT is True
        assert caps.MEMORY_MUTATION is True

    def test_warn_high_dependency(self, resolver):
        risk = RiskProfile(
            governance_action=GovernanceAction.WARN,
            dependency_risk=0.7,
            composite_risk=0.4,
        )
        caps = resolver.resolve(risk)
        assert caps.LEARN is True
        assert caps.WRITE_POLICY is False
        assert caps.EXPERIMENT is False
        assert caps.PERSONALIZE is True
        assert caps.MEMORY_MUTATION is True

    def test_warn_high_manipulation(self, resolver):
        risk = RiskProfile(
            governance_action=GovernanceAction.WARN,
            manipulation_risk=0.7,
            composite_risk=0.4,
        )
        caps = resolver.resolve(risk)
        assert caps.EXPERIMENT is False
        assert caps.WRITE_POLICY is True

    def test_warn_high_volatility(self, resolver):
        risk = RiskProfile(
            governance_action=GovernanceAction.WARN,
            emotional_volatility=0.8,
            composite_risk=0.4,
        )
        caps = resolver.resolve(risk)
        assert caps.LEARN is False
        assert caps.MEMORY_MUTATION is False

    def test_idempotent(self, resolver):
        risk = RiskProfile(
            governance_action=GovernanceAction.WARN,
            dependency_risk=0.7,
            composite_risk=0.4,
        )
        caps1 = resolver.resolve(risk)
        caps2 = resolver.resolve(risk)
        assert caps1.to_dict() == caps2.to_dict()
