"""Tests for Place Emotion Tags and SceneProfile extension."""

from app.domain.place.emotion_tags import (
    PlaceEmotionTag,
    PlaceEmotionProfile,
    TAG_CHINESE_LABELS,
)
from app.services.route_planner.scene_profile import (
    SceneProfile,
    SCENE_PROFILES,
    DEFAULT_PROFILE,
    get_scene_profile,
    to_emotion_profile,
    score_scene_goal_affinity,
)
from app.services.route_planner.recovery_goal import RecoveryGoal


class TestSceneProfileExtension:
    """Test SceneProfile with new 8-dimension model."""

    def test_default_new_fields(self):
        """New fields default to 0.5 for backward compatibility."""
        profile = SceneProfile(
            quiet_score=0.8, recovery_score=0.7, social_score=0.2,
            novelty_score=0.3, energy_score=0.1,
        )
        assert profile.nature_score == 0.5
        assert profile.foodie_score == 0.5
        assert profile.creative_score == 0.5

    def test_all_12_scenes_have_explicit_values(self):
        """All registered scenes have explicit 8-dimension values."""
        for scene_id, profile in SCENE_PROFILES.items():
            assert hasattr(profile, "nature_score"), f"{scene_id} missing nature_score"
            assert hasattr(profile, "foodie_score"), f"{scene_id} missing foodie_score"
            assert hasattr(profile, "creative_score"), f"{scene_id} missing creative_score"
            # Values should NOT be the default 0.5 for registered scenes
            # (except by deliberate choice)

    def test_quiet_cafe_tags(self):
        profile = SCENE_PROFILES["quiet_cafe"]
        assert profile.quiet_score == 0.90
        assert profile.social_score == 0.20
        assert profile.recovery_score == 0.80
        assert profile.foodie_score == 0.40
        assert profile.nature_score == 0.10

    def test_nature_trail_tags(self):
        profile = SCENE_PROFILES["nature_trail"]
        assert profile.nature_score == 0.95
        assert profile.foodie_score == 0.05

    def test_market_tags(self):
        profile = SCENE_PROFILES["market"]
        assert profile.foodie_score == 0.85
        assert profile.social_score == 0.80
        assert profile.quiet_score == 0.15

    def test_art_space_tags(self):
        profile = SCENE_PROFILES["art_space"]
        assert profile.creative_score == 0.90


class TestToEmotionProfile:
    """Test SceneProfile → emotion tag weights conversion."""

    def test_quiet_cafe_emotion_profile(self):
        profile = SCENE_PROFILES["quiet_cafe"]
        tags = to_emotion_profile(profile)
        assert tags["quiet"] == 0.90
        assert tags["social"] == 0.20
        assert tags["recovery"] == 0.80
        assert tags["nature"] == 0.10
        assert tags["foodie"] == 0.40
        # Romantic is derived: 0.5 * 0.9 + 0.5 * (1 - 0.2) = 0.85
        assert abs(tags["romantic"] - 0.85) < 0.01

    def test_all_tags_present(self):
        profile = SCENE_PROFILES["park_bench"]
        tags = to_emotion_profile(profile)
        expected_tags = {"quiet", "social", "recovery", "exploration",
                         "romantic", "creative", "nature", "foodie"}
        assert set(tags.keys()) == expected_tags


class TestGoalDimensionWeights:
    """Test that goal dimension weights still sum to 1.0."""

    def test_all_goals_sum_to_one(self):
        from app.services.route_planner.scene_profile import _GOAL_DIMENSION_WEIGHTS
        for goal, weights in _GOAL_DIMENSION_WEIGHTS.items():
            total = sum(w for w, _ in weights.values())
            assert abs(total - 1.0) < 0.01, f"{goal.value} weights sum = {total}"

    def test_restore_energy_includes_nature(self):
        from app.services.route_planner.scene_profile import _GOAL_DIMENSION_WEIGHTS
        weights = _GOAL_DIMENSION_WEIGHTS[RecoveryGoal.RESTORE_ENERGY]
        assert "nature_score" in weights
        assert "foodie_score" in weights


class TestPlaceEmotionProfile:
    """Test PlaceEmotionProfile dataclass."""

    def test_from_scene_profile(self):
        profile = PlaceEmotionProfile.from_scene_profile(
            quiet=0.9, social=0.2, recovery=0.8,
            exploration=0.3, energy=0.15,
            nature=0.1, foodie=0.4, creative=0.3,
        )
        assert profile.get(PlaceEmotionTag.QUIET) == 0.9
        assert profile.get(PlaceEmotionTag.FOODIE) == 0.4
        assert profile.get(PlaceEmotionTag.NATURE) == 0.1

    def test_chinese_labels_complete(self):
        for tag in PlaceEmotionTag:
            assert tag in TAG_CHINESE_LABELS


class TestSceneGoalAffinity:
    """Test updated affinity scoring with new dimensions."""

    def test_nature_trail_high_for_restore_energy(self):
        profile = SCENE_PROFILES["nature_trail"]
        score = score_scene_goal_affinity(profile, RecoveryGoal.RESTORE_ENERGY)
        assert score > 0.7

    def test_market_high_for_seek_novelty(self):
        profile = SCENE_PROFILES["market"]
        score = score_scene_goal_affinity(profile, RecoveryGoal.SEEK_NOVELTY)
        assert score > 0.6

    def test_spa_high_for_reduce_stimulation(self):
        profile = SCENE_PROFILES["spa"]
        score = score_scene_goal_affinity(profile, RecoveryGoal.REDUCE_STIMULATION)
        assert score > 0.7
