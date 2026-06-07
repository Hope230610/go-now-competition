"""Reality-first acceptance suite for competition route delivery."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db import get_async_session
from app.main import app


DEVICE_ID = "550e8400-e29b-41d4-a716-446655440111"


class _DummySessionContext:
    async def __aenter__(self) -> AsyncMock:
        return AsyncMock()

    async def __aexit__(self, *args: Any) -> bool:
        return False


class _FailingRoutePlanRepository:
    def __init__(self, db: Any) -> None:
        self.db = db

    async def create_plan(self, **kwargs: Any) -> Any:
        raise RuntimeError("persistence disabled in acceptance test")

    async def create_stops(self, *args: Any, **kwargs: Any) -> list:
        raise RuntimeError("persistence disabled in acceptance test")

    async def get_history(self, *args: Any, **kwargs: Any) -> list:
        return []

    async def update_status(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("persistence disabled in acceptance test")


SHENZHEN_POIS: dict[str, dict[str, Any]] = {
    "M Stand（壹方城店）": {
        "name": "M Stand（壹方城店）",
        "address": "深圳宝安壹方城",
        "latitude": 22.5546,
        "longitude": 113.8876,
        "place_type": "cafe",
        "poi_source_id": "sz-mstand-001",
        "wait_risk": 0.25,
        "price_level": 2,
    },
    "西西弗书店（壹方城店）": {
        "name": "西西弗书店（壹方城店）",
        "address": "深圳宝安壹方城",
        "latitude": 22.5549,
        "longitude": 113.8881,
        "place_type": "bookstore",
        "poi_source_id": "sz-sisyphe-001",
        "wait_risk": 0.15,
        "price_level": 1,
    },
    "欢乐港湾滨海步道": {
        "name": "欢乐港湾滨海步道",
        "address": "深圳宝安欢乐港湾",
        "latitude": 22.5488,
        "longitude": 113.8833,
        "place_type": "walk",
        "poi_source_id": "sz-ohbay-walk-001",
        "wait_risk": 0.2,
        "price_level": 1,
    },
    "太二酸菜鱼（壹方城店）": {
        "name": "太二酸菜鱼（壹方城店）",
        "address": "深圳宝安壹方城",
        "latitude": 22.5552,
        "longitude": 113.8879,
        "place_type": "restaurant",
        "poi_source_id": "sz-taier-001",
        "wait_risk": 0.9,
        "price_level": 3,
    },
    "费大厨辣椒炒肉（壹方城店）": {
        "name": "费大厨辣椒炒肉（壹方城店）",
        "address": "深圳宝安壹方城",
        "latitude": 22.5555,
        "longitude": 113.8882,
        "place_type": "restaurant",
        "poi_source_id": "sz-feidachu-001",
        "wait_risk": 0.35,
        "price_level": 2,
    },
    "欢乐港湾": {
        "name": "欢乐港湾",
        "address": "深圳宝安欢乐港湾",
        "latitude": 22.5485,
        "longitude": 113.883,
        "place_type": "park",
        "poi_source_id": "sz-ohbay-001",
        "wait_risk": 0.2,
        "price_level": 1,
    },
    "奈雪的茶（壹方城店）": {
        "name": "奈雪的茶（壹方城店）",
        "address": "深圳宝安壹方城",
        "latitude": 22.5547,
        "longitude": 113.8878,
        "place_type": "tea",
        "poi_source_id": "sz-nayuki-001",
        "wait_risk": 0.3,
        "price_level": 2,
    },
    "欢乐港湾摩天轮": {
        "name": "欢乐港湾摩天轮",
        "address": "深圳宝安欢乐港湾",
        "latitude": 22.5479,
        "longitude": 113.8823,
        "place_type": "landmark",
        "poi_source_id": "sz-ohbay-wheel-001",
        "wait_risk": 0.25,
        "price_level": 2,
    },
}


def _reset_settings() -> None:
    from app.core.config import get_settings
    from app.core import poi_config

    get_settings.cache_clear()
    poi_config._poi_config = None


def _install_common_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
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

    async def _empty_candidates(*args: Any, **kwargs: Any) -> dict:
        return {}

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
    monkeypatch.setattr(
        "app.repositories.route_plan_repo.RoutePlanRepository",
        _FailingRoutePlanRepository,
    )
    monkeypatch.setattr(
        "app.services.route_planner.candidate_retriever."
        "CandidateRetriever.retrieve_candidates",
        _empty_candidates,
    )
    app.dependency_overrides[get_async_session] = _override_db


@pytest_asyncio.fixture
async def reality_client(monkeypatch: pytest.MonkeyPatch) -> AsyncClient:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("AI_API_BASE_URL", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AMAP_API_KEY", "test-amap-key")
    monkeypatch.setenv("ACTION_INTELLIGENCE_ENABLED", "false")
    _reset_settings()
    _install_common_overrides(monkeypatch)

    from app.services.amap_route_client import RouteResult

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
        return [dict(SHENZHEN_POIS[category])] if category in SHENZHEN_POIS else []

    async def _get_route(self: Any, *args: Any, **kwargs: Any) -> RouteResult:
        return RouteResult(distance_m=700, duration_s=540, estimated=False)

    monkeypatch.setattr("app.services.poi_client.AmapClient.search_poi", _search_poi)
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _get_route,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    _reset_settings()


@pytest_asyncio.fixture
async def fallback_client(monkeypatch: pytest.MonkeyPatch) -> AsyncClient:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("AI_API_BASE_URL", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AMAP_API_KEY", "")
    monkeypatch.setenv("ACTION_INTELLIGENCE_ENABLED", "false")
    _reset_settings()
    _install_common_overrides(monkeypatch)

    async def _blocked_external(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("external dependency should not be required")

    monkeypatch.setattr("app.ai.client.GeminiClient.generate_raw", _blocked_external)
    monkeypatch.setattr("app.services.poi_client.AmapClient.search_poi", _blocked_external)
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _blocked_external,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    _reset_settings()


async def _post_plan(client: AsyncClient, payload: dict) -> dict:
    response = await client.post(
        "/api/v1/routes/plan",
        json=payload,
        headers={"X-Device-ID": DEVICE_ID},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.e2e
async def test_e2e_01_city_walk_multi_poi_reality_first(
    reality_client: AsyncClient,
) -> None:
    body = await _post_plan(reality_client, {
        "emotion": "stress",
        "user_lat": 22.575,
        "user_lng": 113.899,
        "time_budget_minutes": 180,
        "user_text": "周末放松，不想赶时间，至少包含咖啡和散步。",
        "poi_names": ["M Stand（壹方城店）", "西西弗书店（壹方城店）", "欢乐港湾滨海步道"],
        "constraints": {
            "time_budget_minutes": 180,
            "max_walking_distance_meters": 5000,
            "queue_tolerance": "low",
            "food_preference": "any",
            "pace": "slow",
            "budget_level": "medium",
        },
    })

    route = body["routes"][0]
    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"
    assert len(route["stops"]) == 3
    assert len({stop["place_id"] for stop in route["stops"]}) == 3
    assert route["legs"][0]["from_place_id"] == 0
    assert route["stops"][0]["estimated_arrival_minutes"] > 0
    assert body["timeline"][0]["travel_from_previous"] is not None
    assert all(leg["distance_meters"] > 0 for leg in route["legs"])
    assert route["estimated_total_minutes"] <= 180


@pytest.mark.e2e
async def test_e2e_02_constraint_conflict_eliminates_high_wait_store(
    reality_client: AsyncClient,
) -> None:
    body = await _post_plan(reality_client, {
        "emotion": "fatigue",
        "user_lat": 22.575,
        "user_lng": 113.899,
        "time_budget_minutes": 120,
        "user_text": "找地方吃饭和散步，不想排队，预算100元以内。",
        "poi_names": ["太二酸菜鱼（壹方城店）", "费大厨辣椒炒肉（壹方城店）", "欢乐港湾"],
        "constraints": {
            "time_budget_minutes": 120,
            "max_walking_distance_meters": 5000,
            "queue_tolerance": "none",
            "food_preference": "good",
            "pace": "normal",
            "budget_level": "low",
        },
    })

    stop_names = [stop["place_name"] for stop in body["routes"][0]["stops"]]
    eliminated_names = [poi["place_name"] for poi in body["eliminated_pois"]]

    assert body["source"] == "amap_reality_first"
    assert "太二酸菜鱼（壹方城店）" not in stop_names
    assert "费大厨辣椒炒肉（壹方城店）" in stop_names
    assert "欢乐港湾" in stop_names
    assert "太二酸菜鱼（壹方城店）" in eliminated_names


@pytest.mark.e2e
async def test_e2e_03_reality_verify_no_extra_places(
    reality_client: AsyncClient,
) -> None:
    requested = ["奈雪的茶（壹方城店）", "西西弗书店（壹方城店）", "欢乐港湾摩天轮"]
    body = await _post_plan(reality_client, {
        "emotion": "peaceful",
        "user_lat": 22.575,
        "user_lng": 113.899,
        "time_budget_minutes": 150,
        "user_text": "我只想去以下真实地点，不要推荐额外地点。",
        "poi_names": requested,
    })

    returned = [stop["place_name"] for stop in body["routes"][0]["stops"]]
    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert returned == requested


@pytest.mark.e2e
async def test_e2e_04_fallback_without_amap_key_under_10s(
    fallback_client: AsyncClient,
) -> None:
    body = await _post_plan(fallback_client, {
        "emotion": "fatigue",
        "user_lat": 22.575,
        "user_lng": 113.899,
        "time_budget_minutes": 120,
        "user_text": "深圳宝安灵芝，找个地方散步喝咖啡。",
    })

    assert body["source"] == "local_fast_path"
    assert body["reality_verified"] is False
    assert body["execution_level"] == "local_estimated"
    assert body["generation_time_ms"] < 10000
    assert body["routes"]


@pytest.mark.e2e
async def test_e2e_05_demo_showcase_reality_chain(
    reality_client: AsyncClient,
) -> None:
    body = await _post_plan(reality_client, {
        "emotion": "fatigue",
        "user_lat": 22.575,
        "user_lng": 113.899,
        "time_budget_minutes": 180,
        "user_text": "今天刚加完班，不想回家，想找个安静的地方坐一会，预算100元以内，不想打车。",
        "poi_names": ["M Stand（壹方城店）", "西西弗书店（壹方城店）", "欢乐港湾滨海步道"],
        "constraints": {
            "time_budget_minutes": 180,
            "max_walking_distance_meters": 5000,
            "queue_tolerance": "low",
            "food_preference": "any",
            "pace": "slow",
            "budget_level": "low",
        },
    })

    route = body["routes"][0]
    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"
    assert route["why_this_route"]
    assert route["constraint_satisfaction"]["time"]["satisfied"] is True
    assert route["constraint_satisfaction"]["walking"]["satisfied"] is True
    assert body["timeline"]
    assert all(leg["estimated_walk_minutes"] > 0 for leg in route["legs"])
