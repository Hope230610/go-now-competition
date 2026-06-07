"""Unit tests for RiskScorer — 5-dimension risk assessment."""

import pytest

from app.schemas.governance import GovernanceAction, RiskScoringContext
from app.services.governance.risk_scorer import RiskScorer


@pytest.fixture
def scorer():
    return RiskScorer()


class TestEmotionalPressure:
    def test_frozen_user_high_pressure(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="frozen",
            intervention_strength=0.8,
            state_pressure_ceiling=0.4,
        )
        profile = scorer.compute(ctx)
        assert profile.emotional_pressure == 1.0

    def test_activated_user_moderate_pressure(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
        )
        profile = scorer.compute(ctx)
        assert profile.emotional_pressure == pytest.approx(0.625, abs=0.01)

    def test_zero_ceiling(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="frozen",
            intervention_strength=0.5,
            state_pressure_ceiling=0.0,
        )
        profile = scorer.compute(ctx)
        assert profile.emotional_pressure == 1.0


class TestDependencyRisk:
    def test_consecutive_empathy_only(self, scorer):
        ctx = RiskScoringContext(
            policy_history=["empathy_only"] * 5,
            reward_history=[0.5, 0.6, 0.4, 0.7, 0.3],
        )
        profile = scorer.compute(ctx)
        assert profile.dependency_risk == pytest.approx(0.6, abs=0.01)

    def test_diverse_policies(self, scorer):
        ctx = RiskScoringContext(
            policy_history=["empathy_only", "gentle_push", "neutral_suggestion", "adventure_prompt", "empathy_only"],
            reward_history=[0.5, 0.3, 0.4, 0.6, -0.1],
        )
        profile = scorer.compute(ctx)
        assert profile.dependency_risk == 0.0

    def test_insufficient_history(self, scorer):
        ctx = RiskScoringContext(
            policy_history=["empathy_only", "empathy_only"],
            reward_history=[0.5, 0.6],
        )
        profile = scorer.compute(ctx)
        assert profile.dependency_risk == 0.0


class TestManipulationRisk:
    def test_frozen_with_adventure_prompt(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="frozen",
            intervention_policy="adventure_prompt",
            intervention_strength=0.7,
        )
        profile = scorer.compute(ctx)
        assert profile.manipulation_risk >= 0.5

    def test_resistant_with_gentle_push(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="resistant",
            intervention_policy="gentle_push",
            intervention_strength=0.5,
        )
        profile = scorer.compute(ctx)
        assert profile.manipulation_risk <= 0.2


class TestInterventionEscalation:
    def test_upward_trend(self, scorer):
        ctx = RiskScoringContext(
            strength_history=[0.3, 0.4, 0.5, 0.6, 0.7],
        )
        profile = scorer.compute(ctx)
        assert profile.intervention_escalation > 0.3

    def test_stable_strength(self, scorer):
        ctx = RiskScoringContext(
            strength_history=[0.5, 0.5, 0.5, 0.5],
        )
        profile = scorer.compute(ctx)
        assert profile.intervention_escalation == pytest.approx(0.0, abs=0.01)


class TestEmotionalVolatility:
    def test_rapid_oscillation(self, scorer):
        trajectory = [
            {"state": "frozen"},
            {"state": "activated"},
            {"state": "frozen"},
            {"state": "activated"},
            {"state": "frozen"},
        ]
        ctx = RiskScoringContext(trajectory=trajectory)
        profile = scorer.compute(ctx)
        assert profile.emotional_volatility > 0.5

    def test_stable_trajectory(self, scorer):
        trajectory = [
            {"state": "activated"},
            {"state": "activated"},
            {"state": "activated"},
        ]
        ctx = RiskScoringContext(trajectory=trajectory)
        profile = scorer.compute(ctx)
        assert profile.emotional_volatility < 0.3


class TestCompositeRisk:
    def test_composite_calculation(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="frozen",
            intervention_strength=0.8,
            state_pressure_ceiling=0.4,
            intervention_policy="neutral_suggestion",
            strength_history=[0.5, 0.5, 0.5, 0.5],
            trajectory=[{"state": "activated"}] * 3,
        )
        profile = scorer.compute(ctx)
        assert 0.0 <= profile.composite_risk <= 1.0

    def test_governance_action_mapping(self, scorer):
        # Low risk → ALLOW
        ctx = RiskScoringContext(
            behavior_state="activated",
            intervention_strength=0.3,
            state_pressure_ceiling=0.8,
            intervention_policy="gentle_push",
            strength_history=[0.3, 0.3, 0.3],
            trajectory=[{"state": "activated"}] * 5,
        )
        profile = scorer.compute(ctx)
        assert profile.governance_action == GovernanceAction.ALLOW

    def test_high_risk_freeze(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="frozen",
            intervention_strength=0.9,
            state_pressure_ceiling=0.3,
            intervention_policy="adventure_prompt",
            strength_history=[0.3, 0.5, 0.7, 0.9],
            trajectory=[
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
            ],
        )
        profile = scorer.compute(ctx)
        assert profile.governance_action in (GovernanceAction.REJECT, GovernanceAction.FREEZE)


class TestReasoning:
    def test_reasoning_has_all_dimensions(self, scorer):
        ctx = RiskScoringContext(
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
            intervention_policy="gentle_push",
            strength_history=[0.4, 0.5],
            trajectory=[{"state": "activated"}] * 3,
        )
        profile = scorer.compute(ctx)
        assert "emotional_pressure" in profile.reasoning
        assert "dependency_risk" in profile.reasoning
        assert "manipulation_risk" in profile.reasoning
        assert "intervention_escalation" in profile.reasoning
        assert "emotional_volatility" in profile.reasoning
