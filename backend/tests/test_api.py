"""Unit tests for app/main.py and app/api/v1/sessions.py."""

import re
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.schemas.session import (
    AnalyzeResponse,
    EmotionAnalysisResponse,
    ScenarioResponse,
    RecommendationItemResponse,
)
from app.core.exceptions import (
    SessionNotFoundError,
    AIAnalysisError,
    GoNowException,
)
from app.middleware.identity import IdentityMiddleware


# ---------------------------------------------------------------------------
# Identity middleware bypass (shared across tests that hit /api/v1/*)
# ---------------------------------------------------------------------------

async def _mock_identity_dispatch(self, request, call_next):
    """Bypass identity resolution: inject dummy state directly."""
    request.state.user_id = 1
    request.state.device_id = "00000000-0000-0000-0000-000000000001"
    request.state.identity = MagicMock()
    request.state.runtime_session = None
    return await call_next(request)


@pytest.fixture(autouse=True)
def _auto_identity_bypass():
    """Automatically bypass IdentityMiddleware for all tests in this file."""
    with patch.object(IdentityMiddleware, "dispatch", _mock_identity_dispatch):
        yield


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

async def test_health_check(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

async def test_request_id_middleware_generates_id(client):
    resp = await client.get("/health")
    assert "X-Request-ID" in resp.headers
    assert len(resp.headers["X-Request-ID"]) == 36  # UUID


async def test_request_id_middleware_preserves_id(client):
    resp = await client.get("/health", headers={"X-Request-ID": "my-custom-id"})
    assert resp.headers["X-Request-ID"] == "my-custom-id"


async def test_response_time_header(client):
    resp = await client.get("/health")
    assert "X-Response-Time" in resp.headers
    assert re.match(r"\d+\.\d+ms", resp.headers["X-Response-Time"])


# ---------------------------------------------------------------------------
# Exception handler
# ---------------------------------------------------------------------------

@patch("app.api.v1.sessions.process_analyze_request", new_callable=AsyncMock)
async def test_gonow_exception_handler(mock_process, client):
    mock_process.side_effect = SessionNotFoundError("abc")
    resp = await client.post("/api/v1/sessions/analyze", json={"text": "hi"})
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"]["code"] == "SESSION_NOT_FOUND"
    assert "abc" in data["error"]["message"]


@patch("app.api.v1.sessions.process_analyze_request", new_callable=AsyncMock)
async def test_ai_analysis_error_handler(mock_process, client):
    mock_process.side_effect = AIAnalysisError()
    resp = await client.post("/api/v1/sessions/analyze", json={"text": "hi"})
    assert resp.status_code == 502
    data = resp.json()
    assert data["error"]["code"] == "AI_ANALYSIS_ERROR"


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

async def test_analyze_empty_text(client):
    resp = await client.post("/api/v1/sessions/analyze", json={"text": ""})
    assert resp.status_code == 422


async def test_analyze_missing_body(client):
    resp = await client.post("/api/v1/sessions/analyze", json={})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Success path
# ---------------------------------------------------------------------------

@patch("app.api.v1.sessions.process_analyze_request", new_callable=AsyncMock)
async def test_analyze_success(mock_process, client):
    mock_process.return_value = AnalyzeResponse(
        session_id="uuid-123",
        emotion_analysis=EmotionAnalysisResponse(
            primary_emotion="tired",
            intensity=7,
            confidence=0.85,
        ),
        scenario_reasoning=ScenarioResponse(
            scenario_type="tired_evening",
            strategy="emotional_comfort",
            time_context="evening",
            confidence=0.8,
        ),
        recommendations=[
            RecommendationItemResponse(
                title="去公园散步",
                description="在附近公园散步放松",
                reason="放松",
                location_name="中央公园",
                activity_type="walking",
                estimated_time="30min",
                motivation_message="出去走走吧",
                emotion_match_score=0.8,
                scenario_fit_score=0.9,
            )
        ],
        motivation_message="出去走走吧",
    )

    resp = await client.post("/api/v1/sessions/analyze", json={"text": "今天有点累"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "uuid-123"
    assert data["emotion_analysis"]["primary_emotion"] == "tired"
    assert data["motivation_message"] == "出去走走吧"


# ---------------------------------------------------------------------------
# Unexpected error
# ---------------------------------------------------------------------------

@patch("app.api.v1.sessions.process_analyze_request", new_callable=AsyncMock)
async def test_analyze_unexpected_error(mock_process, client):
    mock_process.side_effect = RuntimeError("boom")
    # Unhandled exceptions propagate through ASGITransport on some platforms
    try:
        resp = await client.post("/api/v1/sessions/analyze", json={"text": "hi"})
        assert resp.status_code == 500
    except RuntimeError:
        pass  # Expected on Windows ASGITransport

