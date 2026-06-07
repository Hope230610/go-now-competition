"""Tests for FeedbackAggregator."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.feedback_aggregator import compute_success_rates, MIN_DATA_POINTS


@pytest.mark.asyncio
async def test_compute_success_rates_empty_db(mock_db):
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    result = await compute_success_rates(mock_db, user_id=1)

    assert result["success_rate"] == 0.0
    assert result["place_type_success"] == {}


@pytest.mark.asyncio
async def test_compute_success_rates_returns_empty_on_error():
    """Test that compute_success_rates returns safe defaults on DB error."""
    mock_db = AsyncMock()
    mock_db.execute.side_effect = Exception("DB connection failed")

    result = await compute_success_rates(mock_db, user_id=1)

    assert result["success_rate"] == 0.0
    assert result["place_type_success"] == {}


@pytest.mark.asyncio
async def test_min_data_points_constant():
    assert MIN_DATA_POINTS == 10
