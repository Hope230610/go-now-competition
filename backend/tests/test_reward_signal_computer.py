"""Unit tests for RewardSignalComputer — passive reward computation."""

import pytest

from app.services.governance.reward_signal_computer import (
    BehaviorOutcome,
    EvaluationInput,
    RewardSignalComputer,
    SessionTrace,
)


@pytest.fixture
def computer():
    return RewardSignalComputer()


class TestRewardComponents:
    def test_positive_engagement(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=1,
            user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome(emotion_delta=0.5, behavioral_completion=True)
        trace = SessionTrace(
            route_clicks=2, revisits=1, favorites=1,
            dismissals=0, rapid_closes=0, total_events=4,
        )
        result = computer.compute(evaluation, outcome, trace)
        assert result.reward_score > 0

    def test_negative_engagement(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=2,
            user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome(emotion_delta=-0.3)
        trace = SessionTrace(
            dismissals=3, rapid_closes=2,
            total_events=5,
        )
        result = computer.compute(evaluation, outcome, trace)
        assert result.reward_score < 0

    def test_reward_bounded(self, computer):
        evaluation = EvaluationInput(recommendation_item_id=3, user_id=1)
        outcome = BehaviorOutcome(emotion_delta=1.0)
        trace = SessionTrace(
            route_clicks=10, revisits=10, favorites=10,
            total_events=30,
        )
        result = computer.compute(evaluation, outcome, trace)
        assert -1.0 <= result.reward_score <= 1.0


class TestConfidence:
    def test_high_confidence_quick_followup(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=4, user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome()
        trace = SessionTrace(total_events=5)
        result = computer.compute(evaluation, outcome, trace)
        assert result.confidence == 1.0

    def test_medium_confidence(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=5, user_id=1,
            hours_since_recommendation=36,
        )
        outcome = BehaviorOutcome()
        trace = SessionTrace(total_events=5)
        result = computer.compute(evaluation, outcome, trace)
        assert result.confidence == 0.7

    def test_low_confidence(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=6, user_id=1,
            hours_since_recommendation=100,
        )
        outcome = BehaviorOutcome()
        trace = SessionTrace(total_events=5)
        result = computer.compute(evaluation, outcome, trace)
        assert result.confidence == 0.4

    def test_sparse_data_penalty(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=7, user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome()
        trace = SessionTrace(total_events=1)
        result = computer.compute(evaluation, outcome, trace)
        assert result.confidence == 0.6  # 1.0 * 0.6

    def test_expired_evaluation(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=8, user_id=1,
            hours_since_recommendation=200,
        )
        outcome = BehaviorOutcome()
        trace = SessionTrace(total_events=5)
        result = computer.compute(evaluation, outcome, trace)
        assert result.confidence == 0.0


class TestOutput:
    def test_component_signals_populated(self, computer):
        evaluation = EvaluationInput(
            recommendation_item_id=9, user_id=1,
            hours_since_recommendation=6,
        )
        outcome = BehaviorOutcome(emotion_delta=0.3)
        trace = SessionTrace(route_clicks=1, total_events=2)
        result = computer.compute(evaluation, outcome, trace)
        assert "route_click" in result.component_signals
        assert "emotional_delta" in result.component_signals
        assert "dismiss" in result.component_signals
