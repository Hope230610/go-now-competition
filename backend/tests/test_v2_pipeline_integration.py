"""Integration test for the Emotion Route Engine V2 pipeline."""

import pytest

from app.domain.emotion_graph.graph import EmotionRouteGraph
from app.services.route_solver.solver import ConstraintSolver
from app.services.route_optimizer.optimizer import RouteOptimizer
from app.services.poi_universe.models import UnifiedPOI
from app.services.ugc.models import UGCFeatureVector
from app.schemas.route import ConstraintSet
from app.services.route_planner.recovery_goal import RecoveryGoal


class TestV2PipelineIntegration:
    """Test the V2 pipeline components work together without DB."""

    async def test_full_pipeline_flow(self):
        """Simulate: stress → graph → candidates → optimize → routes."""
        # Step 1: EmotionRouteGraph
        graph = EmotionRouteGraph()
        result = graph.query_graph("stress")
        assert result.primary_goal == RecoveryGoal.RELEASE_PRESSURE
        assert len(result.scene_nodes) >= 2

        # Step 2: Simulate POI candidates
        pool: dict[str, list[UnifiedPOI]] = {}
        for node in result.scene_nodes[:3]:
            pois = [
                UnifiedPOI(
                    id=f"{node.scene_type}_{i}",
                    name=f"{node.scene_type} Place {i}",
                    lat=39.9 + i * 0.005,
                    lng=116.4 + i * 0.005,
                    source="seed",
                    scene_id=node.scene_type,
                    tags=list(node.poi_tags),
                    ugc_features=UGCFeatureVector(
                        quiet_score=0.7, crowd_score=0.3,
                        wait_risk=0.2, recovery_value=0.7,
                    ),
                )
                for i in range(3)
            ]
            pool[node.scene_type] = pois

        # Step 3: RouteOptimizer (includes ConstraintSolver)
        constraints = ConstraintSet(
            time_budget_minutes=180,
            max_walking_distance_meters=5000,
        )

        optimizer = RouteOptimizer()
        routes, warning, _eliminated = await optimizer.optimize(
            candidate_pool=pool,
            graph_result=result,
            constraints=constraints,
            recovery_goal=result.primary_goal,
        )

        # Assertions
        assert len(routes) >= 1
        assert len(routes) <= 3
        for route in routes:
            assert len(route.stops) >= 2
            assert route.final_score > 0
            assert route.strategy_label  # Should have a label

    async def test_pipeline_with_preference_profile(self):
        """Test pipeline with user preferences."""
        graph = EmotionRouteGraph()
        result = graph.query_graph("fatigue")

        pool = {
            "quiet_cafe": [
                UnifiedPOI(
                    id="1", name="Quiet Cafe", lat=39.9, lng=116.4,
                    source="seed", scene_id="quiet_cafe",
                ),
            ],
            "park_bench": [
                UnifiedPOI(
                    id="2", name="Park Bench", lat=39.91, lng=116.41,
                    source="seed", scene_id="park_bench",
                ),
            ],
            "river_walk": [
                UnifiedPOI(
                    id="3", name="River Walk", lat=39.92, lng=116.42,
                    source="seed", scene_id="river_walk",
                ),
            ],
        }

        constraints = ConstraintSet(time_budget_minutes=120, max_walking_distance_meters=3000)
        preference = {"quiet_cafe": 0.9, "park_bench": 0.7}

        optimizer = RouteOptimizer()
        routes, _, _eliminated = await optimizer.optimize(
            candidate_pool=pool,
            graph_result=result,
            constraints=constraints,
            recovery_goal=result.primary_goal,
            preference_profile=preference,
        )

        assert len(routes) >= 1

    def test_ema_preference_update_math(self):
        """Verify EMA math produces expected preference changes over 5 uses."""
        alpha = 0.85
        value = 0.5  # Initial

        # 5 poi_arrive events (reward=1.0)
        for _ in range(5):
            value = alpha * value + (1 - alpha) * 1.0

        assert value > 0.7, f"After 5 arrivals, preference should be > 0.7, got {value}"

        # Verify abort decreases preference
        value_before = value
        value = alpha * value + (1 - alpha) * (-0.3)
        assert value < value_before, "Abort should decrease preference"
