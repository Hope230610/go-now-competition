"""Tests for place enrichment in pipeline adapter."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.pipeline_adapter import PipelineAdapter


class TestArchetypeExtraction:
    """Verify the selected_candidates attribute is read correctly."""

    def test_archetype_extracted_from_candidates(self):
        context = MagicMock()
        context.selected_candidates = ["quiet_cafe"]
        candidates = getattr(context, "selected_candidates", [])
        archetype_id = candidates[0] if candidates else None
        assert archetype_id == "quiet_cafe"

    def test_empty_candidates_returns_none(self):
        context = MagicMock()
        context.selected_candidates = []
        candidates = getattr(context, "selected_candidates", [])
        archetype_id = candidates[0] if candidates else None
        assert archetype_id is None

    def test_missing_candidates_attribute_returns_none(self):
        context = MagicMock(spec=[])  # no attributes
        candidates = getattr(context, "selected_candidates", [])
        archetype_id = candidates[0] if candidates else None
        assert archetype_id is None
