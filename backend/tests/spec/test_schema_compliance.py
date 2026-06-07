"""Spec compliance tests — AI output must follow Spec-defined schemas.

Tests that all AI pipeline outputs conform to the Pydantic schemas
defined in the Spec layer.
"""

from __future__ import annotations

import pytest

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
    get_step_schema,
    validate_step_output,
)


class TestEmotionAnalysisSchema:
    """Verify emotion analysis output follows Spec schema."""

    def test_valid_output_accepted(self, valid_emotion_output: EmotionAnalysisOutput):
        assert valid_emotion_output.primary_emotion == "fatigue"
        assert 1 <= valid_emotion_output.intensity <= 10
        assert 0.0 <= valid_emotion_output.confidence <= 1.0
        assert len(valid_emotion_output.raw_labels_matched) >= 1

    def test_intensity_out_of_range_rejected(self):
        with pytest.raises(Exception):
            EmotionAnalysisOutput(
                primary_emotion="fatigue",
                intensity=15,  # Out of [1, 10]
                confidence=0.7,
                raw_labels_matched=["test"],
            )

    def test_negative_intensity_rejected(self):
        with pytest.raises(Exception):
            EmotionAnalysisOutput(
                primary_emotion="fatigue",
                intensity=-1,
                confidence=0.7,
                raw_labels_matched=["test"],
            )

    def test_empty_labels_rejected(self):
        with pytest.raises(Exception):
            EmotionAnalysisOutput(
                primary_emotion="fatigue",
                intensity=5,
                confidence=0.7,
                raw_labels_matched=[],  # Must have at least 1
            )

    def test_confidence_out_of_range_rejected(self):
        with pytest.raises(Exception):
            EmotionAnalysisOutput(
                primary_emotion="fatigue",
                intensity=5,
                confidence=1.5,  # Out of [0, 1]
                raw_labels_matched=["test"],
            )

    def test_schema_version_present(self, valid_emotion_output):
        assert valid_emotion_output.schema_version == "v1"

    def test_step_schema_registered(self):
        schema = get_step_schema("emotion_analysis")
        assert schema is EmotionAnalysisOutput

    def test_validate_step_output_works(self, valid_emotion_output):
        data = valid_emotion_output.model_dump()
        validated = validate_step_output("emotion_analysis", data)
        assert isinstance(validated, EmotionAnalysisOutput)

    def test_extra_fields_stripped(self):
        data = {
            "primary_emotion": "fatigue",
            "intensity": 5,
            "confidence": 0.7,
            "raw_labels_matched": ["test"],
            "schema_version": "v1",
            "extra_field": "should_be_stripped",
        }
        validated = validate_step_output("emotion_analysis", data)
        assert not hasattr(validated, "extra_field")


class TestScenarioSchema:
    """Verify scenario output follows Spec schema."""

    def test_valid_output_accepted(self, valid_scenario_output: ScenarioOutput):
        assert valid_scenario_output.scenario_type == "rest"
        assert valid_scenario_output.time_context == "afternoon"
        assert len(valid_scenario_output.matched_rules) >= 1

    def test_step_schema_registered(self):
        schema = get_step_schema("scenario")
        assert schema is ScenarioOutput

    def test_validate_step_output_works(self, valid_scenario_output):
        data = valid_scenario_output.model_dump()
        validated = validate_step_output("scenario", data)
        assert isinstance(validated, ScenarioOutput)


class TestRecommendationSchema:
    """Verify recommendation output follows Spec schema."""

    def test_valid_output_accepted(self, valid_recommendation_output: RecommendationOutput):
        assert len(valid_recommendation_output.items) <= 3
        assert len(valid_recommendation_output.items) >= 1
        for item in valid_recommendation_output.items:
            assert len(item.title) <= 20
            assert len(item.description) <= 100
            assert len(item.reason) <= 80
            assert len(item.motivation_message) <= 60

    def test_too_many_items_rejected(self):
        items = [
            RecommendationItemOutput(
                title=f"Item {i}",
                description="desc",
                reason="reason",
                location_name="loc",
                activity_type="咖啡",
                estimated_time="1小时",
                motivation_message="go",
            )
            for i in range(5)
        ]
        with pytest.raises(Exception):
            RecommendationOutput(items=items)

    def test_zero_items_rejected(self):
        with pytest.raises(Exception):
            RecommendationOutput(items=[])

    def test_step_schema_registered(self):
        schema = get_step_schema("recommendation")
        assert schema is RecommendationOutput


class TestMotivationSchema:
    """Verify motivation message follows Spec schema."""

    def test_valid_output_accepted(self, valid_motivation_output: MotivationMessageOutput):
        assert len(valid_motivation_output.message) <= 60
        assert valid_motivation_output.schema_version == "v1"

    def test_long_message_rejected(self):
        with pytest.raises(Exception):
            MotivationMessageOutput(
                message="x" * 61,
            )

    def test_step_schema_registered(self):
        schema = get_step_schema("motivation")
        assert schema is MotivationMessageOutput


class TestAllStepsHaveSchemas:
    """Every pipeline step must have a registered output schema."""

    @pytest.mark.parametrize("step", [
        "emotion_analysis",
        "scenario",
        "recommendation",
        "motivation",
    ])
    def test_step_has_schema(self, step: str):
        schema = get_step_schema(step)
        assert schema is not None, f"Step '{step}' has no registered schema"
