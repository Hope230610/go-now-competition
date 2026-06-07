"""Tests for discovery feed collection state — verifies collected field on feed items."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.discovery import SpaceCurationCard


class TestSpaceCurationCardCollected:
    """Test that SpaceCurationCard correctly carries collection state."""

    def test_card_default_collected_is_false(self):
        """New cards default to collected=False."""
        card = SpaceCurationCard(
            space_type="quiet_cafe",
            title="安静咖啡馆",
            emotion_match_reason="适合放松",
            tags=["安静"],
        )
        assert card.collected is False

    def test_card_with_collected_true(self):
        """Card explicitly set to collected=True."""
        card = SpaceCurationCard(
            space_type="quiet_cafe",
            title="安静咖啡馆",
            emotion_match_reason="适合放松",
            tags=["安静"],
            place_id=42,
            collected=True,
        )
        assert card.collected is True
        assert card.place_id == 42

    def test_card_without_place_id_collected_is_irrelevant(self):
        """Card without place_id still has collected field (defaults False)."""
        card = SpaceCurationCard(
            space_type="slow_walk",
            title="散步",
            emotion_match_reason="轻度活动",
            tags=[],
        )
        assert card.collected is False
        assert card.place_id is None

    def test_card_with_place_id_not_collected(self):
        """Card with place_id but not collected."""
        card = SpaceCurationCard(
            space_type="cozy_rest",
            title="舒适空间",
            emotion_match_reason="休息一下",
            tags=["舒适"],
            place_id=10,
            collected=False,
        )
        assert card.collected is False
        assert card.place_id == 10

    def test_card_serialization_includes_collected(self):
        """Card serializes collected field in JSON output."""
        card = SpaceCurationCard(
            space_type="quiet_cafe",
            title="安静咖啡馆",
            emotion_match_reason="适合放松",
            tags=["安静"],
            place_id=42,
            collected=True,
        )
        data = card.model_dump()
        assert "collected" in data
        assert data["collected"] is True
        assert data["place_id"] == 42

    def test_card_backward_compatible(self):
        """Cards without collected field still work (backward compatible)."""
        # Simulate old data without collected field
        card = SpaceCurationCard.model_validate({
            "space_type": "quiet_cafe",
            "title": "安静咖啡馆",
            "emotion_match_reason": "适合放松",
            "tags": ["安静"],
        })
        assert card.collected is False
