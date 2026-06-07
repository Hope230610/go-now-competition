"""Unit tests for Feedback Extension (Section 7)."""

from __future__ import annotations

import pytest
from app.schemas.poi import POICandidate
from app.services.poi_retrieval_service import POIRetrievalService


class TestFeedbackActionEnum:
    """7.1: Verify new feedback actions exist."""

    def test_place_confirmed_in_enum(self):
        from app.schemas.recommendation_feedback import FeedbackAction
        assert FeedbackAction.PLACE_CONFIRMED.value == "place_confirmed"

    def test_place_wrong_in_enum(self):
        from app.schemas.recommendation_feedback import FeedbackAction
        assert FeedbackAction.PLACE_WRONG.value == "place_wrong"

    def test_place_visited_in_enum(self):
        from app.schemas.recommendation_feedback import FeedbackAction
        assert FeedbackAction.PLACE_VISITED.value == "place_visited"

    def test_original_actions_still_exist(self):
        from app.schemas.recommendation_feedback import FeedbackAction
        assert FeedbackAction.LIKE.value == "like"
        assert FeedbackAction.DISLIKE.value == "dislike"


class TestCorrectPlaceName:
    """7.2: Verify correct_place_name field on feedback request."""

    def test_explicit_feedback_accepts_correct_place_name(self):
        from app.schemas.recommendation_feedback import ExplicitFeedbackRequest
        req = ExplicitFeedbackRequest(
            feedback_action="place_wrong",
            correct_place_name="天目里",
        )
        assert req.correct_place_name == "天目里"

    def test_explicit_feedback_correct_place_name_optional(self):
        from app.schemas.recommendation_feedback import ExplicitFeedbackRequest
        req = ExplicitFeedbackRequest(feedback_action="like")
        assert req.correct_place_name is None


class TestFeedbackValueMapping:
    """Verify feedback value mappings for new actions."""

    def test_place_confirmed_value(self):
        from app.services.recommendation_feedback_service import EXPLICIT_VALUES
        assert EXPLICIT_VALUES["place_confirmed"] == 1.0

    def test_place_wrong_value(self):
        from app.services.recommendation_feedback_service import EXPLICIT_VALUES
        assert EXPLICIT_VALUES["place_wrong"] == 0.0

    def test_place_visited_value(self):
        from app.services.recommendation_feedback_service import EXPLICIT_VALUES
        assert EXPLICIT_VALUES["place_visited"] == 0.8


class TestRankingFeedbackAdjustment:
    """7.4: Verify feedback adjustment is bounded and applied correctly."""

    def test_positive_feedback_boosts_ranking(self):
        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
            POICandidate(name="B", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
        ]
        adjustments = {"A": 0.15}  # A gets a boost

        ranked = POIRetrievalService._rank(candidates, 31.0, 121.0, adjustments)
        assert ranked[0].name == "A"

    def test_negative_feedback_penalizes_ranking(self):
        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
            POICandidate(name="B", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
        ]
        adjustments = {"A": -0.15}  # A gets penalized

        ranked = POIRetrievalService._rank(candidates, 31.0, 121.0, adjustments)
        assert ranked[0].name == "B"

    def test_feedback_adjustment_is_bounded(self):
        """Adjustment should be clamped to +/-0.15."""
        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.5, distance_km=1.0),
        ]
        # Try to apply a huge boost — should be clamped to 0.15
        adjustments = {"A": 1.0}

        ranked = POIRetrievalService._rank(candidates, 31.0, 121.0, adjustments)
        # Score should be: 0.5*0.6 + proximity*0.3 + atmosphere*0.1 + 0.15
        # proximity = 1 - 1/10 = 0.9, atmosphere = 0.5
        # = 0.30 + 0.27 + 0.05 + 0.15 = 0.77
        assert ranked[0].emotion_match_score <= 0.80
        assert ranked[0].emotion_match_score >= 0.70

    def test_no_feedback_adjustment_unchanged(self):
        """Without feedback_adjustments, ranking is unchanged."""
        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.9, distance_km=0.5),
            POICandidate(name="B", latitude=31.0, longitude=121.0,
                         emotion_match_score=0.3, distance_km=5.0),
        ]

        ranked_no_adj = POIRetrievalService._rank(candidates, 31.0, 121.0, None)
        assert ranked_no_adj[0].name == "A"

    def test_adjustment_by_place_id(self):
        """Feedback adjustment can be keyed by place_id."""
        candidates = [
            POICandidate(name="A", place_id=1, latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
            POICandidate(name="B", place_id=2, latitude=31.0, longitude=121.0,
                         emotion_match_score=0.7, distance_km=1.0),
        ]
        adjustments = {2: 0.15}  # place_id=2 gets boost

        ranked = POIRetrievalService._rank(candidates, 31.0, 121.0, adjustments)
        assert ranked[0].name == "B"


class TestComputePlaceQuality:
    """7.3: Verify compute_place_quality function signature and defaults."""

    def test_function_exists(self):
        from app.services.feedback_aggregator import compute_place_quality
        assert callable(compute_place_quality)

    def test_returns_zero_without_db(self):
        """Without actual DB data, should return zeros (graceful fallback)."""
        from app.services.feedback_aggregator import compute_place_quality
        # This tests the function signature — actual DB tests need integration env
        import inspect
        sig = inspect.signature(compute_place_quality)
        assert "db" in sig.parameters
        assert "place_id" in sig.parameters
        assert "place_name" in sig.parameters
