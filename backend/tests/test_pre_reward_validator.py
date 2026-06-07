"""Unit tests for PreRewardValidator — decision gate."""

import pytest

from app.schemas.governance import (
    GovernanceAction,
    RiskProfile,
    RewardSignalData,
    ValidationAction,
)
from app.services.governance.pre_reward_validator import PreRewardValidator


@pytest.fixture
def validator():
    return PreRewardValidator()


def _make_risk(composite=0.2, action=GovernanceAction.ALLOW, manipulation=0.1, pressure=0.1):
    return RiskProfile(
        composite_risk=composite,
        governance_action=action,
        manipulation_risk=manipulation,
        emotional_pressure=pressure,
    )


def _make_reward(score=0.5, confidence=0.8):
    return RewardSignalData(
        reward_score=score,
        confidence=confidence,
        recommendation_item_id=1,
        user_id=1,
    )


class TestAccept:
    def test_low_risk_positive_reward(self, validator):
        decision = validator.validate(_make_reward(0.5, 0.8), _make_risk(0.2, GovernanceAction.ALLOW))
        assert decision.decision == ValidationAction.ACCEPT

    def test_warn_state_low_risk_dimensions(self, validator):
        decision = validator.validate(_make_reward(0.5, 0.8), _make_risk(0.4, GovernanceAction.WARN))
        assert decision.decision == ValidationAction.ACCEPT


class TestReject:
    def test_reject_action(self, validator):
        decision = validator.validate(_make_reward(0.5, 0.8), _make_risk(0.7, GovernanceAction.REJECT))
        assert decision.decision == ValidationAction.REJECT

    def test_warn_with_high_manipulation_positive_reward(self, validator):
        risk = _make_risk(0.45, GovernanceAction.WARN, manipulation=0.7)
        decision = validator.validate(_make_reward(0.6, 0.8), risk)
        assert decision.decision == ValidationAction.REJECT

    def test_warn_with_high_pressure_positive_reward(self, validator):
        risk = _make_risk(0.45, GovernanceAction.WARN, pressure=0.8)
        decision = validator.validate(_make_reward(0.6, 0.8), risk)
        assert decision.decision == ValidationAction.REJECT


class TestIgnore:
    def test_low_confidence(self, validator):
        decision = validator.validate(_make_reward(0.5, 0.15), _make_risk(0.2, GovernanceAction.ALLOW))
        assert decision.decision == ValidationAction.IGNORE

    def test_near_zero_reward(self, validator):
        decision = validator.validate(_make_reward(0.05, 0.8), _make_risk(0.2, GovernanceAction.ALLOW))
        assert decision.decision == ValidationAction.IGNORE


class TestFreeze:
    def test_high_composite_risk(self, validator):
        decision = validator.validate(_make_reward(0.5, 0.8), _make_risk(0.85, GovernanceAction.FREEZE))
        assert decision.decision == ValidationAction.FREEZE


class TestIdempotency:
    def test_same_inputs_same_output(self, validator):
        risk = _make_risk(0.4, GovernanceAction.WARN, manipulation=0.7)
        reward = _make_reward(0.6, 0.8)
        d1 = validator.validate(reward, risk)
        d2 = validator.validate(reward, risk)
        assert d1.decision == d2.decision
        assert d1.reasoning == d2.reasoning
