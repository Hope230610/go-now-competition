"""Unit tests for reality calibrator — comfort/activation scores, divergence detection, threshold."""

import pytest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from app.services.behavior.reality_calibrator import (
    compute_weekly_scores,
    detect_divergence,
    should_apply_activation_boost,
    _MIN_SESSIONS_FOR_CALIBRATION,
)


class TestActivationBoost:
    def test_boost_when_divergence(self):
        assert should_apply_activation_boost(True) == 0.1

    def test_no_boost_without_divergence(self):
        assert should_apply_activation_boost(False) == 0.0


class TestDivergenceDetection:
    @pytest.mark.asyncio
    async def test_no_records_returns_false(self):
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        result = await detect_divergence(1, mock_db)
        assert result is False

    @pytest.mark.asyncio
    async def test_divergence_with_3_consecutive_weeks(self):
        # Create mock records with comfort↑ and activation↓ trend
        # Query orders by week_start DESC, so most recent comes first
        records = []
        for i in range(3):
            r = MagicMock()
            # Most recent (index 0) should have highest comfort, lowest activation
            r.comfort_score = 0.5 - (i * 0.1)  # 0.5, 0.4, 0.3 (DESC order)
            r.activation_score = 0.6 + (i * 0.1)  # 0.6, 0.7, 0.8 (DESC order)
            records.append(r)

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = records
        mock_db.execute.return_value = mock_result

        result = await detect_divergence(1, mock_db)
        assert result is True

    @pytest.mark.asyncio
    async def test_no_divergence_with_stable_scores(self):
        records = []
        for i in range(3):
            r = MagicMock()
            r.comfort_score = 0.5
            r.activation_score = 0.5
            records.append(r)

        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = records
        mock_db.execute.return_value = mock_result

        result = await detect_divergence(1, mock_db)
        assert result is False


class TestMinimumThreshold:
    def test_threshold_value(self):
        assert _MIN_SESSIONS_FOR_CALIBRATION == 30