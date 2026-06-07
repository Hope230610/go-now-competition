"""Tests for PrePipelineLoader — synchronous context loading."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.orchestration.pre_pipeline import PrePipelineLoader, BehavioralContext


@pytest.mark.asyncio
async def test_cold_start_returns_empty_profiles():
    mock_db = AsyncMock()

    with patch("app.services.orchestration.pre_pipeline.select") as mock_select:
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        loader = PrePipelineLoader()
        ctx = await loader.load(mock_db, user_id=1, session_id=1)

        assert ctx.cold_start is True
        assert ctx.preference_profile == {}
        assert ctx.recovery_profile == {}
        assert ctx.temporal_profile == {}


@pytest.mark.asyncio
async def test_load_latency_is_measured():
    mock_db = AsyncMock()

    with patch("app.services.orchestration.pre_pipeline.select"):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        loader = PrePipelineLoader()
        ctx = await loader.load(mock_db, user_id=1, session_id=1)

        assert ctx.load_latency_ms >= 0


def test_behavioral_context_to_dict():
    ctx = BehavioralContext(
        preference_profile={"signals": {"outdoor_affinity": {"value": 0.7}}},
        cold_start=False,
        session_count=15,
    )
    d = ctx.to_dict()
    assert d["cold_start"] is False
    assert d["session_count"] == 15
    assert "outdoor_affinity" in d["preference_profile"]["signals"]
