"""Unit tests for re-entry engine — priority ordering, dismissal suppression, stale session exclusion."""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.behavior.reentry_engine import (
    _compute_priority,
    _is_suppressed,
    _generate_reentry_copy,
    get_unresolved_sessions,
    record_reentry_dismissal,
    _MAX_DISMISSALS,
)


class TestComputePriority:
    def test_p0_arrived_no_reflection(self):
        now = datetime.now(timezone.utc)
        nav_time = now - timedelta(hours=2)
        level, score = _compute_priority("ARRIVED", nav_time, nav_time, None)
        assert level == 0
        assert score > 0

    def test_p0_arrived_with_reflection_not_p0(self):
        now = datetime.now(timezone.utc)
        nav_time = now - timedelta(hours=2)
        ref_time = now - timedelta(hours=1)
        level, score = _compute_priority("ARRIVED", nav_time, nav_time, ref_time)
        assert level != 0

    def test_p1_navigating_over_10min(self):
        now = datetime.now(timezone.utc)
        nav_time = now - timedelta(minutes=15)
        level, score = _compute_priority("NAVIGATING", nav_time, None, None)
        assert level == 1
        assert score > 0

    def test_p1_navigating_under_10min(self):
        now = datetime.now(timezone.utc)
        nav_time = now - timedelta(minutes=5)
        level, score = _compute_priority("NAVIGATING", nav_time, None, None)
        assert level == 2
        assert score == 0.0

    def test_p2_departed_over_2h(self):
        now = datetime.now(timezone.utc)
        nav_time = now - timedelta(hours=3)
        level, score = _compute_priority("DEPARTED", nav_time, nav_time, None)
        assert level == 2
        assert score > 0


class TestIsSuppressed:
    def test_suppressed_after_3_dismissals(self):
        session = MagicMock()
        session.metadata_ = {"reentry_dismissal_count": _MAX_DISMISSALS}
        assert _is_suppressed(session) is True

    def test_not_suppressed_below_threshold(self):
        session = MagicMock()
        session.metadata_ = {"reentry_dismissal_count": 2}
        assert _is_suppressed(session) is False

    def test_not_suppressed_with_no_metadata(self):
        session = MagicMock()
        session.metadata_ = None
        assert _is_suppressed(session) is False


class TestGenerateReentryCopy:
    def test_departure_hesitation_copy(self):
        copy = _generate_reentry_copy("departure_hesitation", "街角咖啡馆", 15)
        assert "街角咖啡馆" in copy
        assert "15分钟" in copy

    def test_arrival_reflection_copy(self):
        copy = _generate_reentry_copy("arrival_reflection", "滨江步道", 90)
        assert "滨江步道" in copy
        # "90分钟" = "1小时30分钟" but function converts to hours display
        assert "感觉" in copy or "怎么样" in copy

    def test_unknown_type_fallback(self):
        copy = _generate_reentry_copy("unknown_type", "公园", 30)
        assert "公园" in copy
        assert "出行还没结束" in copy


class TestRecordReentryDismissal:
    @pytest.mark.asyncio
    async def test_increments_dismissal_count(self):
        import uuid
        mock_session = MagicMock()
        mock_session.metadata_ = {"reentry_dismissal_count": 1}
        mock_session.public_id = uuid.uuid4()

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_session
        mock_db.execute.return_value = mock_result

        suppressed = await record_reentry_dismissal(str(mock_session.public_id), mock_db)
        assert mock_session.metadata_["reentry_dismissal_count"] == 2
        assert suppressed is False

    @pytest.mark.asyncio
    async def test_suppresses_at_threshold(self):
        import uuid
        mock_session = MagicMock()
        mock_session.metadata_ = {"reentry_dismissal_count": _MAX_DISMISSALS - 1}
        mock_session.public_id = uuid.uuid4()

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_session
        mock_db.execute.return_value = mock_result

        suppressed = await record_reentry_dismissal(str(mock_session.public_id), mock_db)
        assert suppressed is True