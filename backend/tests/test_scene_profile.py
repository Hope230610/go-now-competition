"""Tests for SceneProfile — dataclass, registry, affinity scoring."""

import pytest

from app.services.route_planner.recovery_goal import RecoveryGoal
from app.services.route_planner.scene_profile import (
    DEFAULT_PROFILE,
    SCENE_PROFILES,
    SceneProfile,
    get_scene_profile,
    score_scene_goal_affinity,
)


class TestSceneProfileDataclass:
    def test_five_dimensions(self):
        profile = SceneProfile(
            quiet_score=0.9, recovery_score=0.8,
            social_score=0.2, novelty_score=0.3, energy_score=0.1,
        )
        assert profile.quiet_score == 0.9
        assert profile.recovery_score == 0.8
        assert profile.social_score == 0.2
        assert profile.novelty_score == 0.3
        assert profile.energy_score == 0.1

    def test_frozen(self):
        profile = DEFAULT_PROFILE
        with pytest.raises(AttributeError):
            profile.quiet_score = 0.99  # type: ignore[misc]


class TestSceneProfileRegistry:
    def test_twelve_core_scenes(self):
        assert len(SCENE_PROFILES) == 12

    def test_known_scene_lookup(self):
        profile = get_scene_profile("quiet_cafe")
        assert profile.quiet_score >= 0.8
        assert profile.social_score <= 0.3

    def test_unknown_scene_returns_default(self):
        profile = get_scene_profile("nonexistent_scene")
        assert profile == DEFAULT_PROFILE

    def test_park_bench_quiet(self):
        profile = get_scene_profile("park_bench")
        assert profile.quiet_score >= 0.7
        assert profile.recovery_score >= 0.7
        assert profile.energy_score <= 0.3

    def test_art_space_novelty(self):
        profile = get_scene_profile("art_space")
        assert profile.novelty_score >= 0.8
        assert profile.energy_score >= 0.5

    def test_art_space_seek_novelty_affinity(self):
        profile = get_scene_profile("art_space")
        score = score_scene_goal_affinity(profile, RecoveryGoal.SEEK_NOVELTY)
        assert score >= 0.55  # novelty=0.85×0.35 + energy=0.55×0.25 + social=0.50×0.20 + ...

    def test_market_seek_novelty_affinity(self):
        profile = get_scene_profile("market")
        score = score_scene_goal_affinity(profile, RecoveryGoal.SEEK_NOVELTY)
        assert score >= 0.55

    def test_market_high_social(self):
        profile = get_scene_profile("market")
        assert profile.social_score >= 0.7
        assert profile.novelty_score >= 0.8

    def test_spa_very_quiet(self):
        profile = get_scene_profile("spa")
        assert profile.quiet_score >= 0.9
        assert profile.energy_score <= 0.1


class TestSceneGoalAffinity:
    def test_high_affinity_match(self):
        profile = get_scene_profile("quiet_cafe")
        score = score_scene_goal_affinity(profile, RecoveryGoal.RESTORE_ENERGY)
        assert score >= 0.7

    def test_low_affinity_mismatch(self):
        profile = get_scene_profile("market")
        score = score_scene_goal_affinity(profile, RecoveryGoal.REDUCE_STIMULATION)
        assert score <= 0.3

    def test_novelty_goal_prefers_art_space(self):
        profile = get_scene_profile("art_space")
        score = score_scene_goal_affinity(profile, RecoveryGoal.SEEK_NOVELTY)
        assert score >= 0.55

    def test_social_goal_prefers_community(self):
        profile = get_scene_profile("community_space")
        score = score_scene_goal_affinity(profile, RecoveryGoal.LIGHT_SOCIAL)
        assert score >= 0.5

    def test_release_pressure_prefers_nature(self):
        profile = get_scene_profile("nature_trail")
        score = score_scene_goal_affinity(profile, RecoveryGoal.RELEASE_PRESSURE)
        assert score >= 0.6

    def test_all_profiles_score_within_bounds(self):
        for scene_id, profile in SCENE_PROFILES.items():
            for goal in RecoveryGoal:
                score = score_scene_goal_affinity(profile, goal)
                assert 0.0 <= score <= 1.0, (
                    f"Out of bounds: {scene_id}×{goal.value} = {score}"
                )

    def test_default_profile_scores_moderate(self):
        for goal in RecoveryGoal:
            score = score_scene_goal_affinity(DEFAULT_PROFILE, goal)
            assert 0.3 <= score <= 0.7, (
                f"Default profile extreme for {goal.value}: {score}"
            )
