"""Unit tests for Intervention Dial floor constraint (Action Intent Layer V1)."""

import pytest

from app.schemas.behavior import PolicyDecision
from app.services.behavior.intervention_dial import calibrate


class TestRecommendationFloorConstraint:
    """When recommendation_required=True, recommendations must not disappear."""

    def test_empathy_only_with_floor_gets_info_density_1(self):
        """empathy_only normally produces info_density=0.
        With recommendation_required, it must be >= 1."""
        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        result = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=True,
        )
        assert result.info_density >= 1

    def test_empathy_only_with_floor_removes_skip_steps(self):
        """empathy_only normally skips scenario, expression, place_lookup.
        With recommendation_required, those steps must not be skipped."""
        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        result = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=True,
        )
        assert "scenario" not in result.skip_pipeline_steps
        assert "expression" not in result.skip_pipeline_steps
        assert "place_lookup" not in result.skip_pipeline_steps

    def test_empathy_only_without_floor_is_unchanged(self):
        """Without recommendation_required, empathy_only behavior is preserved."""
        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        result = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=False,
        )
        assert result.info_density == 0
        assert "scenario" in result.skip_pipeline_steps

    def test_gentle_push_with_floor_preserves_policy(self):
        """Floor constraint does not change the policy type."""
        policy = PolicyDecision(policy="gentle_push", strength=0.5)
        result = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=True,
        )
        assert result.policy == "gentle_push"
        assert result.info_density >= 1

    def test_direct_suggestion_with_floor_no_regression(self):
        """direct_suggestion already has info_density >= 1.
        Floor constraint should not break it."""
        policy = PolicyDecision(policy="direct_suggestion", strength=0.8)
        result = calibrate(
            policy=policy,
            behavior_state="activated",
            recommendation_required=True,
        )
        assert result.info_density >= 1
        assert result.policy == "direct_suggestion"

    def test_default_is_no_floor(self):
        """recommendation_required defaults to False."""
        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        result = calibrate(policy=policy, behavior_state="frozen")
        assert result.info_density == 0
