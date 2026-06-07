"""Tests for recovery narratives and scoring upgrades."""

import pytest

from app.services.route_planner.recovery_goal import RecoveryGoal
from app.services.route_planner.recovery_narratives import (
    get_route_intro,
    get_step_description,
)
from app.services.route_planner.route_scorer import (
    RECOVERY_FIRST_WEIGHTS,
    ScoringWeights,
)


class TestRecoveryNarratives:
    def test_restore_energy_rest_step(self):
        desc = get_step_description(RecoveryGoal.RESTORE_ENERGY, "rest")
        assert "安静" in desc or "慢" in desc
        assert len(desc) > 5

    def test_reduce_stimulation_soothe_step(self):
        desc = get_step_description(RecoveryGoal.REDUCE_STIMULATION, "soothe")
        assert "远离" in desc or "平静" in desc

    def test_seek_novelty_explore_step(self):
        desc = get_step_description(RecoveryGoal.SEEK_NOVELTY, "explore")
        assert "发现" in desc or "新鲜" in desc

    def test_release_pressure_release_step(self):
        desc = get_step_description(RecoveryGoal.RELEASE_PRESSURE, "release")
        assert "释放" in desc

    def test_light_social_interact_step(self):
        desc = get_step_description(RecoveryGoal.LIGHT_SOCIAL, "interact")
        assert "连接" in desc or "社交" in desc or "互动" in desc

    def test_unknown_stop_type_uses_goal_fallback(self):
        desc = get_step_description(RecoveryGoal.RESTORE_ENERGY, "unknown_stop")
        assert desc  # should get goal fallback, not empty

    def test_all_goals_have_route_intro(self):
        for goal in RecoveryGoal:
            intro = get_route_intro(goal)
            assert intro, f"Missing route intro for {goal}"
            assert "恢复" in intro or "安静" in intro or "温暖" in intro or "释放" in intro or "探索" in intro


class TestRecoveryFirstWeights:
    def test_recovery_first_weights_sum_to_one(self):
        w = RECOVERY_FIRST_WEIGHTS
        total = (
            w.emotion_fit + w.distance_cost + w.time_cost +
            w.crowd_risk + w.preference_match + w.novelty +
            w.recovery_value
        )
        assert abs(total - 1.0) < 0.001

    def test_recovery_value_dominates(self):
        w = RECOVERY_FIRST_WEIGHTS
        assert w.recovery_value == 0.30
        assert w.recovery_value > w.emotion_fit
        assert w.recovery_value > w.distance_cost

    def test_legacy_weights_unchanged(self):
        w = ScoringWeights()
        assert w.recovery_value == 0.10
        assert w.emotion_fit == 0.25
