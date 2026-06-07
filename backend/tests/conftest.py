"""Shared test fixtures for Go Now backend tests."""

import asyncio
import os
import sys

# Fix asyncpg event loop issue on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import pool

from app.main import app
from app.db import get_async_session
from app.models.base import Base

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test",
)


# ---------------------------------------------------------------------------
# Shared mock data
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_emotion_analysis():
    return {
        "primary_emotion": "tired",
        "primary_emotion_label": "疲惫",
        "secondary_emotion": "lonely",
        "secondary_emotion_label": "孤独",
        "intensity": 0.7,
        "valence": -0.3,
        "arousal": 0.2,
        "confidence": 0.85,
        "analysis_result": {"_schema_version": "1.0"},
        "potential_needs": {"items": ["rest", "company"], "reasoning": "..."},
        "latency_ms": 1200,
        "model_version": "gemini-2.0-flash",
    }


@pytest.fixture
def sample_scenario():
    return {
        "scenario_type": "tired_evening",
        "scenario_context": {
            "time_of_day": "evening",
            "day_of_week": "thursday",
            "is_weekend": False,
            "primary_emotion": "tired",
            "emotion_intensity": 0.7,
        },
        "recommendation_strategy": "emotional_comfort",
        "strategy_reasoning": "用户在晚间表达疲惫",
        "context_confidence": 0.7,
    }


@pytest.fixture
def sample_recommendation():
    return {
        "strategy_used": "emotional_comfort",
        "items": [
            {
                "ranking_position": 1,
                "place_name": "一家安静的咖啡馆",
                "place_type": "cafe",
                "reason": "安静的环境适合放松",
                "emotion_match_score": 0.8,
                "scenario_fit_score": 0.9,
                "confidence": 0.85,
            }
        ],
        "motivation_message": "累了就别回家了，找个地方坐坐。",
        "style": "gentle",
        "latency_ms": 2000,
        "model_version": "gemini-2.0-flash",
    }


@pytest.fixture
def sample_motivation():
    return {
        "message_text": "累了就别回家了，找个地方坐坐。",
        "style": "gentle",
        "latency_ms": 800,
        "model_version": "gemini-2.0-flash",
    }


# ---------------------------------------------------------------------------
# Mock DB session (for unit tests)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_db():
    session = AsyncMock(spec=AsyncSession)
    session.flush = AsyncMock()
    session.add = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


# ---------------------------------------------------------------------------
# Real DB engine and session (for integration / E2E tests)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL, echo=False, poolclass=pool.NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    async_session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session_factory() as session:
        yield session
        try:
            await session.rollback()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# HTTP client fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def client_with_db():
    engine = create_async_engine(
        TEST_DATABASE_URL, echo=False, poolclass=pool.NullPool,
    )
    async_session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session_factory() as session:
        async def override_get_db():
            yield session

        app.dependency_overrides[get_async_session] = override_get_db
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
        app.dependency_overrides.clear()
    await engine.dispose()
