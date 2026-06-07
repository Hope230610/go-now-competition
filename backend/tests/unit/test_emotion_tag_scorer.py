"""Unit tests for EmotionTagScorer."""

import pytest
from app.services.scoring.emotion_tag_scorer import EmotionTagScorer


@pytest.fixture
def scorer():
    return EmotionTagScorer()


class TestEmotionTagScorer:
    def test_anxious_prefers_quiet_nature(self, scorer):
        """Anxious user should score high for quiet, sparse, nature, low-noise places."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "quiet",
                "crowd_level": "sparse",
                "setting": "nature",
                "noise_level": "low",
            },
            emotion="anxious",
        )

        assert result.fit_score > 0.7
        assert result.dimension_scores["atmosphere"] > 0.8
        assert result.dimension_scores["crowd_level"] > 0.8
        assert result.dimension_scores["setting"] > 0.8

    def test_anxious_scores_low_for_lively_crowded(self, scorer):
        """Anxious user should score low for lively, crowded places."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "lively",
                "crowd_level": "crowded",
                "setting": "urban",
                "noise_level": "loud",
            },
            emotion="anxious",
        )

        assert result.fit_score < 0.35

    def test_bored_prefers_vibrant(self, scorer):
        """Bored user should score high for vibrant, busy places."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "vibrant",
                "crowd_level": "busy",
                "setting": "outdoor",
                "noise_level": "moderate",
            },
            emotion="bored",
        )

        assert result.fit_score > 0.6

    def test_none_contextual_attrs_returns_neutral(self, scorer):
        """Missing contextual_attrs returns neutral 0.5 score."""
        result = scorer.compute_fit(
            contextual_attrs=None,
            emotion="anxious",
        )

        assert result.fit_score == 0.5

    def test_empty_contextual_attrs_returns_neutral(self, scorer):
        """Empty dict returns neutral 0.5 score."""
        result = scorer.compute_fit(
            contextual_attrs={},
            emotion="anxious",
        )

        assert result.fit_score == 0.5

    def test_unknown_emotion_returns_neutral(self, scorer):
        """Unknown emotion uses default preferences (neutral)."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "quiet",
                "crowd_level": "sparse",
                "setting": "nature",
                "noise_level": "low",
            },
            emotion="some_unknown_emotion",
        )

        # Default preferences are roughly neutral (0.5)
        assert 0.4 <= result.fit_score <= 0.6

    def test_unknown_attr_value_returns_neutral(self, scorer):
        """Unknown attribute value in contextual_attrs returns neutral for that dimension."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "some_unknown_value",
                "crowd_level": "sparse",
                "setting": "nature",
                "noise_level": "low",
            },
            emotion="anxious",
        )

        # atmosphere dimension should be neutral (0.5), others should be high
        assert result.dimension_scores["atmosphere"] == 0.5
        assert result.dimension_scores["crowd_level"] > 0.8

    def test_tired_prefers_cozy_silent(self, scorer):
        """Tired user should strongly prefer cozy, silent indoor spaces."""
        result = scorer.compute_fit(
            contextual_attrs={
                "atmosphere": "cozy",
                "crowd_level": "sparse",
                "setting": "indoor",
                "noise_level": "silent",
            },
            emotion="tired",
        )

        assert result.fit_score > 0.75

    def test_result_contains_all_fields(self, scorer):
        """Result contains all expected fields."""
        result = scorer.compute_fit(
            contextual_attrs={"atmosphere": "quiet", "crowd_level": "sparse"},
            emotion="anxious",
        )

        assert hasattr(result, "fit_score")
        assert hasattr(result, "dimension_scores")
        assert hasattr(result, "emotion_used")
        assert hasattr(result, "contextual_attrs_used")
        assert result.emotion_used == "anxious"
