"""Emotion classification consistency tests.

Verify that emotion classification is consistent with the
Emotion Taxonomy Spec — valid labels, intensity ranges, etc.
"""

from __future__ import annotations

import pytest

from app.spec.core.registry import SpecRegistry
from app.spec.enforcement.validators import EmotionValidator
from app.spec.compiler.schema_compiler import EmotionAnalysisOutput


class TestEmotionTaxonomyConsistency:
    """Emotion labels must come from the Spec taxonomy."""

    def test_all_valid_emotions_accepted(
        self, registry: SpecRegistry, emotion_validator: EmotionValidator
    ):
        """Every emotion in the taxonomy should pass validation."""
        for cat in registry.emotion_taxonomy.categories:
            output = EmotionAnalysisOutput(
                primary_emotion=cat.id,
                intensity=5,
                confidence=0.7,
                raw_labels_matched=[cat.id],
                schema_version="v1",
            )
            result = emotion_validator.validate(output)
            assert result.passed, f"Emotion '{cat.id}' failed validation: {result.errors}"

    def test_invalid_emotion_rejected(
        self, registry: SpecRegistry, emotion_validator: EmotionValidator
    ):
        """An emotion not in the taxonomy should fail validation."""
        output = EmotionAnalysisOutput(
            primary_emotion="nonexistent_emotion",
            intensity=5,
            confidence=0.7,
            raw_labels_matched=["test"],
            schema_version="v1",
        )
        result = emotion_validator.validate(output)
        assert not result.passed
        assert any(e.code == "EMO-V01" for e in result.errors)

    def test_intensity_respects_category_range(
        self, registry: SpecRegistry, emotion_validator: EmotionValidator
    ):
        """Intensity should be warned if outside the category's defined range."""
        for cat in registry.emotion_taxonomy.categories:
            min_i, max_i = cat.intensity_range
            # Test with intensity below range
            output = EmotionAnalysisOutput(
                primary_emotion=cat.id,
                intensity=max(1, min_i - 1),
                confidence=0.7,
                raw_labels_matched=[cat.id],
                schema_version="v1",
            )
            result = emotion_validator.validate(output)
            # Should have a warning about intensity range
            assert any(w.code == "EMO-V06" for w in result.warnings), (
                f"Expected intensity warning for '{cat.id}' with intensity {output.intensity}"
            )

    def test_empty_labels_rejected_by_schema(
        self, registry: SpecRegistry, emotion_validator: EmotionValidator
    ):
        """Pydantic schema rejects empty raw_labels_matched (min_length=1)."""
        with pytest.raises(Exception):
            EmotionAnalysisOutput(
                primary_emotion="fatigue",
                intensity=5,
                confidence=0.7,
                raw_labels_matched=[],
            )

    def test_secondary_emotion_validated(
        self, registry: SpecRegistry, emotion_validator: EmotionValidator
    ):
        """If secondary_emotion is present, it must be in taxonomy."""
        output = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            secondary_emotion="nonexistent",
            intensity=5,
            confidence=0.7,
            raw_labels_matched=["test"],
            schema_version="v1",
        )
        result = emotion_validator.validate(output)
        assert output.secondary_emotion is None  # Should be cleared

    def test_emotion_count_matches_spec(self, registry: SpecRegistry):
        """Number of emotion categories should match the Spec."""
        # The Spec defines exactly 7 emotions
        assert len(registry.emotion_taxonomy.categories) == 7

    def test_intensity_scale_from_spec(self, registry: SpecRegistry):
        """Intensity scale should come from Spec."""
        scale = registry.emotion_taxonomy.intensity.scale
        assert scale == (1, 10)
