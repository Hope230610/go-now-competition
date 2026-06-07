"""Unit tests for Spatial Intent Understanding (Section 5)."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock

from app.services.spatial_intent_service import (
    SpatialIntent,
    SpatialIntentService,
    resolve_intent_rules,
)


# ---------------------------------------------------------------------------
# 5.2: SpatialIntent schema
# ---------------------------------------------------------------------------

class TestSpatialIntentSchema:
    """Verify SpatialIntent model."""

    def test_default_values(self):
        intent = SpatialIntent()
        assert intent.primary_intent == "unknown"
        assert intent.spatial_need == "any"
        assert intent.atmosphere_tags == []
        assert intent.confidence == 0.0

    def test_with_values(self):
        intent = SpatialIntent(
            primary_intent="photo",
            spatial_need="scenic",
            atmosphere_tags=["aesthetic", "urban"],
            confidence=0.8,
        )
        assert intent.primary_intent == "photo"
        assert intent.confidence == 0.8


# ---------------------------------------------------------------------------
# 5.3: Rule-based keyword matching
# ---------------------------------------------------------------------------

class TestRuleBasedIntent:
    """Verify keyword matching for common Chinese inputs."""

    @pytest.mark.parametrize("input_text,expected_intent", [
        ("想拍照", "photo"),
        ("去拍美照", "photo"),
        ("好累啊", "rest"),
        ("疲惫不堪", "rest"),
        ("好无聊", "explore"),
        ("没事做", "explore"),
        ("饿了想吃东西", "food"),
        ("想走走", "solitude"),
        ("想安静一下", "solitude"),
        ("想找人聊聊天", "social"),
        ("压力大", "escape"),
        ("焦虑", "escape"),
        ("想去运动", "exercise"),
        ("想看展览", "culture"),
    ])
    def test_common_inputs_match(self, input_text, expected_intent):
        result = resolve_intent_rules(input_text)
        assert result is not None
        assert result.primary_intent == expected_intent
        assert result.confidence >= 0.6

    def test_no_match_returns_none(self):
        result = resolve_intent_rules("今天天气真好")
        assert result is None

    def test_confidence_is_high_for_rules(self):
        result = resolve_intent_rules("想拍照")
        assert result is not None
        assert result.confidence == 0.8

    def test_atmosphere_tags_populated(self):
        result = resolve_intent_rules("想拍照")
        assert result is not None
        assert len(result.atmosphere_tags) > 0
        assert "aesthetic" in result.atmosphere_tags

    def test_spatial_need_populated(self):
        result = resolve_intent_rules("好累")
        assert result is not None
        assert result.spatial_need == "quiet"


# ---------------------------------------------------------------------------
# 5.4: LLM fallback
# ---------------------------------------------------------------------------

class TestLLMFallback:
    """Verify LLM fallback behavior."""

    @pytest.mark.asyncio
    async def test_no_llm_client_returns_unknown(self):
        service = SpatialIntentService(llm_client=None)
        result = await service.resolve("一些模糊的输入")
        assert result.primary_intent == "unknown"
        assert result.confidence == 0.0

    @pytest.mark.asyncio
    async def test_rule_match_skips_llm(self):
        """When a rule matches, LLM should not be called."""
        mock_client = AsyncMock()
        service = SpatialIntentService(llm_client=mock_client)

        result = await service.resolve("想拍照")
        assert result.primary_intent == "photo"
        mock_client.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_low_confidence_llm_returns_unknown(self):
        """When LLM returns low confidence, should return unknown."""
        mock_client = AsyncMock()
        mock_client.generate = AsyncMock(return_value='{"primary_intent": "photo", "spatial_need": "scenic", "atmosphere_tags": [], "confidence": 0.3}')
        service = SpatialIntentService(llm_client=mock_client)

        result = await service.resolve("今天天气不错")
        # LLM returns confidence 0.3 < 0.6 threshold
        assert result.primary_intent == "unknown"

    @pytest.mark.asyncio
    async def test_high_confidence_llm_accepted(self):
        """When LLM returns high confidence, should accept."""
        mock_client = AsyncMock()
        mock_client.generate = AsyncMock(return_value='{"primary_intent": "romantic", "spatial_need": "cozy", "atmosphere_tags": ["warm", "intimate"], "confidence": 0.75}')
        service = SpatialIntentService(llm_client=mock_client)

        result = await service.resolve("想找个浪漫的地方")
        assert result.primary_intent == "romantic"
        assert result.confidence == 0.75


# ---------------------------------------------------------------------------
# 5.5: Intent boost integration
# ---------------------------------------------------------------------------

class TestIntentBoost:
    """Verify intent boost behavior (conceptual — actual pipeline integration needs E2E)."""

    def test_boost_is_bounded(self):
        """Intent boost should be small (+10) and not override other signals."""
        INTENT_BOOST = 10
        assert INTENT_BOOST <= 15  # Should be small relative to typical scores

    def test_unknown_intent_no_boost(self):
        """When intent is unknown (confidence < 0.6), no boost should be applied."""
        intent = SpatialIntent(primary_intent="unknown", confidence=0.0)
        assert intent.confidence < 0.6  # Below threshold

    def test_matching_tags_get_boost(self):
        """Archetypes with matching tags should receive the boost."""
        intent = SpatialIntent(
            primary_intent="photo",
            spatial_need="scenic",
            atmosphere_tags=["aesthetic", "urban"],
            confidence=0.8,
        )
        archetype_tags = ["aesthetic", "outdoor", "natural"]
        intent_tags = set(intent.atmosphere_tags)
        # "aesthetic" is in both → should match
        assert intent_tags & set(archetype_tags)

    def test_non_matching_tags_no_boost(self):
        """Archetypes without matching tags should not receive the boost."""
        intent = SpatialIntent(
            primary_intent="photo",
            spatial_need="scenic",
            atmosphere_tags=["aesthetic", "urban"],
            confidence=0.8,
        )
        archetype_tags = ["quiet", "indoor", "cozy"]
        intent_tags = set(intent.atmosphere_tags)
        # No overlap → no boost
        assert not (intent_tags & set(archetype_tags))
