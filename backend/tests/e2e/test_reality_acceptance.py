"""Reality E2E Acceptance Suite.

Validates the core value proposition: real store names → real Amap POIs → real route times → executable plan.

Scenarios:
  E2E-01: City Roaming   — multi-POI linking with reality verification
  E2E-02: Constraint Conflict — solver eliminates high-crowd/high-cost POIs
  E2E-03: Reality Verify  — strict POI-only submission, no extra recommendations
  E2E-04: Fallback        — local_fast_path delivery under 10s without AMAP key
  E2E-05: Demo Showcase   — emotional after-work scenario, full reality chain
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db import get_async_session
from app.main import app


# ── Shenzhen Baoan Lingzhi mock POI database ──────────────────────────────
# All coordinates are real Shenzhen locations near 壹方城 (One City) / 欢乐港湾.

LINGZHI_METRO = {"lat": 22.5653, "lng": 113.9085}  # 灵芝地铁站

SHENZHEN_POIS: dict[str, dict] = {
    "M Stand（壹方城店）": {
        "name": "M Stand（壹方城店）",
        "address": "深圳市宝安区新安街道壹方城B1层",
        "latitude": 22.5618,
        "longitude": 113.9045,
        "place_type": "cafe",
        "poi_source_id": "amap-sz-mstand-001",
    },
    "西西弗书店（壹方城店）": {
        "name": "西西弗书店（壹方城店）",
        "address": "深圳市宝安区新安街道壹方城L3层",
        "latitude": 22.5620,
        "longitude": 113.9048,
        "place_type": "bookstore",
        "poi_source_id": "amap-sz-xixifuread-001",
    },
    "欢乐港湾滨海步道": {
        "name": "欢乐港湾滨海步道",
        "address": "深圳市宝安区海天路欢乐港湾",
        "latitude": 22.5540,
        "longitude": 113.8980,
        "place_type": "park",
        "poi_source_id": "amap-sz-happyharbour-001",
    },
    "太二酸菜鱼（壹方城店）": {
        "name": "太二酸菜鱼（壹方城店）",
        "address": "深圳市宝安区新安街道壹方城L4层",
        "latitude": 22.5619,
        "longitude": 113.9046,
        "place_type": "restaurant",
        "poi_source_id": "amap-sz-taier-001",
    },
    "费大厨辣椒炒肉（壹方城店）": {
        "name": "费大厨辣椒炒肉（壹方城店）",
        "address": "深圳市宝安区新安街道壹方城L5层",
        "latitude": 22.5621,
        "longitude": 113.9049,
        "place_type": "restaurant",
        "poi_source_id": "amap-sz-feichef-001",
    },
    "欢乐港湾": {
        "name": "欢乐港湾",
        "address": "深圳市宝安区海天路",
        "latitude": 22.5545,
        "longitude": 113.8985,
        "place_type": "scenic",
        "poi_source_id": "amap-sz-happyharbour-002",
    },
    "奈雪的茶（壹方城店）": {
        "name": "奈雪的茶（壹方城店）",
        "address": "深圳市宝安区新安街道壹方城B1层",
        "latitude": 22.5617,
        "longitude": 113.9044,
        "place_type": "tea",
        "poi_source_id": "amap-sz-naixue-001",
    },
    "欢乐港湾摩天轮": {
        "name": "欢乐港湾摩天轮",
        "address": "深圳市宝安区海天路欢乐港湾",
        "latitude": 22.5538,
        "longitude": 113.8978,
        "place_type": "scenic",
        "poi_source_id": "amap-sz-ferriswheel-001",
    },
}


# ── Shared fixture infrastructure ──────────────────────────────────────────

class _DummySessionContext:
    async def __aenter__(self) -> AsyncMock:
        return AsyncMock()

    async def __aexit__(self, *args: Any) -> bool:
        return False


class _FailingRoutePlanRepository:
    """Prevents real DB writes in mocked tests."""

    def __init__(self, db: Any) -> None:
        self.db = db

    async def create_plan(self, **kwargs: Any) -> Any:
        raise RuntimeError("persistence disabled in reality acceptance test")

    async def create_stops(self, *args: Any, **kwargs: Any) -> list:
        raise RuntimeError("persistence disabled in reality acceptance test")

    async def get_history(self, *args: Any, **kwargs: Any) -> list:
        return []

    async def update_status(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("persistence disabled in reality acceptance test")


def _make_search_poi(poi_db: dict[str, dict]):
    """Return a mock AmapClient.search_poi that resolves from the given POI database."""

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
        if category in poi_db:
            return [dict(poi_db[category])]
        # Partial match fallback (e.g. "M Stand" matches "M Stand（壹方城店）")
        for key, poi in poi_db.items():
            if category in key or key in category:
                return [dict(poi)]
        return []

    return _search_poi


def _make_verified_route(distance_m: int = 800, duration_s: int = 600):
    """Return a mock route with estimated=False (verified by Amap)."""
    from app.services.amap_route_client import RouteResult

    async def _get_route(self: Any, *args: Any, **kwargs: Any) -> RouteResult:
        return RouteResult(distance_m=distance_m, duration_s=duration_s, estimated=False)

    return _get_route


def _make_estimated_route(distance_m: int = 800, duration_s: int = 600):
    """Return a mock route with estimated=True (Haversine fallback)."""
    from app.services.amap_route_client import RouteResult

    async def _get_route(self: Any, *args: Any, **kwargs: Any) -> RouteResult:
        return RouteResult(distance_m=distance_m, duration_s=duration_s, estimated=True)

    return _get_route


def _setup_base_mocks(monkeypatch: pytest.MonkeyPatch, amap_key: str = "test-key"):
    """Apply common environment and mock settings for reality acceptance tests."""

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_API_KEY", "")
    monkeypatch.setenv("AI_API_BASE_URL", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("AMAP_API_KEY", amap_key)
    monkeypatch.setenv("ACTION_INTELLIGENCE_ENABLED", "false")

    from app.core.config import get_settings
    from app.core import poi_config

    get_settings.cache_clear()
    poi_config._poi_config = None

    async def _empty_candidates(*args: Any, **kwargs: Any) -> dict:
        return {}

    monkeypatch.setattr(
        "app.services.route_planner.candidate_retriever."
        "CandidateRetriever.retrieve_candidates",
        _empty_candidates,
    )
    monkeypatch.setattr(
        "app.repositories.route_plan_repo.RoutePlanRepository",
        _FailingRoutePlanRepository,
    )

    return get_settings, poi_config


def _teardown_base_mocks(get_settings, poi_config):
    get_settings.cache_clear()
    poi_config._poi_config = None


def _setup_identity_bypass(monkeypatch: pytest.MonkeyPatch):
    """Bypass identity middleware and DB dependency."""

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


@pytest_asyncio.fixture
async def reality_shenzhen_client(
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncClient:
    """API client with mocked Amap reality data for Shenzhen Baoan Lingzhi area.

    All POIs resolve to real coordinates; all route legs are verified (not estimated).
    """
    get_settings, poi_config = _setup_base_mocks(monkeypatch, amap_key="test-amap-key")

    monkeypatch.setattr(
        "app.services.poi_client.AmapClient.search_poi",
        _make_search_poi(SHENZHEN_POIS),
    )
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _make_verified_route(distance_m=800, duration_s=600),
    )

    _setup_identity_bypass(monkeypatch)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    _teardown_base_mocks(get_settings, poi_config)


@pytest_asyncio.fixture
async def fallback_client(monkeypatch: pytest.MonkeyPatch) -> AsyncClient:
    """API client with NO external dependencies — forces local_fast_path."""
    get_settings, poi_config = _setup_base_mocks(monkeypatch, amap_key="")

    async def _blocked_external_call(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("external dependency must not be required in fallback mode")

    monkeypatch.setattr(
        "app.services.poi_client.AmapClient.search_poi",
        _blocked_external_call,
    )
    monkeypatch.setattr(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        _blocked_external_call,
    )
    monkeypatch.setattr(
        "app.ai.client.GeminiClient.generate_raw",
        _blocked_external_call,
    )

    _setup_identity_bypass(monkeypatch)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    _teardown_base_mocks(get_settings, poi_config)


# ── E2E-01: City Roaming ──────────────────────────────────────────────────

@pytest.mark.reality_e2e
@pytest.mark.e2e
async def test_e2e01_city_roaming_multi_poi_linking(
    reality_shenzhen_client: AsyncClient,
) -> None:
    """Validate multi-POI linking: real store names → verified route with timeline.

    Scenario: Weekend relaxation with coffee + bookstore + seaside walk.
    """
    response = await reality_shenzhen_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "relaxed",
            "user_lat": LINGZHI_METRO["lat"],
            "user_lng": LINGZHI_METRO["lng"],
            "time_budget_minutes": 180,
            "user_text": "周末放松，不想赶时间。步行优先，不走回头路，至少包含咖啡和散步。",
            "poi_names": [
                "M Stand（壹方城店）",
                "西西弗书店（壹方城店）",
                "欢乐港湾滨海步道",
            ],
            "constraints": {
                "time_budget_minutes": 180,
                "max_walking_distance_meters": 5000,
                "queue_tolerance": "moderate",
                "pace": "slow",
            },
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440101"},
    )

    assert response.status_code == 200, response.text
    body = response.json()

    # -- Reality verification fields (top-level) --
    assert body["source"] == "amap_reality_first", f"Expected amap_reality_first, got {body['source']}"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"

    # -- Response structure --
    assert body["routes"], "Must return at least one route"
    assert body["generation_time_ms"] < 10000, "Must deliver under 10s"
    assert body["emotion_context"], "Must include emotion context"
    assert body["timeline"], "Must include executable timeline"

    # -- Route content --
    route = body["routes"][0]
    assert route["source"] == "amap_reality_first"
    assert route["reality_verified"] is True
    assert route["execution_level"] == "amap_verified"
    assert len(route["stops"]) == 3, f"Expected 3 stops, got {len(route['stops'])}"
    assert len(route["legs"]) == 2, f"Expected 2 legs, got {len(route['legs'])}"

    # -- Stop names match submitted POIs --
    stop_names = [s["place_name"] for s in route["stops"]]
    assert "M Stand（壹方城店）" in stop_names
    assert "西西弗书店（壹方城店）" in stop_names
    assert "欢乐港湾滨海步道" in stop_names

    # -- Each stop has real coordinates --
    for stop in route["stops"]:
        assert stop["latitude"] != 0.0
        assert stop["longitude"] != 0.0
        assert stop["stop_type"] == "real_store"

    # -- Legs have real distances --
    for leg in route["legs"]:
        assert leg["distance_meters"] > 0
        assert leg["estimated_walk_minutes"] > 0

    # -- Dependency status --
    assert body["dependency_status"]["amap_poi"] == "ok"
    assert body["dependency_status"]["amap_route"] == "ok"


# ── E2E-02: Constraint Conflict ───────────────────────────────────────────

@pytest.mark.reality_e2e
@pytest.mark.e2e
async def test_e2e02_constraint_conflict_low_budget_low_tolerance(
    reality_shenzhen_client: AsyncClient,
) -> None:
    """Validate constraint application: low budget + no-queue tolerance.

    System should return a route that respects constraints and include
    elimination data when candidates are filtered out.
    """
    response = await reality_shenzhen_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "neutral",
            "user_lat": LINGZHI_METRO["lat"],
            "user_lng": LINGZHI_METRO["lng"],
            "time_budget_minutes": 120,
            "user_text": "找地方吃饭和散步。不想排队，尽量步行。",
            "poi_names": [
                "太二酸菜鱼（壹方城店）",
                "费大厨辣椒炒肉（壹方城店）",
                "欢乐港湾",
            ],
            "constraints": {
                "time_budget_minutes": 120,
                "max_walking_distance_meters": 3000,
                "queue_tolerance": "none",
                "budget_level": "low",
                "pace": "normal",
            },
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440102"},
    )

    assert response.status_code == 200, response.text
    body = response.json()

    # -- Must deliver a route (even if some POIs are eliminated) --
    assert body["routes"], "Must return at least one route"
    assert body["generation_time_ms"] < 10000

    # -- Constraints were applied --
    constraints = body["constraints_applied"]
    assert constraints["queue_tolerance"] == "none"
    assert constraints["budget_level"] == "low"

    # -- Route respects time budget --
    route = body["routes"][0]
    assert route["estimated_total_minutes"] <= 120, (
        f"Route {route['estimated_total_minutes']}min exceeds 120min budget"
    )

    # -- At least one POI from the submission should appear --
    stop_names = [s["place_name"] for s in route["stops"]]
    submitted_set = {"太二酸菜鱼（壹方城店）", "费大厨辣椒炒肉（壹方城店）", "欢乐港湾"}
    assert any(name in submitted_set for name in stop_names), (
        f"Route stops {stop_names} contain none of the submitted POIs"
    )

    # -- Eliminated POIs are documented (if any were filtered) --
    if body.get("eliminated_pois"):
        for eliminated in body["eliminated_pois"]:
            assert eliminated["place_name"], "Eliminated POI must have a name"
            assert eliminated["reason"], "Eliminated POI must have a reason"
            assert eliminated["reason_category"], "Must have elimination category"

    # -- Reality verification --
    assert body["source"] in {"amap_reality_first", "amap_poi_estimated_route"}
    assert body["reality_verified"] is True


# ── E2E-03: Reality Verify ────────────────────────────────────────────────

@pytest.mark.reality_e2e
@pytest.mark.e2e
async def test_e2e03_strict_poi_only_submission(
    reality_shenzhen_client: AsyncClient,
) -> None:
    """Validate that submitted POIs are the ONLY stops — no extra recommendations.

    The user explicitly said "不要推荐额外地点", so the route must contain
    exactly the submitted POIs and nothing else.
    """
    submitted_pois = [
        "奈雪的茶（壹方城店）",
        "西西弗书店（壹方城店）",
        "欢乐港湾摩天轮",
    ]

    response = await reality_shenzhen_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "curious",
            "user_lat": LINGZHI_METRO["lat"],
            "user_lng": LINGZHI_METRO["lng"],
            "time_budget_minutes": 120,
            "user_text": "我只想去以下真实地点，不要推荐额外地点。",
            "poi_names": submitted_pois,
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440103"},
    )

    assert response.status_code == 200, response.text
    body = response.json()

    # -- Core reality verification --
    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"

    # -- Only submitted POIs appear --
    route = body["routes"][0]
    stop_names = [s["place_name"] for s in route["stops"]]
    assert len(stop_names) == 3, f"Expected 3 stops, got {len(stop_names)}: {stop_names}"

    for name in submitted_pois:
        assert name in stop_names, f"Submitted POI '{name}' missing from stops: {stop_names}"

    # -- No phantom/hallucinated locations --
    submitted_set = set(submitted_pois)
    for stop_name in stop_names:
        assert stop_name in submitted_set, (
            f"Unexpected stop '{stop_name}' not in submitted POIs — hallucination detected"
        )

    # -- Each stop has valid coordinates --
    for stop in route["stops"]:
        assert 22.0 < stop["latitude"] < 23.0, f"Latitude {stop['latitude']} outside Shenzhen"
        assert 113.0 < stop["longitude"] < 114.5, f"Longitude {stop['longitude']} outside Shenzhen"


# ── E2E-04: Fallback ──────────────────────────────────────────────────────

@pytest.mark.reality_e2e
@pytest.mark.e2e
async def test_e2e04_fallback_local_fast_path_under_10s(
    fallback_client: AsyncClient,
) -> None:
    """Validate local fast-path delivery when AMAP key is absent.

    Must return source=local_fast_path within 10 seconds.
    No external API calls should be made.
    """
    start = time.monotonic()

    response = await fallback_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "fatigue",
            "user_lat": LINGZHI_METRO["lat"],
            "user_lng": LINGZHI_METRO["lng"],
            "time_budget_minutes": 120,
            "user_text": "找个地方散步喝咖啡。",
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440104"},
    )

    elapsed_ms = int((time.monotonic() - start) * 1000)

    assert response.status_code == 200, response.text
    body = response.json()

    # -- Speed requirement --
    assert elapsed_ms < 10000, f"Fallback took {elapsed_ms}ms — must be under 10s"

    # -- Source is local --
    assert body["source"] == "local_fast_path", f"Expected local_fast_path, got {body['source']}"
    assert body["degraded"] is True

    # -- Degradation reasons document what's missing --
    degraded_reasons = body.get("degraded_reasons", [])
    has_amap_missing = any("amap" in r.lower() for r in degraded_reasons)
    assert has_amap_missing, f"Expected amap degradation reason, got {degraded_reasons}"

    # -- Still returns a usable route --
    assert body["routes"], "Fallback must still return routes"
    route = body["routes"][0]
    assert len(route["stops"]) >= 2, "Must have at least 2 stops"
    assert route["why_this_route"], "Must include explanation"

    # -- Route respects constraints --
    constraints = body["constraints_applied"]
    assert route["estimated_total_minutes"] <= constraints["time_budget_minutes"]


# ── E2E-05: Demo Showcase ─────────────────────────────────────────────────

@pytest.mark.reality_e2e
@pytest.mark.e2e
async def test_e2e05_demo_showcase_after_work_emotional(
    reality_shenzhen_client: AsyncClient,
) -> None:
    """Competition demo scenario: post-overtime emotional routing.

    This is the single best scenario for live competition demonstration.
    Validates: emotion context → real POI resolution → verified route →
    explainability → timeline → execution_level=amap_verified.
    """
    response = await reality_shenzhen_client.post(
        "/api/v1/routes/plan",
        json={
            "emotion": "fatigue",
            "user_lat": LINGZHI_METRO["lat"],
            "user_lng": LINGZHI_METRO["lng"],
            "time_budget_minutes": 120,
            "user_text": (
                "今天刚加完班。不想回家。"
                "想找个安静的地方坐一会。"
                "预算100元以内。不想打车。"
            ),
            "poi_names": [
                "M Stand（壹方城店）",
                "西西弗书店（壹方城店）",
                "欢乐港湾滨海步道",
            ],
            "constraints": {
                "time_budget_minutes": 120,
                "max_walking_distance_meters": 5000,
                "queue_tolerance": "low",
                "budget_level": "low",
                "pace": "slow",
            },
        },
        headers={"X-Device-ID": "550e8400-e29b-41d4-a716-446655440105"},
    )

    assert response.status_code == 200, response.text
    body = response.json()

    # ── Full reality chain verification ──

    # 1. Amap successfully resolved POIs
    assert body["source"] == "amap_reality_first"
    assert body["reality_verified"] is True
    assert body["execution_level"] == "amap_verified"
    assert body["dependency_status"]["amap_poi"] == "ok"
    assert body["dependency_status"]["amap_route"] == "ok"

    # 2. Route has real distances and times
    route = body["routes"][0]
    assert route["total_distance_meters"] > 0
    assert route["estimated_total_minutes"] > 0
    assert len(route["legs"]) >= 2

    for leg in route["legs"]:
        assert leg["distance_meters"] > 0, "Leg distance must be real"
        assert leg["estimated_walk_minutes"] > 0, "Leg walk time must be real"

    # 3. Route order is logical (all 3 POIs present)
    stop_names = [s["place_name"] for s in route["stops"]]
    assert len(stop_names) == 3
    expected_set = {"M Stand（壹方城店）", "西西弗书店（壹方城店）", "欢乐港湾滨海步道"}
    assert set(stop_names) == expected_set, f"Unexpected stops: {stop_names}"

    # 4. Explainability present
    assert route.get("why_this_route"), "Must explain why this route was chosen"
    assert route.get("route_score"), "Must include route scoring"

    score = route["route_score"]
    assert score["final_score"] > 0, "Score must be positive"
    assert score["breakdown"], "Must include score breakdown"
    assert score["explanation"], "Must include human-readable explanation"

    # 5. Emotion context reflects the input
    emotion_ctx = body["emotion_context"]
    assert emotion_ctx, "Must include emotion-to-need mapping"

    # 6. Recovery goal present
    assert body.get("recovery_goal"), "Must include recovery goal"
    assert body.get("recovery_goal_label"), "Must include recovery goal label (Chinese)"

    # 7. Timeline is executable
    timeline = body.get("timeline")
    assert timeline, "Must include executable timeline"
    assert len(timeline) >= 2, f"Timeline should have >=2 entries, got {len(timeline)}"

    # 8. Performance
    assert body["generation_time_ms"] < 10000, (
        f"Generation took {body['generation_time_ms']}ms — must be under 10s"
    )

    # 9. Constraints respected
    assert route["estimated_total_minutes"] <= 120
