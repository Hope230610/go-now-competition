"""Tests for RouteReplanner — verifies replan logic, tuple unpack fix, and edge cases."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.route import (
    ConstraintSet,
    QueueTolerance,
    RouteLeg,
    RoutePlan,
    RouteReplanRequest,
    RouteScore,
    RouteScoreBreakdown,
    RouteStop,
    RouteExplanation,
)
from app.services.route_optimizer.optimizer import ScoredRoute
from app.services.route_planner.recovery_goal import RecoveryGoal
from app.services.poi_universe.models import UnifiedPOI


def _make_mock_db():
    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=Exception("no events table"))
    return mock_db


def _make_stop(place_id: int, name: str, lat: float = 39.9, lng: float = 116.4) -> RouteStop:
    return RouteStop(
        place_id=place_id,
        place_name=name,
        stop_type="quiet_cafe",
        scene_id="quiet_cafe",
        latitude=lat,
        longitude=lng,
        estimated_arrival_minutes=0,
        estimated_dwell_minutes=30,
        stop_reason="",
    )


def _make_original_route(stops: list[RouteStop]) -> RoutePlan:
    return RoutePlan(
        route_id="test-route-001",
        title="测试路线",
        stops=stops,
        legs=[],
        total_distance_meters=1000,
        estimated_total_minutes=120,
        route_score=RouteScore(
            final_score=0.8,
            breakdown=RouteScoreBreakdown(
                emotion_fit=0.8, distance_cost=0.7, time_cost=0.6,
                crowd_risk=0.3, preference_match=0.7, novelty=0.5, recovery_value=0.6,
            ),
            explanation=RouteExplanation(
                overall_summary="测试路线",
                dimension_explanations={},
            ),
        ),
    )


def _make_scored_route(n_stops: int = 2) -> ScoredRoute:
    stops = [
        UnifiedPOI(
            id=str(100 + i), name=f"新站点{i}",
            lat=39.95 + i * 0.01, lng=116.45 + i * 0.01,
            source="seed", scene_id="park_relax",
        )
        for i in range(n_stops)
    ]
    return ScoredRoute(
        stops=stops,
        final_score=0.70,
        dimension_scores={"emotion_fit": 0.8, "distance_cost": 0.6, "time_cost": 0.5, "preference_fit": 0.7, "novelty": 0.5, "ugc_fit": 0.4},
        strategy_label="恢复优先",
        narrative="测试叙事",
    )


class TestReplannerOptimizeUnpack:
    """Verify optimize() is called with 3-variable unpack (the P0-1 bug fix)."""

    @pytest.mark.asyncio
    async def test_optimize_returns_three_tuple_no_crash(self):
        """The core fix: replanner must not raise ValueError on 3-tuple unpack."""
        from app.services.route_planner.replanner import RouteReplanner

        mock_db = _make_mock_db()
        replanner = RouteReplanner(mock_db)

        original = _make_original_route([
            _make_stop(1, "站点A"),
            _make_stop(2, "站点B"),
            _make_stop(3, "站点C"),
            _make_stop(4, "站点D"),
        ])

        request = RouteReplanRequest(
            original_route_id="test-route-001",
            completed_poi_ids=["1", "2"],
            user_lat=39.92,
            user_lng=116.42,
        )

        scored = _make_scored_route(2)

        # Mock the candidate retriever to return candidates
        mock_candidates = {
            "soothe": [MagicMock(place_id=10, place_name="X", latitude=39.95, longitude=116.45, scene_id="park", match_score=0.8, address="", place_type="park")],
        }

        with patch(
            "app.services.route_planner.candidate_retriever.CandidateRetriever"
        ) as MockRetriever, patch(
            "app.services.route_planner.replanner.get_emotion_route_graph"
        ) as MockGraph:
            mock_retriever = AsyncMock()
            mock_retriever.retrieve_candidates = AsyncMock(return_value=mock_candidates)
            mock_retriever.enrich_with_emotion_profiles = AsyncMock(
                return_value={"soothe": [UnifiedPOI(id="10", name="X", lat=39.95, lng=116.45, source="seed", scene_id="park")]}
            )
            MockRetriever.return_value = mock_retriever

            mock_graph = MagicMock()
            mock_graph_result = MagicMock()
            mock_graph_result.primary_goal = RecoveryGoal.RESTORE_ENERGY
            mock_graph.query_graph.return_value = mock_graph_result
            MockGraph.return_value = mock_graph

            # Mock optimizer to return 3-tuple
            replanner._optimizer.optimize = AsyncMock(
                return_value=([scored], False, [])
            )

            # This should NOT raise ValueError
            response = await replanner.replan(request, original_route=original)

        assert response.replan_status in ("complete", "partial", "unchanged")
        assert response.completed_stops_count == 2


class TestReplannerTimeCompression:
    """Test that remaining time is correctly computed after delays."""

    @pytest.mark.asyncio
    async def test_time_compressed_when_over_budget(self):
        from app.services.route_planner.replanner import RouteReplanner

        mock_db = _make_mock_db()
        replanner = RouteReplanner(mock_db)

        # 4-stop route, user spent 90 min on first 2 stops (should have spent ~60)
        stops = [_make_stop(i, f"站点{i}") for i in range(1, 5)]
        original = _make_original_route(stops)
        # Override dwell to simulate time used
        original.stops[0].estimated_arrival_minutes = 0
        original.stops[0].estimated_dwell_minutes = 45
        original.stops[1].estimated_arrival_minutes = 45
        original.stops[1].estimated_dwell_minutes = 45

        request = RouteReplanRequest(
            original_route_id="test-route-001",
            completed_poi_ids=["1", "2"],
            updated_constraints=ConstraintSet(
                time_budget_minutes=120,
                queue_tolerance=QueueTolerance.LOW,
            ),
        )

        scored = _make_scored_route(2)

        with patch(
            "app.services.route_planner.candidate_retriever.CandidateRetriever"
        ) as MockRetriever, patch(
            "app.services.route_planner.replanner.get_emotion_route_graph"
        ) as MockGraph:
            mock_retriever = AsyncMock()
            mock_retriever.retrieve_candidates = AsyncMock(return_value={})
            mock_retriever.enrich_with_emotion_profiles = AsyncMock(return_value={})
            MockRetriever.return_value = mock_retriever

            mock_graph = MagicMock()
            mock_graph_result = MagicMock()
            mock_graph_result.primary_goal = RecoveryGoal.RESTORE_ENERGY
            mock_graph.query_graph.return_value = mock_graph_result
            MockGraph.return_value = mock_graph

            replanner._optimizer.optimize = AsyncMock(
                return_value=([scored], False, [])
            )

            response = await replanner.replan(request, original_route=original)

        # remaining_time = max(15, 120 - 90) = 30
        assert response.remaining_time_minutes == 30
        assert "time_compressed" in response.adjustments_applied


class TestReplannerSkipPOI:
    """Test that skipped POIs are handled correctly."""

    @pytest.mark.asyncio
    async def test_skipped_poi_not_in_completed(self):
        from app.services.route_planner.replanner import RouteReplanner

        mock_db = _make_mock_db()
        replanner = RouteReplanner(mock_db)

        # 4-stop route, user completed 1 and 3, skipped 2
        stops = [_make_stop(i, f"站点{i}") for i in range(1, 5)]
        original = _make_original_route(stops)

        request = RouteReplanRequest(
            original_route_id="test-route-001",
            completed_poi_ids=["1", "3"],
        )

        scored = _make_scored_route(2)

        with patch(
            "app.services.route_planner.candidate_retriever.CandidateRetriever"
        ) as MockRetriever, patch(
            "app.services.route_planner.replanner.get_emotion_route_graph"
        ) as MockGraph:
            mock_retriever = AsyncMock()
            mock_retriever.retrieve_candidates = AsyncMock(return_value={})
            mock_retriever.enrich_with_emotion_profiles = AsyncMock(return_value={})
            MockRetriever.return_value = mock_retriever

            mock_graph = MagicMock()
            mock_graph_result = MagicMock()
            mock_graph_result.primary_goal = RecoveryGoal.RESTORE_ENERGY
            mock_graph.query_graph.return_value = mock_graph_result
            MockGraph.return_value = mock_graph

            replanner._optimizer.optimize = AsyncMock(
                return_value=([scored], False, [])
            )

            response = await replanner.replan(request, original_route=original)

        # Only stops 1 and 3 should be in completed
        assert response.completed_stops_count == 2


class TestReplannerAllCompleted:
    """Test behavior when all POIs are completed."""

    @pytest.mark.asyncio
    async def test_all_completed_returns_completed_only(self):
        from app.services.route_planner.replanner import RouteReplanner

        mock_db = _make_mock_db()
        replanner = RouteReplanner(mock_db)

        stops = [_make_stop(i, f"站点{i}") for i in range(1, 4)]
        original = _make_original_route(stops)

        request = RouteReplanRequest(
            original_route_id="test-route-001",
            completed_poi_ids=["1", "2", "3"],
        )

        with patch(
            "app.services.route_planner.candidate_retriever.CandidateRetriever"
        ) as MockRetriever, patch(
            "app.services.route_planner.replanner.get_emotion_route_graph"
        ) as MockGraph:
            mock_retriever = AsyncMock()
            mock_retriever.retrieve_candidates = AsyncMock(return_value={})
            mock_retriever.enrich_with_emotion_profiles = AsyncMock(return_value={})
            MockRetriever.return_value = mock_retriever

            mock_graph = MagicMock()
            mock_graph_result = MagicMock()
            mock_graph_result.primary_goal = RecoveryGoal.RESTORE_ENERGY
            mock_graph.query_graph.return_value = mock_graph_result
            MockGraph.return_value = mock_graph

            replanner._optimizer.optimize = AsyncMock(
                return_value=([], False, [])
            )

            response = await replanner.replan(request, original_route=original)

        # No new stops, but completed stops preserved
        assert response.new_stops_count == 0
        assert response.completed_stops_count == 3


class TestReplannerNoContext:
    """Test behavior with no original route and no completed POIs."""

    @pytest.mark.asyncio
    async def test_no_context_returns_unchanged(self):
        from app.services.route_planner.replanner import RouteReplanner

        mock_db = _make_mock_db()

        replanner = RouteReplanner(mock_db)

        request = RouteReplanRequest(
            original_route_id="nonexistent-route",
            completed_poi_ids=[],
        )

        response = await replanner.replan(request, original_route=None)

        assert response.replan_status == "unchanged"
        assert response.completed_stops_count == 0
        assert response.new_stops_count == 0
