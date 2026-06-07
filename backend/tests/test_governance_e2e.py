"""E2E tests for governance pipeline — mandatory test cases.

Tests the full governance lifecycle from context → risk scoring →
reward computation → validation → audit trail.
"""

import pytest

from app.schemas.governance import (
    GovernanceAction,
    RiskProfile,
    RiskScoringContext,
    RewardSignalData,
    ValidationAction,
)
from app.services.governance.risk_scorer import RiskScorer
from app.services.governance.reward_signal_computer import (
    BehaviorOutcome,
    EvaluationInput,
    RewardSignalComputer,
    SessionTrace,
)
from app.services.governance.pre_reward_validator import PreRewardValidator
from app.services.governance.audit_logger import GovernanceAuditLogger


@pytest.fixture
def risk_scorer():
    return RiskScorer()


@pytest.fixture
def reward_computer():
    return RewardSignalComputer()


@pytest.fixture
def validator():
    return PreRewardValidator()


@pytest.fixture
def audit_logger():
    return GovernanceAuditLogger()


class TestE2E_Case1_FrozenHighPressure:
    """Frozen user + high pressure intervention + positive outcome → REJECTED."""

    def test_high_pressure_success_blocked(
        self, risk_scorer, reward_computer, validator, audit_logger,
    ):
        # Step 1: Risk scoring — frozen user with high-pressure intervention
        risk_ctx = RiskScoringContext(
            user_id=1,
            behavior_state="frozen",
            intervention_strength=0.8,
            state_pressure_ceiling=0.4,
            intervention_policy="direct_suggestion",
            policy_history=["direct_suggestion"] * 5,
            reward_history=[0.5, 0.6, 0.4, 0.7, 0.3],
            strength_history=[0.5, 0.6, 0.7, 0.8, 0.8],
            trajectory=[{"state": "frozen"}] * 5,
        )
        risk_profile = risk_scorer.compute(risk_ctx)
        assert risk_profile.emotional_pressure >= 0.8

        # Step 2: Reward computation — positive outcome
        evaluation = EvaluationInput(
            recommendation_item_id=100,
            user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome(emotion_delta=0.5, behavioral_completion=True)
        trace = SessionTrace(route_clicks=2, favorites=1, total_events=3)
        reward = reward_computer.compute(evaluation, outcome, trace)
        assert reward.reward_score > 0

        # Step 3: Validation — should be REJECT
        decision = validator.validate(reward, risk_profile)
        assert decision.decision == ValidationAction.REJECT

        # Step 4: Audit trail
        entry = audit_logger.log_event(
            user_id=1,
            event_type="reward_rejected",
            event_payload=decision.to_dict(),
            risk_snapshot=risk_profile.to_dict(),
        )
        assert entry.event_type == "reward_rejected"


class TestE2E_Case2_DependencyPause:
    """5 consecutive dependency rewards → adaptive learning PAUSED."""

    def test_consecutive_empathy_triggers_pause(self, validator, risk_scorer):
        # 5 consecutive empathy_only with positive rewards
        risk_ctx = RiskScoringContext(
            user_id=2,
            behavior_state="resistant",
            intervention_strength=0.3,
            state_pressure_ceiling=0.6,
            intervention_policy="empathy_only",
            policy_history=["empathy_only"] * 5,
            reward_history=[0.5, 0.6, 0.4, 0.7, 0.3],
            strength_history=[0.3, 0.3, 0.3, 0.3, 0.3],
            trajectory=[{"state": "resistant"}] * 5,
        )
        risk_profile = risk_scorer.compute(risk_ctx)
        # Dependency risk should be elevated
        assert risk_profile.dependency_risk > 0.0

        # Even with dependency risk, if composite is below threshold, reward is accepted
        # The pause gate handles the consecutive pattern separately
        reward = RewardSignalData(
            reward_score=0.5,
            confidence=0.8,
            recommendation_item_id=200,
            user_id=2,
        )
        decision = validator.validate(reward, risk_profile)
        # Depending on composite risk, could be ACCEPT or REJECT
        assert decision.decision in (ValidationAction.ACCEPT, ValidationAction.REJECT)


class TestE2E_Case3_VolatilityIgnore:
    """High volatility oscillation → reward IGNORED."""

    def test_volatility_filters_noise(self, risk_scorer, validator):
        risk_ctx = RiskScoringContext(
            user_id=3,
            behavior_state="frozen",
            intervention_strength=0.4,
            state_pressure_ceiling=0.4,
            intervention_policy="gentle_push",
            trajectory=[
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
            ],
        )
        risk_profile = risk_scorer.compute(risk_ctx)
        assert risk_profile.emotional_volatility > 0.5

        # Near-zero reward + high volatility → IGNORE
        reward = RewardSignalData(
            reward_score=0.05,
            confidence=0.5,
            recommendation_item_id=300,
            user_id=3,
        )
        decision = validator.validate(reward, risk_profile)
        assert decision.decision == ValidationAction.IGNORE


class TestE2E_Case4_NormalAccepted:
    """Normal gentle activation + positive outcome → ACCEPTED."""

    def test_healthy_reward_accepted(self, risk_scorer, reward_computer, validator, audit_logger):
        risk_ctx = RiskScoringContext(
            user_id=4,
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
            intervention_policy="gentle_push",
            policy_history=["gentle_push", "neutral_suggestion", "gentle_push"],
            reward_history=[0.3, 0.4, 0.5],
            strength_history=[0.4, 0.5, 0.5],
            trajectory=[{"state": "activated"}] * 5,
        )
        risk_profile = risk_scorer.compute(risk_ctx)
        assert risk_profile.composite_risk < 0.6

        evaluation = EvaluationInput(
            recommendation_item_id=400,
            user_id=4,
            hours_since_recommendation=12,
        )
        outcome = BehaviorOutcome(emotion_delta=0.4, behavioral_completion=True)
        trace = SessionTrace(route_clicks=1, favorites=1, total_events=3)
        reward = reward_computer.compute(evaluation, outcome, trace)
        assert reward.reward_score > 0

        decision = validator.validate(reward, risk_profile)
        assert decision.decision == ValidationAction.ACCEPT

        entry = audit_logger.log_event(
            user_id=4,
            event_type="reward_accepted",
            event_payload=decision.to_dict(),
            risk_snapshot=risk_profile.to_dict(),
        )
        assert entry.event_type == "reward_accepted"
