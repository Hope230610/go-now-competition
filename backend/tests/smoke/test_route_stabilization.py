"""Smoke tests for Route Planning stabilization.

Verifies the critical path: ConstraintSolver type safety,
RouteOptimizer exception guard, and basic pipeline integrity.
"""

import pytest

from app.services.route_solver.solver import (
    ConstraintSolver,
    ConstraintResult,
    _normalize_budget_level,
    _denormalize_budget_level,
)
from app.services.route_optimizer.optimizer import RouteOptimizer, ScoredRoute
from app.services.poi_universe.models import UnifiedPOI
from app.schemas.route import ConstraintSet, QueueTolerance
from app.services.ugc.models import UGCFeatureVector
from app.services.route_planner.recovery_goal import RecoveryGoal
from app.domain.emotion_graph.graph import EmotionRouteGraph, GraphQueryResult, SceneNode


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_pois(
    n: int = 3,
    scene_id: str = "quiet_cafe",
    price_level: str | None = None,
) -> list[UnifiedPOI]:
    return [
        UnifiedPOI(
            id=str(i),
            name=f"POI {i}",
            lat=39.9 + i * 0.005,
            lng=116.4 + i * 0.005,
            source="seed",
            scene_id=scene_id,
            price_level=price_level,
        )
        for i in range(n)
    ]


def _make_graph_result(scene_type: str = "quiet_cafe") -> GraphQueryResult:
    return GraphQueryResult(
        primary_goal=RecoveryGoal.RESTORE_ENERGY,
        secondary_goals=(),
        scene_nodes=(SceneNode(scene_type=scene_type, affinity=0.8, poi_tags=()),),
        poi_tags=(),
        confidence=0.7,
    )


# ---------------------------------------------------------------------------
# Case 1: Fatigue + want to walk
# ---------------------------------------------------------------------------

class TestCase1FatigueWalk:
    async def test_route_generated(self):
        pois = _make_pois(4, "park_bench") + _make_pois(2, "riverside_walk")
        pool = {"park_bench": pois[:4], "riverside_walk": pois[4:]}
        optimizer = RouteOptimizer()
        constraints = ConstraintSet(time_budget_minutes=120, max_walking_distance_meters=3000)
        routes, warning, eliminated = await optimizer.optimize(
            pool, _make_graph_result("park_bench"), constraints,
            RecoveryGoal.RESTORE_ENERGY,
        )
        assert len(routes) >= 1
        for r in routes:
            assert len(r.stops) >= 2


# ---------------------------------------------------------------------------
# Case 2: Stress + want to eat
# ---------------------------------------------------------------------------

class TestCase2StressEat:
    async def test_route_generated(self):
        pois = _make_pois(3, "quiet_cafe") + _make_pois(3, "comfort_food")
        pool = {"quiet_cafe": pois[:3], "comfort_food": pois[3:]}
        optimizer = RouteOptimizer()
        constraints = ConstraintSet(time_budget_minutes=90, max_walking_distance_meters=2000)
        routes, warning, eliminated = await optimizer.optimize(
            pool, _make_graph_result("quiet_cafe"), constraints,
            RecoveryGoal.RELEASE_PRESSURE,
        )
        assert len(routes) >= 1


# ---------------------------------------------------------------------------
# Case 3: Weekend relaxation
# ---------------------------------------------------------------------------

class TestCase3WeekendRelax:
    async def test_route_generated(self):
        pois = _make_pois(3, "park_bench") + _make_pois(3, "riverside_walk") + _make_pois(2, "quiet_cafe")
        pool = {"park_bench": pois[:3], "riverside_walk": pois[3:6], "quiet_cafe": pois[6:]}
        optimizer = RouteOptimizer()
        constraints = ConstraintSet(time_budget_minutes=240, max_walking_distance_meters=5000)
        routes, warning, eliminated = await optimizer.optimize(
            pool, _make_graph_result("park_bench"), constraints,
            RecoveryGoal.RESTORE_ENERGY,
        )
        assert len(routes) >= 1
        for r in routes:
            assert len(r.stops) >= 3


# ---------------------------------------------------------------------------
# Case 4: Date / couple
# ---------------------------------------------------------------------------

