"""Tests for BehaviorEventRepository."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.repositories.behavior_event import BehaviorEventRepository
from app.models.behavior.behavior_event import UserBehaviorEvent


@pytest.fixture
def repo(mock_db):
    return BehaviorEventRepository(mock_db)


@pytest.mark.asyncio
async def test_create_event(repo, mock_db):
    mock_db.execute = AsyncMock()
    mock_db.execute.return_value = MagicMock()

    event = await repo.create_event(
        user_id=1,
        session_id=10,
        event_type="visit",
        place_id=42,
        device_id="ios-abc",
        event_data={"source": "recommendation"},
    )

    mock_db.add.assert_called_once()
    mock_db.flush.assert_called_once()
    assert event.user_id == 1
    assert event.event_type == "visit"
    assert event.place_id == 42


@pytest.mark.asyncio
async def test_create_event_minimal(repo, mock_db):
    mock_db.execute = AsyncMock()
    mock_db.execute.return_value = MagicMock()

    event = await repo.create_event(
        user_id=1,
        event_type="dismiss",
    )

    mock_db.add.assert_called_once()
    assert event.user_id == 1
    assert event.event_type == "dismiss"
    assert event.place_id is None
    assert event.device_id is None


@pytest.mark.asyncio
async def test_get_by_user_filters_by_type(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    events = await repo.get_by_user(1, event_type="visit")

    assert events == []
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_get_by_user_filters_by_date_range(repo, mock_db):
    from datetime import datetime, timezone

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    date_from = datetime(2026, 5, 1, tzinfo=timezone.utc)
    date_to = datetime(2026, 5, 23, tzinfo=timezone.utc)

    events = await repo.get_by_user(
        1, date_from=date_from, date_to=date_to, page=2
    )

    assert events == []
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_count_by_user(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar.return_value = 5
    mock_db.execute = AsyncMock(return_value=mock_result)

    count = await repo.count_by_user(1, event_type="save")

    assert count == 5
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_count_by_user_no_filter(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar.return_value = 10
    mock_db.execute = AsyncMock(return_value=mock_result)

    count = await repo.count_by_user(1)

    assert count == 10
