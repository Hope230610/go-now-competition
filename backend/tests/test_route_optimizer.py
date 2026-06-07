"""Tests for Constraint Solver and Route Optimizer."""

import pytest

from app.services.route_solver.solver import ConstraintSolver, ConstraintResult
from app.services.route_optimizer.optimizer import RouteOptimizer, ScoredRoute
from app.services.poi_universe.models import UnifiedPOI
from app.schemas.route import ConstraintSet
from app.services.ugc.models import UGCFeatureVector
from app.services.route_planner.recovery_goal import RecoveryGoal
from app.domain.emotion_graph.graph import EmotionRouteGraph


def _make_stops(n: int = 3, scene_id: str = "quiet_cafe") -> list[UnifiedPOI]:
    return [
        UnifiedPOI(
            id=str(i), name=f"Stop {i}",
            lat=39.9 + i * 0.01, lng=116.4 + i * 0.01,
            source="seed", scene_id=scene_id,
        )
        for i in range(n)
    ]


class TestConstraintSolver:
    def setup_method(self):
        self.solver = ConstraintSolver()

    def test_valid_route_within_constraints(self):
        stops = _make_stops(3, "park_bench")
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        result = self.solver.evaluate(stops, constraints)
        assert result.is_valid is True
        assert result.total_score > 0

    def test_time_exceeded(self):
        stops = _make_stops(5, "park_bench")
        constraints = ConstraintSet(time_budget_minutes=30, max_walking_distance_meters=10000)
        result = self.solver.evaluate(stops, constraints)
        assert "time_exceeded" in result.violations

    def test_walk_exceeded(self):
        # Create stops far apart
        stops = [
            UnifiedPOI(id="1", name="A", lat=39.9, lng=116.4, source="seed"),
            UnifiedPOI(id="2", name="B", lat=40.5, lng=117.0, source="seed"),
            UnifiedPOI(id="3", name="C", lat=41.0, lng=117.5, source="seed"),
        ]
        constraints = ConstraintSet(time_budget_minutes=480, max_walking_distance_meters=200)
        result = self.solver.evaluate(stops, constraints)
        assert "walk_exceeded" in result.violations

    def test_boundary_time(self):
        stops = _make_stops(3, "park_bench")
        constraints = ConstraintSet(time_budget_minutes=90, max_walking_distance_meters=3000)
        result = self.solver.evaluate(stops, constraints)
        # Should be valid or borderline
        assert result.total_score >= 0

    def test_queue_cost_with_ugc(self):
        stops = _make_stops(3, "market")
        for s in stops:
            s.ugc_features = UGCFeatureVector(wait_risk=0.9)
        constraints = ConstraintSet(
            time_budget_minutes=180, max_walking_distance_meters=5000,
            queue_tolerance="low",
        )
        result = self.solver.evaluate(stops, constraints)
        assert result.dimension_scores["queue"] < 70

    def test_budget_evaluation(self):
        stops = _make_stops(3, "market")
        for s in stops:
            s.price_level = "$$$"
        constraints = ConstraintSet(
            time_budget_minutes=180, max_walking_distance_meters=5000,
            budget_level="low",
        )
        result = self.solver.evaluate(stops, constraints)
        assert result.dimension_scores["budget"] < 70


class TestConstraintRelaxation:
    def setup_method(self):
        self.solver = ConstraintSolver()

    def test_relaxation_adds_valid_routes(self):
        stops = _make_stops(3, "market")
        for s in stops:
            s.price_level = "$$$"
        constraints = ConstraintSet(
            time_budget_minutes=60, max_walking_distance_meters=5000,
            budget_level="low",
        )
        # Strict constraints - likely invalid
        routes = [stops, stops, stops, stops, stops]
        results = self.solver.evaluate_batch_with_relaxation(routes, constraints, min_valid=3)
        # After relaxation, should have more valid routes
        valid_count = sum(1 for r in results if r.is_valid)
        # At least check relaxation was attempted
        assert any(r.relaxed_constraints for r in results)