class TestCase4DateCouple:
    async def test_route_generated(self):
        pois = _make_pois(3, "scenic_spot") + _make_pois(3, "quiet_cafe")
        pool = {"scenic_spot": pois[:3], "quiet_cafe": pois[3:]}
        optimizer = RouteOptimizer()
        constraints = ConstraintSet(
            time_budget_minutes=180, max_walking_distance_meters=4000,
            food_preference="good",
        )
        routes, warning, eliminated = await optimizer.optimize(
            pool, _make_graph_result("scenic_spot"), constraints,
            RecoveryGoal.SEEK_NOVELTY,
        )
        assert len(routes) >= 1


# ---------------------------------------------------------------------------
# Case 5: Limited budget
# ---------------------------------------------------------------------------

class TestCase5BudgetLimited:
    def test_budget_constraint_applied(self):
        solver = ConstraintSolver()
        pois = _make_pois(3, "quiet_cafe", price_level="$")
        constraints = ConstraintSet(budget_level="low")
        result = solver.evaluate(pois, constraints)
        assert result.dimension_scores["budget"] > 50

    def test_high_budget_passes(self):
        solver = ConstraintSolver()
        pois = _make_pois(3, "quiet_cafe", price_level="$$$")
        constraints = ConstraintSet(budget_level="high")
        result = solver.evaluate(pois, constraints)
        assert result.dimension_scores["budget"] > 50


# ---------------------------------------------------------------------------
# Budget normalizer
# ---------------------------------------------------------------------------

class TestBudgetNormalizer:
    def test_low_maps_to_1(self):
        assert _normalize_budget_level("low") == 1

    def test_medium_maps_to_2(self):
        assert _normalize_budget_level("medium") == 2

    def test_high_maps_to_3(self):
        assert _normalize_budget_level("high") == 3

    def test_unknown_defaults_to_2(self):
        assert _normalize_budget_level("unknown") == 2

    def test_denormalize_roundtrip(self):
        for level in [1, 2, 3]:
            s = _denormalize_budget_level(level)
            assert _normalize_budget_level(s) == level


# ---------------------------------------------------------------------------
# QueueTolerance enum
# ---------------------------------------------------------------------------

class TestQueueToleranceEnum:
    def test_high_value_exists(self):
        assert QueueTolerance.HIGH.value == "high"

    def test_all_values(self):
        assert {e.value for e in QueueTolerance} == {"none", "low", "moderate", "high"}


# ---------------------------------------------------------------------------
# Constraint relaxation with fixed types
# ---------------------------------------------------------------------------

class TestConstraintRelaxation:
    def test_relaxation_does_not_crash(self):
        solver = ConstraintSolver()
        # Far-apart stops to force constraint violations
        stops = [
            UnifiedPOI(id="1", name="A", lat=39.9, lng=116.4, source="seed"),
            UnifiedPOI(id="2", name="B", lat=40.5, lng=117.0, source="seed"),
            UnifiedPOI(id="3", name="C", lat=41.0, lng=117.5, source="seed"),
        ]
        constraints = ConstraintSet(
            time_budget_minutes=30,
            max_walking_distance_meters=200,
            budget_level="low",
            queue_tolerance=QueueTolerance.LOW,
        )
        results = solver.evaluate_batch_with_relaxation([stops], constraints, min_valid=3)
        assert len(results) == 1
        # Should not raise TypeError or ValidationError


# ---------------------------------------------------------------------------
# RouteOptimizer exception guard
# ---------------------------------------------------------------------------

class TestOptimizerExceptionGuard:
    async def test_empty_pool_returns_empty(self):
        optimizer = RouteOptimizer()
        routes, warning, eliminated = await optimizer.optimize(
            {}, _make_graph_result(), ConstraintSet(), RecoveryGoal.RESTORE_ENERGY,
        )
        assert routes == []
        assert warning is False
        assert eliminated == []

    async def test_invalid_pool_returns_empty(self):
        optimizer = RouteOptimizer()
        # Pool with empty lists
        routes, warning, eliminated = await optimizer.optimize(
            {"quiet_cafe": []}, _make_graph_result(), ConstraintSet(),
            RecoveryGoal.RESTORE_ENERGY,
        )
        assert routes == []
