"""Tests for RecommendationFeedbackRepository."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.repositories.recommendation_feedback import RecommendationFeedbackRepository


@pytest.fixture
def repo(mock_db):
    return RecommendationFeedbackRepository(mock_db)


@pytest.mark.asyncio
async def test_create_feedback(repo, mock_db):
    mock_db.execute = AsyncMock()
    mock_db.execute.return_value = MagicMock()

    fb = await repo.create_feedback(
        user_id=1,
        session_id=10,
        recommendation_item_id=42,
        feedback_type="explicit",
        feedback_action="like",
        feedback_value=1.0,
    )

    mock_db.add.assert_called_once()
    mock_db.flush.assert_called_once()
    assert fb.user_id == 1
    assert fb.feedback_type == "explicit"
    assert fb.feedback_value == 1.0


@pytest.mark.asyncio
async def test_create_feedback_with_dwell(repo, mock_db):
    mock_db.execute = AsyncMock()
    mock_db.execute.return_value = MagicMock()

    fb = await repo.create_feedback(
        user_id=1,
        session_id=10,
        recommendation_item_id=42,
        feedback_type="implicit",
        feedback_action="dwell",
        feedback_value=0.75,
        dwell_seconds=45.0,
    )

    assert fb.dwell_seconds == 45.0
    assert fb.feedback_value == 0.75


@pytest.mark.asyncio
async def test_get_by_item(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    feedbacks = await repo.get_by_item(42)

    assert feedbacks == []
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_count_recent_by_item(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar.return_value = 2
    mock_db.execute = AsyncMock(return_value=mock_result)

    count = await repo.count_recent_by_item(1, 42, hours=24)

    assert count == 2


@pytest.mark.asyncio
async def test_aggregate_success_rate_no_data(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    result = await repo.aggregate_success_rate(1, "outdoor")

    assert result["success_rate"] == 0.0
    assert result["total_count"] == 0