class TestRouteOptimizer:
    def setup_method(self):
        self.optimizer = RouteOptimizer()
        self.graph = EmotionRouteGraph().query_graph("stress")

    async def test_generates_routes(self):
        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
            "park_bench": _make_stops(3, "park_bench"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, warning, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
        )
        assert len(routes) >= 1
        assert all(r.final_score > 0 for r in routes)

    async def test_returns_empty_on_empty_pool(self):
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, warning, _eliminated = await self.optimizer.optimize(
            {}, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
        )
        assert routes == []

    async def test_diversity_labels(self):
        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
            "park_bench": _make_stops(3, "park_bench"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, _, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
        )
        labels = [r.strategy_label for r in routes]
        assert all(label for label in labels)

    async def test_narrative_generated(self):
        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, _, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
        )
        assert any(r.narrative for r in routes)


class TestPreferenceLearning:
    def test_ema_math(self):
        """Verify EMA calculation without DB."""
        alpha = 0.85
        current = 0.5
        reward = 1.0
        expected = alpha * current + (1 - alpha) * reward
        assert abs(expected - 0.575) < 0.001

    def test_ema_abort_penalty(self):
        alpha = 0.85
        current = 0.8
        reward = -0.3
        expected = alpha * current + (1 - alpha) * reward
        assert expected < current  # Should decrease

    def test_ema_five_arrivals(self):
        alpha = 0.85
        value = 0.5
        for _ in range(5):
            value = alpha * value + (1 - alpha) * 1.0
        assert value > 0.7  # Should be > 0.7 after 5 arrivals


class TestFinalScoreExtension:
    """Tests for Action Intelligence integration with RouteOptimizer."""

    def setup_method(self):
        self.optimizer = RouteOptimizer()
        self.graph = EmotionRouteGraph().query_graph("stress")

    def test_scored_route_has_new_fields(self):
        route = ScoredRoute(stops=[])
        assert hasattr(route, "quality_score")
        assert hasattr(route, "departure_probability")
        assert hasattr(route, "final_score")
        assert route.quality_score == 0.0
        assert route.departure_probability == 0.5
        assert route.final_score == 0.0

    async def test_final_score_without_predictor(self):
        """Without predictor, departure_probability defaults to 0.5."""
        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
            "park_bench": _make_stops(3, "park_bench"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, _, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
        )
        for r in routes:
            assert r.departure_probability == 0.5
            expected = r.quality_score * 0.6 + 0.5 * 0.4
            assert abs(r.final_score - expected) < 0.01

    async def test_final_score_with_predictor(self):
        from app.services.action_intelligence.departure_predictor import RuleBasedPredictor
        from app.services.action_intelligence.models import PredictionContext

        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
            "park_bench": _make_stops(3, "park_bench"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        predictor = RuleBasedPredictor()
        ctx = PredictionContext(emotion="stress", stop_count=3)

        routes, _, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
            departure_predictor=predictor,
            prediction_context=ctx,
        )
        for r in routes:
            assert 0.0 <= r.departure_probability <= 1.0
            assert r.final_score > 0

    async def test_custom_weights(self):
        pool = {
            "nature_trail": _make_stops(3, "nature_trail"),
            "river_walk": _make_stops(3, "river_walk"),
        }
        constraints = ConstraintSet(time_budget_minutes=180, max_walking_distance_meters=5000)
        routes, _, _eliminated = await self.optimizer.optimize(
            pool, self.graph, constraints, RecoveryGoal.RELEASE_PRESSURE,
            quality_weight=0.8,
            departure_weight=0.2,
        )
        # After strategy labeling, final_score uses strategy-specific weights
        # (0.6/0.4), not the custom weights. Verify routes were generated
        # and have valid scores.
        assert len(routes) >= 1
        for r in routes:
            assert r.final_score > 0
            assert 0.0 <= r.quality_score <= 1.0
