"""Tests for RoutePlanRepository — create plan, create stops, update status, get history."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.route_plan_repo import RoutePlanRepository


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_db():
    session = AsyncMock(spec=AsyncSession)
    session.flush = AsyncMock()
    session.add = MagicMock()
    session.execute = AsyncMock()
    return session


@pytest.fixture
def repo(mock_db):
    return RoutePlanRepository(mock_db)


# Helpers to build fake ORM objects

def _fake_plan(**overrides):
    plan = MagicMock()
    plan.id = overrides.get("id", 1)
    plan.public_id = overrides.get("public_id", "pub-001")
    plan.user_session_id = overrides.get("user_session_id", "session-abc")
    plan.emotion_state = overrides.get("emotion_state", {"primary": "tired"})
    plan.constraint_json = overrides.get("constraint_json", {"time_budget_minutes": 120})
    plan.tradeoff_labels_json = overrides.get("tradeoff_labels_json", None)
    plan.status = overrides.get("status", "active")
    plan.stops = overrides.get("stops", [])
    plan.created_at = overrides.get("created_at", MagicMock())
    return plan


def _fake_stop(**overrides):
    stop = MagicMock()
    stop.id = overrides.get("id", 10)
    stop.route_plan_id = overrides.get("route_plan_id", 1)
    stop.poi_id = overrides.get("poi_id", "poi-001")
    stop.stop_order = overrides.get("stop_order", 0)
    stop.dwell_minutes = overrides.get("dwell_minutes", 30)
    stop.is_completed = overrides.get("is_completed", False)
    return stop


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_create_plan(repo, mock_db):
    """create_plan should add a RoutePlan with correct fields and flush."""
    result = await repo.create_plan(
        user_session_id="session-1",
        emotion_state={"primary": "tired"},
        constraint_json={"time_budget_minutes": 90},
        tradeoff_labels_json={"labels": []},
    )

    mock_db.add.assert_called_once()
    mock_db.flush.assert_awaited()

    added_plan = mock_db.add.call_args[0][0]
    assert added_plan.user_session_id == "session-1"
    assert added_plan.emotion_state == {"primary": "tired"}
    assert added_plan.constraint_json == {"time_budget_minutes": 90}
    assert added_plan.status == "active"


async def test_create_stops(repo, mock_db):
    """create_stops should add one RouteStop per stop dict and flush."""
    stops_data = [
        {"poi_id": "poi-a", "stop_order": 0, "dwell_minutes": 30},
        {"poi_id": "poi-b", "stop_order": 1, "dwell_minutes": 45, "transport_mode": "walking"},
    ]

    result = await repo.create_stops(route_plan_id=1, stops=stops_data)

    assert mock_db.add.call_count == 2
    mock_db.flush.assert_awaited()

    # Verify first stop was created with correct fields
    first_added = mock_db.add.call_args_list[0][0][0]
    assert first_added.route_plan_id == 1
    assert first_added.poi_id == "poi-a"
    assert first_added.stop_order == 0
    assert first_added.dwell_minutes == 30


async def test_update_status(repo, mock_db):
    """update_status should execute an update statement and flush."""
    await repo.update_status(route_plan_id=1, status="completed")

    mock_db.execute.assert_awaited()
    mock_db.flush.assert_awaited()

    # Verify the SQL statement was passed (an Update object)
    stmt = mock_db.execute.call_args[0][0]
    stmt_str = str(stmt)
    # Parameterized query uses :status placeholder; verify the structure
    assert "route_plans" in stmt_str
    assert "status" in stmt_str


async def test_get_history(repo, mock_db):
    """get_history should execute a select and return scalar results."""
    fake_plans = [_fake_plan(id=i) for i in range(3)]
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = fake_plans
    mock_db.execute.return_value = mock_result

    plans = await repo.get_history(user_session_id="session-abc", limit=5)

    mock_db.execute.assert_awaited()
    assert len(plans) == 3
