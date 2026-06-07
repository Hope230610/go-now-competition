"""Unit tests for SceneResolutionService."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.scene_resolution import (
    SceneResolutionService,
    _compute_confidence,
    _intensity_match_factor,
)
from app.schemas.emotion_scene_rule import SceneResolutionResult


class TestIntensityMatchFactor:
    def test_center_returns_one(self):
        assert _intensity_match_factor(5.0, 0.0, 10.0) == 1.0

    def test_edge_returns_min(self):
        factor = _intensity_match_factor(0.0, 0.0, 10.0)
        assert factor == pytest.approx(0.7, abs=0.01)

    def test_mid_range(self):
        factor = _intensity_match_factor(3.0, 0.0, 10.0)
        assert 0.7 <= factor <= 1.0


class TestComputeConfidence:
    def test_basic_confidence(self):
        conf = _compute_confidence(0.8, 5.0, 0.0, 10.0)
        assert conf == pytest.approx(0.8, abs=0.01)

    def test_with_clarity(self):
        conf = _compute_confidence(0.8, 5.0, 0.0, 10.0, emotion_clarity=0.5)
        assert conf == pytest.approx(0.4, abs=0.01)


class TestSceneResolutionService:
    @pytest.mark.asyncio
    async def test_fallback_when_no_tags(self):
        mock_db = AsyncMock()
        service = SceneResolutionService(mock_db)
        result = await service.resolve(emotion_tags=[], intensity=5.0)
        assert isinstance(result, SceneResolutionResult)
        assert len(result.candidates) == 1
        assert result.candidates[0].scene_id == "quiet_recovery"
        assert result.low_confidence is True

    @pytest.mark.asyncio
    async def test_fallback_when_no_rules_match(self):
        mock_db = AsyncMock()
        mock_repo = AsyncMock()
        mock_repo.find_matching_rules = AsyncMock(return_value=[])
        service = SceneResolutionService(mock_db)
        service._rule_repo = mock_repo
        result = await service.resolve(
            emotion_tags=["未知情绪"], intensity=5.0
        )
        assert result.candidates[0].scene_id == "quiet_recovery"
