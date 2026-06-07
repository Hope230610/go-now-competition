"""End-to-end test for the intelligent route planning pipeline.

Mocks external APIs (Amap, Gemini) but exercises the full in-process flow:
  POST /api/v1/routes/plan  -->  generator  -->  TradeoffEngine  -->  persistence
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from app.main import app
from app.schemas.route import (
    ConstraintSet,
    EmotionNeedResult,
    RoutePlan,
    RoutePlanResponse,
    RoutePlanRequest,
    RouteScore,
    RouteScoreBreakdown,
    RouteExplanation,
    RouteStop as SchemaRouteStop,
    RouteLeg,
    TradeoffResult,
)


# ---------------------------------------------------------------------------
# Helpers — build a minimal RoutePlanResponse that the generator would return
# ---------------------------------------------------------------------------

def _build_score_breakdown(**overrides) -> RouteScoreBreakdown:
    return RouteScoreBreakdown(
        emotion_fit=overrides.get("emotion_fit", 0.80),
        distance_cost=overrides.get("distance_cost", 0.60),
        time_cost=overrides.get("time_cost", 0.70),
        crowd_risk=overrides.get("crowd_risk", 0.50),
        preference_match=overrides.get("preference_match", 0.65),
        novelty=overrides.get("novelty", 0.55),
        recovery_value=overrides.get("recovery_value", 0.75),
    )


def _build_route(route_id: str, title: str, **score_overrides) -> RoutePlan:
    breakdown = _build_score_breakdown(**score_overrides)
    return RoutePlan(
        route_id=route_id,
        title=title,
        stops=[
            SchemaRouteStop(
                place_id=1,
                place_name="Cafe A",
                stop_type="rest",
                scene_id="cafe",
                latitude=39.90,
                longitude=116.39,
                estimated_arrival_minutes=0,
                estimated_dwell_minutes=30,
                stop_reason="quiet rest",
            ),
            SchemaRouteStop(
                place_id=2,
                place_name="Park B",
                stop_type="explore",
                scene_id="park",
                latitude=39.91,
                longitude=116.40,
                estimated_arrival_minutes=40,
                estimated_dwell_minutes=45,
                stop_reason="nature recovery",
            ),
        ],
        legs=[
            RouteLeg(
                from_place_id=1,
                to_place_id=2,
                distance_meters=800,
                estimated_walk_minutes=10,
            ),
        ],
        total_distance_meters=800,
        estimated_total_minutes=85,
        route_score=RouteScore(
            final_score=0.72,
            breakdown=breakdown,
            explanation=RouteExplanation(
                overall_summary="A calming route",
                dimension_explanations={"emotion_fit": "Good match"},
            ),
        ),
    )


def _build_fake_response() -> RoutePlanResponse:
    """Three routes with differentiated scores for TradeoffEngine."""
    return RoutePlanResponse(
        routes=[
            _build_route("r-1", "恢复优先", emotion_fit=0.95, recovery_value=0.90),
            _build_route("r-2", "效率优先", time_cost=0.95, distance_cost=0.90),
            _build_route("r-3", "探索优先", novelty=0.90, emotion_fit=0.50),
        ],
        emotion_context=EmotionNeedResult(
            emotion="tired",
            need="rest",
            route_style="calm",
            recovery_sequence=["rest", "nature"],
        ),
        constraints_applied=ConstraintSet(),
        generation_time_ms=200,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.e2e
async def test_plan_returns_tradeoff_and_persistence():
    """POST /routes/plan should return routes with tradeoff analysis and a persisted route_plan_id."""

    fake_response = _build_fake_response()

    # Patch the generator to return our fake response
    with patch(
        "app.api.v1.routes.RecoveryRouteGenerator"
    ) as MockGenerator, patch(
        "app.repositories.route_plan_repo.RoutePlanRepository"
    ) as MockRepo, patch(
        "app.middleware.identity.resolve_identity_context",
        new_callable=AsyncMock,
    ) as MockIdentity, patch(
        "app.middleware.identity.AsyncSessionLocal",
    ) as MockSessionLocal:
        # Generator mock
        mock_gen_instance = MockGenerator.return_value
        mock_gen_instance.generate_v2 = AsyncMock(return_value=fake_response)

        # Repository mock — plan persistence
        mock_repo_instance = MockRepo.return_value
        mock_plan = MagicMock()
        mock_plan.id = 1
        mock_plan.public_id = "plan-uuid-001"
        mock_repo_instance.create_plan = AsyncMock(return_value=mock_plan)
        mock_repo_instance.create_stops = AsyncMock(return_value=[MagicMock()])

        # Identity mock — skip DB lookup
        mock_identity = MagicMock()
        mock_identity.user_id = 1
        MockIdentity.return_value = mock_identity
        MockSessionLocal.return_value.__aenter__ = AsyncMock(return_value=MagicMock())
        MockSessionLocal.return_value.__aexit__ = AsyncMock(return_value=False)

        # Override DB dependency to avoid real connection
        async def _fake_db():
            yield MagicMock()

        app.dependency_overrides[__import__("app.db", fromlist=["get_async_session"]).get_async_session] = _fake_db

        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as ac:
                resp = await ac.post(
                    "/api/v1/routes/plan",
                    json={
                        "emotion": "tired",
                        "user_lat": 39.90,
                        "user_lng": 116.39,
                        "time_budget_minutes": 120,
                    },
                    headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440000"},
                )
        finally:
            app.dependency_overrides.clear()

    assert resp.status_code == 200
    body = resp.json()

    # Routes should be present
    assert len(body["routes"]) == 3

    # Each route should have a tradeoff field (non-null)
    for route in body["routes"]:
        tradeoff = route.get("tradeoff")
        assert tradeoff is not None, f"Route {route['route_id']} missing tradeoff"
        assert "gains" in tradeoff
        assert "sacrifices" in tradeoff
        assert "explanation" in tradeoff
        assert "route_label" in tradeoff

    # route_plan_id should be present (persistence was called)
    assert body.get("route_plan_id") == "plan-uuid-001"

    # Verify repository was called
    mock_repo_instance.create_plan.assert_awaited_once()
    mock_repo_instance.create_stops.assert_awaited_once()
