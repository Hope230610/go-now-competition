"""Delivery-lock E2E coverage for route plan, adjust, and replan."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db import get_async_session
from app.main import app


class _DummySessionContext:
    async def __aenter__(self) -> AsyncMock:
        return AsyncMock()

    async def __aexit__(self, *args: Any) -> bool:
        return False


class _FailingRoutePlanRepository:
    def __init__(self, db: Any) -> None:
        self.db = db

    async def create_plan(self, **kwargs: Any) -> Any:
        raise RuntimeError("persistence disabled in delivery-lock test")

    async def create_stops(self, *args: Any, **kwargs: Any) -> list:
        raise RuntimeError("persistence disabled in delivery-lock test")

    async def get_history(self, *args: Any, **kwargs: Any) -> list:
        return []

    async def update_status(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("persistence disabled in delivery-lock test")


@pytest.fixture
def no_key_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force delivery tests into deterministic offline/no-key mode."""

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("AI_API_BASE_URL", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AMAP_API_KEY", "")
    monkeypatch.setenv("ACTION_INTELLIGENCE_ENABLED", "false")

    from app.core.config import get_settings
    from app.core import poi_config

    get_settings.cache_clear()
    poi_config._poi_config = None

    async def _empty_candidates(*args: Any, **kwargs: Any) -> dict:
        return {}

    async def _blocked_external_call(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("external dependency must not be required")

    monkeypatch.setattr(
        "app.services.route_planner.candidate_retriever."
        "CandidateRetriever.retrieve_candidates",
        _empty_candidates,
    )
    monkeypatch.setattr(
        "app.ai.client.GeminiClient.generate_raw",
        _blocked_external_call,
    )
    monkeypatch.setattr(
        "app.services.poi_client.AmapClient.search_poi",
        _blocked_external_call,
    )
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _blocked_external_call,
    )
    monkeypatch.setattr(
        "app.repositories.route_plan_repo.RoutePlanRepository",
        _FailingRoutePlanRepository,
    )

    yield

    get_settings.cache_clear()
    poi_config._poi_config = None


@pytest_asyncio.fixture
async def delivery_client(
    monkeypatch: pytest.MonkeyPatch,
    no_key_no_network: None,
) -> AsyncClient:
    """API client with identity and DB dependencies isolated from real services."""

    from app.middleware import identity as identity_middleware

    async def _resolve_identity_context(db: Any, device_id: Any) -> SimpleNamespace:
        return SimpleNamespace(
            identity=SimpleNamespace(id=1),
            user_id=0,
            runtime_session=None,
        )

    async def _override_db() -> SimpleNamespace:
        yield SimpleNamespace(
            execute=AsyncMock(side_effect=RuntimeError("db disabled")),
            flush=AsyncMock(),
            commit=AsyncMock(),
            rollback=AsyncMock(),
            add=MagicMock(),
        )

    monkeypatch.setattr(
        identity_middleware,
        "resolve_identity_context",
        _resolve_identity_context,
    )
    monkeypatch.setattr(
        identity_middleware,
        "AsyncSessionLocal",
        lambda: _DummySessionContext(),
    )

    app.dependency_overrides[get_async_session] = _override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def amap_reality_client(
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncClient:
    """API client with mocked Amap reality data available."""

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("AI_API_BASE_URL", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AMAP_API_KEY", "test-amap-key")
    monkeypatch.setenv("ACTION_INTELLIGENCE_ENABLED", "false")

    from app.core.config import get_settings
    from app.core import poi_config
    from app.middleware import identity as identity_middleware
    from app.services.amap_route_client import RouteResult

    get_settings.cache_clear()
    poi_config._poi_config = None

    amap_pois = {
        "Manner Coffee": {
            "name": "Manner Coffee",
            "address": "Nanjing West Road",
            "latitude": 31.229,
            "longitude": 121.459,
            "place_type": "cafe",
            "poi_source_id": "amap-cafe-001",
        },
        "Jing'an Park": {
            "name": "Jing'an Park",
            "address": "Jing'an District",
            "latitude": 31.224,
            "longitude": 121.453,
            "place_type": "park",
            "poi_source_id": "amap-park-001",
        },
    }

    async def _search_poi(
        self: Any,
        city: str,
        category: str,
        lat: float,
        lng: float,
        radius: int = 3000,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        return [amap_pois[category]] if category in amap_pois else []

    async def _get_route(self: Any, *args: Any, **kwargs: Any) -> RouteResult:
        return RouteResult(distance_m=900, duration_s=720, estimated=False)

    async def _empty_candidates(*args: Any, **kwargs: Any) -> dict:
        return {}

    async def _resolve_identity_context(db: Any, device_id: Any) -> SimpleNamespace:
        return SimpleNamespace(
            identity=SimpleNamespace(id=1),
            user_id=0,
            runtime_session=None,
        )

    async def _override_db() -> SimpleNamespace:
        yield SimpleNamespace(
            execute=AsyncMock(side_effect=RuntimeError("db disabled")),
            flush=AsyncMock(),
            commit=AsyncMock(),
            rollback=AsyncMock(),
            add=MagicMock(),
        )

    monkeypatch.setattr(
        "app.services.poi_client.AmapClient.search_poi",
        _search_poi,
    )
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _get_route,
    )
    monkeypatch.setattr(
        "app.services.route_planner.candidate_retriever."
        "CandidateRetriever.retrieve_candidates",
        _empty_candidates,
    )
    monkeypatch.setattr(
        "app.repositories.route_plan_repo.RoutePlanRepository",
        _FailingRoutePlanRepository,
    )
    monkeypatch.setattr(
        identity_middleware,
        "resolve_identity_context",
        _resolve_identity_context,
    )
    monkeypatch.setattr(
        identity_middleware,
        "AsyncSessionLocal",
        lambda: _DummySessionContext(),
    )

    app.dependency_overrides[get_async_session] = _override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    poi_config._poi_config = None


async def _plan(delivery_client: AsyncClient) -> dict:
    response = await delivery_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "fatigue",
            "user_lat": 31.2304,
            "user_lng": 121.4737,
            "time_budget_minutes": 120,
            "user_text": "Need a quiet route with light walking and no queue.",
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440000"},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.e2e
async def test_plan_returns_local_route_with_explainability_under_no_key_no_network(
    delivery_client: AsyncClient,
) -> None:
    body = await _plan(delivery_client)

    assert body["generation_time_ms"] < 10000
    assert body["source"] == "local_fast_path"
    assert body["degraded"] is True
    assert "gemini:missing_api_key" in body["degraded_reasons"]
    assert "amap:missing_api_key" in body["degraded_reasons"]
    assert body["routes"]

    route = body["routes"][0]
    assert len(route["stops"]) >= 2
    assert route["total_distance_meters"] <= body["constraints_applied"][
        "max_walking_distance_meters"
    ]
    assert route["estimated_total_minutes"] <= body["constraints_applied"][
        "time_budget_minutes"
    ]
    assert route["why_this_route"]
    assert route["constraint_satisfaction"]["time"]["satisfied"] is True
    assert route["constraint_satisfaction"]["walking"]["satisfied"] is True
    assert route["tradeoffs"]


@pytest.mark.e2e
async def test_adjust_returns_valid_local_routes_under_no_key_no_network(
    delivery_client: AsyncClient,
) -> None:
    plan_body = await _plan(delivery_client)
    route_id = plan_body["routes"][0]["route_id"]

    response = await delivery_client.post(
        "/api/v1/routes/adjust",
        json={
            "route_id": route_id,
            "adjustment_type": "less_walking",
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440000"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["original_route_id"] == route_id
    assert body["adjustment_applied"] == "less_walking"
    assert body["routes"]
    assert body["routes"][0]["source"] == "local_fast_path"
    assert body["routes"][0]["why_this_route"]


@pytest.mark.e2e
async def test_replan_preserves_completed_stop_or_returns_graceful_partial_route(
    delivery_client: AsyncClient,
) -> None:
    plan_body = await _plan(delivery_client)
    original_route = plan_body["routes"][0]
    completed_id = str(original_route["stops"][0]["place_id"])

    response = await delivery_client.post(
        "/api/v1/routes/replan",
        json={
            "original_route_id": original_route["route_id"],
            "completed_poi_ids": [completed_id],
            "replan_reason": "time_delay",
            "user_lat": original_route["stops"][0]["latitude"],
            "user_lng": original_route["stops"][0]["longitude"],
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440000"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["replan_status"] in {"complete", "partial", "unchanged"}
    assert body["completed_stops_count"] >= 1
    assert body["route"]["stops"]
    assert str(body["route"]["stops"][0]["place_id"]) == completed_id


@pytest.mark.e2e
async def test_plan_prefers_amap_reality_route_for_submitted_store_names(
    amap_reality_client: AsyncClient,
) -> None:
    response = await amap_reality_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "fatigue",
            "user_lat": 31.2304,
            "user_lng": 121.4737,
            "time_budget_minutes": 120,
            "user_text": "Route through submitted stores.",
            "poi_names": ["Manner Coffee", "Jing'an Park"],
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440001"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    route = body["routes"][0]

    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"
    assert body["generation_time_ms"] < 10000
    assert body["dependency_status"]["amap_poi"] == "ok"
    assert body["dependency_status"]["amap_route"] == "ok"
    assert route["source"] == "amap_reality_first"
    assert route["reality_verified"] is True
    assert route["stops"][0]["place_name"] == "Manner Coffee"
    assert route["stops"][1]["place_name"] == "Jing'an Park"
    assert route["legs"][0]["distance_meters"] == 900
