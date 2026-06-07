"""Tests for RecoveryGoal domain — enum, mapping, affinity."""

import pytest

from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    get_goal_description,
    get_goal_label,
    get_goal_scene_affinity,
    resolve_goal_from_emotion,
    resolve_goal_from_need,
)


class TestRecoveryGoalEnum:
    def test_enum_has_five_values(self):
        assert len(RecoveryGoal) == 5

    def test_enum_string_values(self):
        assert RecoveryGoal.RESTORE_ENERGY.value == "restore_energy"
        assert RecoveryGoal.REDUCE_STIMULATION.value == "reduce_stimulation"
        assert RecoveryGoal.LIGHT_SOCIAL.value == "light_social"
        assert RecoveryGoal.RELEASE_PRESSURE.value == "release_pressure"
        assert RecoveryGoal.SEEK_NOVELTY.value == "seek_novelty"


class TestGoalLabels:
    def test_all_goals_have_labels(self):
        for goal in RecoveryGoal:
            label = get_goal_label(goal)
            assert label, f"Missing label for {goal}"
            assert len(label) >= 2

    def test_specific_labels(self):
        assert get_goal_label(RecoveryGoal.RESTORE_ENERGY) == "恢复能量"
        assert get_goal_label(RecoveryGoal.REDUCE_STIMULATION) == "降低刺激"
        assert get_goal_label(RecoveryGoal.LIGHT_SOCIAL) == "轻度社交"
        assert get_goal_label(RecoveryGoal.RELEASE_PRESSURE) == "释放压力"
        assert get_goal_label(RecoveryGoal.SEEK_NOVELTY) == "寻找新鲜"

    def test_all_goals_have_descriptions(self):
        for goal in RecoveryGoal:
            desc = get_goal_description(goal)
            assert desc, f"Missing description for {goal}"


class TestEmotionGoalMapping:
    def test_fatigue_maps_to_restore_energy(self):
        assert resolve_goal_from_emotion("fatigue") == RecoveryGoal.RESTORE_ENERGY

    def test_tired_maps_to_restore_energy(self):
        assert resolve_goal_from_emotion("tired") == RecoveryGoal.RESTORE_ENERGY

    def test_anxiety_maps_to_reduce_stimulation(self):
        assert resolve_goal_from_emotion("anxiety") == RecoveryGoal.REDUCE_STIMULATION

    def test_boredom_maps_to_seek_novelty(self):
        assert resolve_goal_from_emotion("boredom") == RecoveryGoal.SEEK_NOVELTY

    def test_stress_maps_to_release_pressure(self):
        assert resolve_goal_from_emotion("stress") == RecoveryGoal.RELEASE_PRESSURE

    def test_loneliness_maps_to_light_social(self):
        assert resolve_goal_from_emotion("loneliness") == RecoveryGoal.LIGHT_SOCIAL

    def test_sadness_maps_to_restore_energy(self):
        assert resolve_goal_from_emotion("sadness") == RecoveryGoal.RESTORE_ENERGY

    def test_unknown_emotion_fallback(self):
        assert resolve_goal_from_emotion("unknown_emotion") == RecoveryGoal.RESTORE_ENERGY

    def test_case_insensitive(self):
        assert resolve_goal_from_emotion("Fatigue") == RecoveryGoal.RESTORE_ENERGY
        assert resolve_goal_from_emotion("ANXIETY") == RecoveryGoal.REDUCE_STIMULATION

    def test_whitespace_handling(self):
        assert resolve_goal_from_emotion("  stress  ") == RecoveryGoal.RELEASE_PRESSURE


class TestNeedGoalResolution:
    def test_recover_maps_to_restore_energy(self):
        assert resolve_goal_from_need("recover") == RecoveryGoal.RESTORE_ENERGY

    def test_release_maps_to_release_pressure(self):
        assert resolve_goal_from_need("release") == RecoveryGoal.RELEASE_PRESSURE

    def test_stimulate_maps_to_seek_novelty(self):
        assert resolve_goal_from_need("stimulate") == RecoveryGoal.SEEK_NOVELTY

    def test_connect_maps_to_light_social(self):
        assert resolve_goal_from_need("connect") == RecoveryGoal.LIGHT_SOCIAL

    def test_calm_maps_to_reduce_stimulation(self):
        assert resolve_goal_from_need("calm") == RecoveryGoal.REDUCE_STIMULATION

    def test_unknown_need_fallback(self):
        assert resolve_goal_from_need("unknown") == RecoveryGoal.RESTORE_ENERGY


class TestGoalSceneAffinity:
    def test_restore_energy_prefers_quiet_scenes(self):
        assert get_goal_scene_affinity(RecoveryGoal.RESTORE_ENERGY, "quiet_cafe") >= 0.8
        assert get_goal_scene_affinity(RecoveryGoal.RESTORE_ENERGY, "spa") >= 0.8

    def test_seek_novelty_prefers_exploration_scenes(self):
        assert get_goal_scene_affinity(RecoveryGoal.SEEK_NOVELTY, "art_space") >= 0.8
        assert get_goal_scene_affinity(RecoveryGoal.SEEK_NOVELTY, "market") >= 0.8

    def test_reduce_stimulation_penalizes_busy_scenes(self):
        assert get_goal_scene_affinity(RecoveryGoal.REDUCE_STIMULATION, "market") <= 0.2
        assert get_goal_scene_affinity(RecoveryGoal.REDUCE_STIMULATION, "open_square") <= 0.3

    def test_unknown_scene_default(self):
        assert get_goal_scene_affinity(RecoveryGoal.RESTORE_ENERGY, "unknown_scene") == 0.3

    def test_all_goals_cover_all_core_scenes(self):
        core_scenes = [
            "quiet_cafe", "park_bench", "bookstore", "river_walk",
            "viewpoint", "art_space", "indie_shop", "market",
            "nature_trail", "spa", "community_space", "open_square",
        ]
        for goal in RecoveryGoal:
            for scene in core_scenes:
                score = get_goal_scene_affinity(goal, scene)
                assert 0.0 <= score <= 1.0, f"Invalid affinity for {goal}×{scene}: {score}"
