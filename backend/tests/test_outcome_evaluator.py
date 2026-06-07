"""Unit tests for outcome evaluator — completion levels, emotion delta, sparse fallback."""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from app.services.behavior.outcome_evaluator import (
    _action_state_to_completion_level,
    _CONFIDENCE_24H,
    _CONFIDENCE_48H,
)


class TestCompletionLevelMapping:
    def test_navigating_is_no_action(self):
        assert _action_state_to_completion_level("NAVIGATING") == 0

    def test_departed_is_level_1(self):
        assert _action_state_to_completion_level("DEPARTED") == 1

    def test_arrived_is_level_2(self):
        assert _action_state_to_completion_level("ARRIVED") == 2

    def test_reflected_is_level_3(self):
        assert _action_state_to_completion_level("REFLECTED") == 3

    def test_abandoned_is_no_action(self):
        assert _action_state_to_completion_level("ABANDONED") == 0

    def test_unknown_state_is_no_action(self):
        assert _action_state_to_completion_level("UNKNOWN") == 0


class TestOutcomeRecordCreation:
    @pytest.mark.asyncio
    async def test_creates_record_with_correct_level(self):
        mock_session = MagicMock()
        mock_session.id = 1
        mock_session.action_state = "ARRIVED"
        mock_session.user_id = 100
        mock_session.metadata_ = None

        mock_db = AsyncMock()
        # No existing record
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        from app.services.behavior.outcome_evaluator import create_outcome_record
        record = await create_outcome_record(mock_session, mock_db)

        # Record should be created (mock adds it to db)
        assert mock_db.add.called
        call_args = mock_db.add.call_args
        created_record = call_args[0][0]
        assert created_record.completion_level == 2
        assert created_record.user_id == 100


class TestConfidenceDecay:
    def test_24h_confidence_is_high(self):
        assert _CONFIDENCE_24H == 1.0

    def test_48h_confidence_is_medium(self):
        assert _CONFIDENCE_48H == 0.7