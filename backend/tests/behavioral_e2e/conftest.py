"""Shared fixtures for behavioral reality E2E tests.

Follows the same patterns as tests/e2e/conftest.py: real DB + mocked AI + identity bypass.
Adds behavioral-specific fixture factory and assertion helpers.
"""

import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import pool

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
# Gemini mock helpers (importable for individual test files)
# ---------------------------------------------------------------------------

def make_gemini_mock(raw_responses=None):
    """Create a mock GeminiClient with queued generate_raw responses."""
    from tests.e2e.conftest import MOCK_EMOTION, MOCK_RECOMMENDATION, MOCK_MOTIVATION
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.analyze_emotion_from_prompt = AsyncMock(return_value=MOCK_EMOTION)
    mock.generate_recommendation_from_prompt = AsyncMock(return_value=MOCK_RECOMMENDATION)
    mock.generate_motivation_from_prompt = AsyncMock(return_value=MOCK_MOTIVATION)

    if raw_responses is None:
        raw_responses = [
            __import__("json").dumps(MOCK_EMOTION),
            __import__("json").dumps(MOCK_RECOMMENDATION),
            __import__("json").dumps(MOCK_MOTIVATION),
        ]

    _call_count = {"n": 0}

    async def _fake_generate_raw(prompt: str) -> str:
        idx = min(_call_count["n"], len(raw_responses) - 1)
        _call_count["n"] += 1
        return raw_responses[idx]

    mock.generate_raw = _fake_generate_raw
    return mock


# ---------------------------------------------------------------------------
# DB fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def behavioral_engine():
    """Create a fresh DB engine, drop/create all tables, seed User(id=1)."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=pool.NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        test_user = User(id=1, nickname="behavioral_e2e_user", is_active=True)
        session.add(test_user)
        await session.commit()

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def behavioral_client(behavioral_engine):
    """AsyncClient with DB override and identity bypass for behavioral E2E tests."""
    session_factory = async_sessionmaker(
        behavioral_engine, class_=AsyncSession, expire_on_commit=False
    )
    session = session_factory()
    try:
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
            pass


@pytest_asyncio.fixture
async def behavioral_db(behavioral_engine):
    """Direct DB session for behavioral test assertions."""
    session_factory = async_sessionmaker(
        behavioral_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
