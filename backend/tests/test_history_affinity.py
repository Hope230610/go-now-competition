"""Tests for history_affinity scoring dimension."""

from app.schemas.route import (
    ConstraintSet,
    EmotionNeedResult,
    RouteLeg,
    RoutePlan,
    RouteScore,
    RouteScoreBreakdown,
    RouteExplanation,
    RouteStop,
)
from app.services.route_planner.route_scorer import (
    RECOVERY_FIRST_WEIGHTS,
    RouteScorer,
    ScoringWeights,
)


def _make_route(stops_types: list[str]) -> RoutePlan:
    """Create a minimal route for testing."""
    stops = []
    for i, st in enumerate(stops_types):
        stops.append(RouteStop(
            place_id=i + 1,
            place_name=f"Place {i + 1}",
            stop_type=st,
            scene_id=st,
            latitude=39.9 + i * 0.001,
            longitude=116.4 + i * 0.001,
            estimated_arrival_minutes=i * 30,
            estimated_dwell_minutes=30,
            stop_reason="test",
        ))
    return RoutePlan(
        route_id="test_route",
        title="Test Route",
        stops=stops,
        legs=[],
        total_distance_meters=1000,
        estimated_total_minutes=90,
        route_score=RouteScore(
            final_score=0.0,
            breakdown=RouteScoreBreakdown(
                emotion_fit=0.0, distance_cost=0.0, time_cost=0.0,
                crowd_risk=0.0, preference_match=0.0, novelty=0.0,
                recovery_value=0.0,
            ),
            explanation=RouteExplanation(overall_summary="", dimension_explanations={}),
        ),
    )


class TestHistoryAffinity:
    """Test _score_history_affinity."""

    def test_no_profile_returns_neutral(self):
        scorer = RouteScorer()
        route = _make_route(["rest", "explore"])
        score = scorer._score_history_affinity(route, None)
        assert score == 0.5

    def test_empty_stops_returns_neutral(self):
        scorer = RouteScorer()
        route = _make_route([])
        score = scorer._score_history_affinity(route, {"rest": 0.8})
        assert score == 0.5

    def test_matching_preference_boosts_score(self):
        scorer = RouteScorer()
        route = _make_route(["rest", "rest", "explore"])
        profile = {"rest": 0.9, "explore": 0.3}
        score = scorer._score_history_affinity(route, profile)
        # (0.9 + 0.9 + 0.3) / 3 = 0.7
        assert abs(score - 0.7) < 0.01

    def test_no_matching_types_returns_neutral(self):
        scorer = RouteScorer()
        route = _make_route(["soothe", "comfort"])
        profile = {"rest": 0.9, "explore": 0.8}
        score = scorer._score_history_affinity(route, profile)
        # Both look up → 0.5 (default when not found)
        assert score == 0.5

    def test_partial_match(self):
        scorer = RouteScorer()
        route = _make_route(["rest", "unknown_type"])
        profile = {"rest": 0.8}
        score = scorer._score_history_affinity(route, profile)
        # rest: 0.8, unknown_type: 0.5 (not in profile)
        # (0.8 + 0.5) / 2 = 0.65
        assert abs(score - 0.65) < 0.01


class TestScoringWeights8D:
    """Test 8-dimensional scoring weights sum to 1.0."""

    def test_default_weights_sum(self):
        w = ScoringWeights()
        total = sum(w.as_dict().values())
        assert abs(total - 1.0) < 0.01

    def test_recovery_first_weights_sum(self):
        total = sum(RECOVERY_FIRST_WEIGHTS.as_dict().values())
        assert abs(total - 1.0) < 0.01

    def test_all_adjustment_presets_sum(self):
        from app.services.route_planner.route_scorer import ADJUSTMENT_PRESETS
        for name, preset in ADJUSTMENT_PRESETS.items():
            total = sum(preset.values())
            assert abs(total - 1.0) < 0.01, f"{name} weights sum = {total}"

    def test_default_has_history_affinity(self):
        w = ScoringWeights()
        assert w.history_affinity == 0.15
        assert "history_affinity" in w.as_dict()


class TestScoreRouteWithHistory:
    """Test full scoring pipeline with history_affinity."""

    def test_score_includes_history_affinity(self):
        scorer = RouteScorer(weights=RECOVERY_FIRST_WEIGHTS)
        route = _make_route(["release", "soothe", "pleasure"])
        need = EmotionNeedResult(
            emotion="stress", need="release",
            route_style="gentle_release",
            recovery_sequence=["release", "soothe", "pleasure"],
        )
        constraints = ConstraintSet()
        profile = {"release": 0.9, "soothe": 0.7, "pleasure": 0.5}

        scored = scorer.score_route(route, need, constraints, preference_profile=profile)
        assert scored.route_score.breakdown.history_affinity > 0.0
        assert scored.route_score.breakdown.history_affinity <= 1.0
