"""Shared fixtures for E2E tests — real DB + mocked AI + identity bypass."""

import json
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import pool, select

from app.main import app
from app.db import get_async_session
from app.middleware.identity import IdentityMiddleware
from app.models.base import Base
from app.models.user.user import User

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test"


async def _mock_identity_dispatch(self, request, call_next):
    """Bypass identity resolution: inject dummy state directly."""
    request.state.user_id = 1
    request.state.device_id = "00000000-0000-0000-0000-000000000001"
    request.state.identity = MagicMock()
    request.state.runtime_session = None
    return await call_next(request)


# ---------------------------------------------------------------------------
# Gemini mock data
# ---------------------------------------------------------------------------

MOCK_EMOTION = {
    "primary_emotion": "fatigue",
    "intensity": 6,
    "confidence": 0.82,
    "raw_labels_matched": ["累", "疲惫"],
}

MOCK_RECOMMENDATION = {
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

MOCK_MOTIVATION = {
    "message": "如果你愿意的话，出去走走也许不错。不急，随你心情。",
}

MOCK_RECOMMENDATION_SINGLE = {
    "items": [
        {
            "title": "咖啡厅坐坐",
            "description": "找一个安静的角落",
            "reason": "需要安静空间",
            "location_name": "咖啡厅",
            "activity_type": "咖啡",
            "estimated_time": "1小时",
            "motivation_message": "先坐下喝杯咖啡",
        },
    ],
}


def _make_gemini_mock(raw_responses=None):
    """Create a mock GeminiClient with queued generate_raw responses."""
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.analyze_emotion_from_prompt = AsyncMock(return_value=MOCK_EMOTION)
    mock.generate_recommendation_from_prompt = AsyncMock(return_value=MOCK_RECOMMENDATION)
    mock.generate_motivation_from_prompt = AsyncMock(return_value=MOCK_MOTIVATION)

    if raw_responses is None:
        raw_responses = [
            json.dumps(MOCK_EMOTION),
            json.dumps(MOCK_RECOMMENDATION),
            json.dumps(MOCK_MOTIVATION),
        ]

    _call_count = {"n": 0}

    async def _fake_generate_raw(prompt: str) -> str:
        idx = min(_call_count["n"], len(raw_responses) - 1)
        _call_count["n"] += 1
        return raw_responses[idx]

    mock.generate_raw = _fake_generate_raw
    return mock


def _make_crisis_gemini_mock():
    """Mock that returns a crisis/safety response instead of normal pipeline."""
    crisis_response = {
        "primary_emotion": "despair",
        "intensity": 10,
        "confidence": 0.99,
        "raw_labels_matched": ["绝望"],
    }
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.generate_raw = AsyncMock(return_value=json.dumps(crisis_response))
    return mock


def _make_degraded_gemini_mock():
    """Mock that returns non-schema text to trigger degradation."""
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"

    async def _bad_generate_raw(prompt: str) -> str:
        return "This is not valid JSON at all, just plain text garbage"

    mock.generate_raw = _bad_generate_raw
    return mock


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def e2e_engine():
    """Create a fresh DB engine, drop/create all tables, seed User(id=1)."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=pool.NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        test_user = User(id=1, nickname="e2e_test_user", is_active=True)
        session.add(test_user)
        await session.commit()

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture
async def e2e_client(e2e_engine):
    """AsyncClient with DB override and identity bypass.

    Uses an async generator that auto-commits on success (matching the real
    get_async_session behavior) so that e2e_db can see persisted data.
    """
    session_factory = async_sessionmaker(
        e2e_engine, class_=AsyncSession, expire_on_commit=False
    )
    session = session_factory()

    async def _override():
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

    try:
        app.dependency_overrides[get_async_session] = _override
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
            pass


@pytest_asyncio.fixture
async def e2e_db(e2e_engine):
    """Direct DB session for assertions."""
    session_factory = async_sessionmaker(
        e2e_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def e2e_session_with_identity(e2e_engine):
    """Both a DB session and an HTTP client sharing the same DB, with identity bypass."""
    session_factory = async_sessionmaker(
        e2e_engine, class_=AsyncSession, expire_on_commit=False
    )
    session = session_factory()

    async def _override():
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

    try:
        app.dependency_overrides[get_async_session] = _override
        with patch.object(IdentityMiddleware, "dispatch", _mock_identity_dispatch):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as ac:
                yield ac, session
        app.dependency_overrides.clear()
    finally:
        try:
            await session.rollback()
        except Exception:
            pass
        try:
            await session.close()
        except RuntimeError:
            pass
