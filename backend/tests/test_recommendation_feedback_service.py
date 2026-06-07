"""Tests for RecommendationFeedbackService."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.recommendation_feedback_service import (
    RecommendationFeedbackService,
    EXPLICIT_VALUES,
    MIN_DWELL_SECONDS,
)


@pytest.fixture
def service(mock_db):
    return RecommendationFeedbackService(mock_db)


@pytest.mark.asyncio
async def test_submit_explicit_like(service, mock_db):
    mock_fb = MagicMock()
    mock_fb.id = 1
    mock_fb.public_id = "test-uuid"
    mock_fb.created_at = MagicMock()
    mock_fb.created_at.isoformat.return_value = "2026-05-23T10:00:00Z"

    with patch.object(
        service._repo, "count_recent_by_item", new_callable=AsyncMock
    ) as mock_count, patch.object(
        service._repo, "create_feedback", new_callable=AsyncMock
    ) as mock_create:
        mock_count.return_value = 0
        mock_create.return_value = mock_fb

        result = await service.submit_explicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="like",
        )

    assert result["feedback_type"] == "explicit"
    assert result["feedback_action"] == "like"
    assert result["feedback_value"] == 1.0


@pytest.mark.asyncio
async def test_submit_explicit_dislike(service, mock_db):
    mock_fb = MagicMock()
    mock_fb.id = 2
    mock_fb.public_id = "test-uuid-2"
    mock_fb.created_at = MagicMock()
    mock_fb.created_at.isoformat.return_value = "2026-05-23T10:00:00Z"

    with patch.object(
        service._repo, "count_recent_by_item", new_callable=AsyncMock
    ) as mock_count, patch.object(
        service._repo, "create_feedback", new_callable=AsyncMock
    ) as mock_create:
        mock_count.return_value = 0
        mock_create.return_value = mock_fb

        result = await service.submit_explicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="dislike",
        )

    assert result["feedback_value"] == 0.0


@pytest.mark.asyncio
async def test_submit_explicit_duplicate_flag(service, mock_db):
    mock_fb = MagicMock()
    mock_fb.id = 3
    mock_fb.public_id = "test-uuid-3"
    mock_fb.created_at = MagicMock()
    mock_fb.created_at.isoformat.return_value = "2026-05-23T10:00:00Z"

    with patch.object(
        service._repo, "count_recent_by_item", new_callable=AsyncMock
    ) as mock_count, patch.object(
        service._repo, "create_feedback", new_callable=AsyncMock
    ) as mock_create:
        mock_count.return_value = 1  # Already has feedback within 24h
        mock_create.return_value = mock_fb

        result = await service.submit_explicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="like",
        )

    # Verify metadata_ was set with is_duplicate
    call_kwargs = mock_create.call_args[1]
    assert call_kwargs["metadata_"] == {"is_duplicate": True}


@pytest.mark.asyncio
async def test_submit_implicit_click_through(service, mock_db):
    mock_fb = MagicMock()
    mock_fb.id = 4
    mock_fb.public_id = "test-uuid-4"
    mock_fb.created_at = MagicMock()
    mock_fb.created_at.isoformat.return_value = "2026-05-23T10:00:00Z"

    with patch.object(
        service._repo, "create_feedback", new_callable=AsyncMock
    ) as mock_create:
        mock_create.return_value = mock_fb

        result = await service.submit_implicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="click_through",
        )

    assert result["feedback_type"] == "implicit"
    assert result["feedback_value"] == 0.5


@pytest.mark.asyncio
async def test_submit_implicit_dwell(service, mock_db):
    mock_fb = MagicMock()
    mock_fb.id = 5
    mock_fb.public_id = "test-uuid-5"
    mock_fb.created_at = MagicMock()
    mock_fb.created_at.isoformat.return_value = "2026-05-23T10:00:00Z"

    with patch.object(
        service._repo, "create_feedback", new_callable=AsyncMock
    ) as mock_create:
        mock_create.return_value = mock_fb

        result = await service.submit_implicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="dwell",
            dwell_seconds=45.0,
        )

    assert result["feedback_value"] == 0.75  # min(45/60, 1.0)


@pytest.mark.asyncio
async def test_submit_implicit_dwell_below_threshold(service):
    result = await service.submit_implicit_feedback(
        user_id=1,
        session_id=10,
        recommendation_item_id=42,
        feedback_action="dwell",
        dwell_seconds=2.0,  # Below 3s threshold
    )

    assert result is None


@pytest.mark.asyncio
async def test_submit_implicit_dwell_no_seconds(service):
    result = await service.submit_implicit_feedback(
        user_id=1,
        session_id=10,
        recommendation_item_id=42,
        feedback_action="dwell",
        dwell_seconds=None,
    )

    assert result is None


@pytest.mark.asyncio
async def test_submit_implicit_invalid_action(service):
    with pytest.raises(ValueError, match="Invalid implicit action"):
        await service.submit_implicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="unknown",
        )


@pytest.mark.asyncio
async def test_submit_explicit_invalid_action(service):
    with pytest.raises(ValueError, match="Invalid explicit action"):
        await service.submit_explicit_feedback(
            user_id=1,
            session_id=10,
            recommendation_item_id=42,
            feedback_action="unknown",
        )


@pytest.mark.asyncio
async def test_get_feedback_stats_empty(service, mock_db):
    with patch.object(
        service._repo, "get_by_user", new_callable=AsyncMock
    ) as mock_get:
        mock_get.return_value = []

        stats = await service.get_feedback_stats(1)

    assert stats["total_feedbacks"] == 0
    assert stats["success_rate"] == 0.0


@pytest.mark.asyncio
async def test_get_feedback_stats_with_data(service, mock_db):
    mock_fbs = [
        MagicMock(feedback_value=1.0),
        MagicMock(feedback_value=0.8),
        MagicMock(feedback_value=0.2),
    ]

    with patch.object(
        service._repo, "get_by_user", new_callable=AsyncMock
    ) as mock_get:
        mock_get.return_value = mock_fbs

        stats = await service.get_feedback_stats(1)

    assert stats["total_feedbacks"] == 3
    # 2 out of 3 have value >= 0.5
    assert abs(stats["success_rate"] - 0.6667) < 0.01
