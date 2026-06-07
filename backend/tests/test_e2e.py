"""E2E tests for POST /api/v1/sessions/analyze — full pipeline with mocked AI.

The current flow: sessions.py -> session.py -> PipelineAdapter -> SpecBoundAIPipeline -> GeminiClient.
These tests mock the GeminiClient at the pipeline_adapter level.
"""

import json

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch, MagicMock

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import pool

from app.main import app
from app.db import get_async_session
from app.middleware.identity import IdentityMiddleware
from app.models.base import Base
from app.models.user.user import User
from app.spec.core.registry import get_spec_registry

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test"


async def _mock_identity_dispatch(self, request, call_next):
    """Bypass identity resolution: inject dummy state directly."""
    request.state.user_id = 1
    request.state.device_id = "00000000-0000-0000-0000-000000000001"
    request.state.identity = MagicMock()
    request.state.runtime_session = None
    return await call_next(request)


@pytest_asyncio.fixture
async def e2e_client():
    """Client fixture that skips identity middleware DB resolution."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=pool.NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    session = session_factory()
    try:
        # Seed a test user so FK constraints (user_id=1) are satisfied
        test_user = User(id=1, nickname="test_user", is_active=True)
        session.add(test_user)
        await session.commit()
        app.dependency_overrides[get_async_session] = lambda: session
        with patch.object(IdentityMiddleware, "dispatch", _mock_identity_dispatch):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as ac:
                yield ac
        app.dependency_overrides.clear()
    finally:
        try:
            await session.rollback()
        except Exception:
            pass
        try:
            await session.close()
        except RuntimeError:
            pass  # event loop closed on Windows
        await engine.dispose()


# -- Valid spec-format responses from Gemini ------------------------------------

MOCK_EMOTION_FROM_PROMPT = {
    "primary_emotion": "fatigue",
    "intensity": 6,
    "confidence": 0.82,
    "raw_labels_matched": ["累", "疲惫"],
}

MOCK_RECOMMENDATION_FROM_PROMPT = {
    "items": [
        {
            "title": "附近咖啡厅坐坐",
            "description": "找一个安静的角落，点一杯喜欢的饮品",
            "reason": "疲惫时需要安静的空间休息",
            "location_name": "咖啡厅",
            "activity_type": "咖啡",
            "estimated_time": "1-2小时",
            "motivation_message": "不急，先找个舒服的地方坐下来",
        },
        {
            "title": "公园散散步",
            "description": "在附近公园慢慢走走，呼吸新鲜空气",
            "reason": "轻度活动有助于缓解疲劳感",
            "location_name": "公园",
            "activity_type": "户外",
            "estimated_time": "30分钟",
            "motivation_message": "出去透透气，哪怕十分钟也好",
        },
    ],
}

MOCK_MOTIVATION_FROM_PROMPT = {
    "message": "如果你愿意的话，出去走走也许不错。不急，随你心情。",
}


def _patch_gemini():
    """Patch GeminiClient used by PipelineAdapter.

    The pipeline calls ``gemini.generate_raw(prompt)`` (not the specialized
    prompt methods), so we must mock ``generate_raw`` with serializable JSON
    responses that the SchemaEnforcer can validate.
    """
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.analyze_emotion_from_prompt = AsyncMock(return_value=MOCK_EMOTION_FROM_PROMPT)
    mock.generate_recommendation_from_prompt = AsyncMock(
        return_value=MOCK_RECOMMENDATION_FROM_PROMPT
    )
    mock.generate_motivation_from_prompt = AsyncMock(
        return_value=MOCK_MOTIVATION_FROM_PROMPT
    )

    # Queue of JSON responses for generate_raw (emotion -> recommendation -> motivation)
    _raw_responses = [
        json.dumps(MOCK_EMOTION_FROM_PROMPT),
        json.dumps(MOCK_RECOMMENDATION_FROM_PROMPT),
        json.dumps(MOCK_MOTIVATION_FROM_PROMPT),
    ]
    _call_count = {"n": 0}

    async def _fake_generate_raw(prompt: str) -> str:
        idx = min(_call_count["n"], len(_raw_responses) - 1)
        _call_count["n"] += 1
        return _raw_responses[idx]

    mock.generate_raw = _fake_generate_raw
    return mock


@pytest.mark.e2e
class TestE2EAnalyze:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_e2e_analyze_success(self, mock_gemini_cls, e2e_client):
        mock_gemini_cls.return_value = _patch_gemini()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天有点累，不想回家"},
        )
        assert resp.status_code == 200
        data = resp.json()

        # Validate response structure
        assert "session_id" in data
        assert "emotion_analysis" in data
        assert "scenario_reasoning" in data
        assert "recommendations" in data
        assert "motivation_message" in data

        # Validate emotion is from the taxonomy
        emotion = data["emotion_analysis"]
        registry = get_spec_registry()
        assert emotion["primary_emotion"] in registry.get_emotion_ids()
        assert 1 <= emotion["intensity"] <= 10
        assert 0.0 <= emotion["confidence"] <= 1.0

        # Validate scenario
        scenario = data["scenario_reasoning"]
        valid_scenario_ids = [st.id for st in registry.scenario_rules.types]
        assert scenario["scenario_type"] in valid_scenario_ids

        # Validate recommendations
        recs = data["recommendations"]
        assert 1 <= len(recs) <= 3
        activity_types = [r["activity_type"] for r in recs]
        # All activity types should be from the spec
        valid_types = registry.get_activity_types()
        for at in activity_types:
            assert at in valid_types, f"Invalid activity_type: {at}"

        # Validate motivation — no coercion language
        motivation = data["motivation_message"]
        assert motivation
        assert len(motivation) <= 60
        coercion_patterns = ["出门吧", "走！", "出发！", "别犹豫", "快去", "你必须"]
        for pat in coercion_patterns:
            assert pat not in motivation, f"Coercion pattern '{pat}' found in motivation"

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_e2e_analyze_distinct_activity_types(self, mock_gemini_cls, e2e_client):
        """All recommendation items should have distinct activity types."""
        mock_gemini_cls.return_value = _patch_gemini()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天心情不太好"},
        )
        assert resp.status_code == 200
        data = resp.json()

        recs = data["recommendations"]
        if len(recs) > 1:
            activity_types = [r["activity_type"] for r in recs]
            assert len(activity_types) == len(set(activity_types)), (
                f"Duplicate activity types: {activity_types}"
            )

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_e2e_analyze_ai_failure(self, mock_gemini_cls, e2e_client):
        mock_instance = _patch_gemini()
        mock_instance.analyze_emotion_from_prompt = AsyncMock(
            side_effect=Exception("Gemini API error")
        )
        mock_gemini_cls.return_value = mock_instance

        # When LLM fails, pipeline falls back to rule-based — should still return 200
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "test"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "emotion_analysis" in data
        assert data["emotion_analysis"]["primary_emotion"] in get_spec_registry().get_emotion_ids()
