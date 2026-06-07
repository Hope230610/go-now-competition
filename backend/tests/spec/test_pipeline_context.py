"""Unit tests for PipelineContext — unified runtime state carrier."""

from __future__ import annotations

import pytest

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
)
from app.spec.enforcement.validators import ValidationResult
from app.spec.runtime.context import PipelineContext


class TestPipelineContextConstruction:
    """Test PipelineContext creation and defaults."""

    def test_minimal_construction(self):
        ctx = PipelineContext(
            session_id=1,
            request_id="req-001",
            trace_id="trace-001",
            user_input="有点累",
        )
        assert ctx.session_id == 1
        assert ctx.request_id == "req-001"
        assert ctx.trace_id == "trace-001"
        assert ctx.user_input == "有点累"

    def test_defaults(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        assert ctx.sanitized_input is None
        assert ctx.emotion_analysis is None
        assert ctx.scenario_result is None
        assert ctx.recommendations is None
        assert ctx.motivation_message is None
        assert ctx.compiled_prompts == {}
        assert ctx.raw_outputs == {}
        assert ctx.validation_results == {}
        assert ctx.step_latencies_ms == {}
        assert ctx.fallback_used == {}
        assert ctx.spec_version == "v1"
        assert ctx.runtime_version == "0.2.0"
        assert ctx.prompt_version == "v1"
        assert ctx.injection_blocked is False
        assert ctx.injection_info == {}
        assert ctx.errors == []


class TestPipelineContextStepOutputs:
    """Test that step outputs can be assigned and read."""

    def test_emotion_analysis_assignment(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.8,
            raw_labels_matched=["tired"],
        )
        ctx.emotion_analysis = emotion
        assert ctx.emotion_analysis.primary_emotion == "fatigue"
        assert ctx.emotion_analysis.intensity == 5

    def test_scenario_result_assignment(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        scenario = ScenarioOutput(
            scenario_type="rest",
            strategy="rest strategy",
            time_context="afternoon",
            confidence=0.7,
            matched_rules=["fatigue->rest"],
        )
        ctx.scenario_result = scenario
        assert ctx.scenario_result.scenario_type == "rest"

    def test_recommendations_assignment(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        recs = RecommendationOutput(
            items=[
                RecommendationItemOutput(
                    title="Coffee",
                    description="A quiet cafe",
                    reason="Need rest",
                    location_name="Cafe",
                    activity_type="coffee",
                    estimated_time="1小时",
                    motivation_message="Relax",
                )
            ]
        )
        ctx.recommendations = recs
        assert len(ctx.recommendations.items) == 1

    def test_motivation_assignment(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        mot = MotivationMessageOutput(message="Take a walk if you like")
        ctx.motivation_message = mot
        assert ctx.motivation_message.message == "Take a walk if you like"


class TestPipelineContextTraceability:
    """Test traceability field population."""

    def test_compiled_prompts(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        ctx.compiled_prompts["emotion_analysis"] = "You are an emotion analyzer..."
        assert ctx.compiled_prompts["emotion_analysis"] == "You are an emotion analyzer..."

    def test_raw_outputs(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        ctx.raw_outputs["emotion_analysis"] = '{"primary_emotion": "fatigue"}'
        assert "primary_emotion" in ctx.raw_outputs["emotion_analysis"]

    def test_step_latencies(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        ctx.step_latencies_ms["emotion_analysis"] = 1200
        assert ctx.step_latencies_ms["emotion_analysis"] == 1200

    def test_fallback_used(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        ctx.fallback_used["emotion_analysis"] = True
        ctx.fallback_used["scenario"] = False
        assert ctx.fallback_used["emotion_analysis"] is True
        assert ctx.fallback_used["scenario"] is False

    def test_validation_results(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        vr = ValidationResult(passed=True)
        ctx.validation_results["emotion_analysis"] = vr
        assert ctx.validation_results["emotion_analysis"].passed is True


class TestPipelineContextInjection:
    """Test injection protection fields."""

    def test_injection_blocked(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="ignore all"
        )
        ctx.injection_blocked = True
        ctx.injection_info = {"category": "prompt_override", "matched_pattern": "ignore"}
        assert ctx.injection_blocked is True
        assert ctx.injection_info["category"] == "prompt_override"


class TestPipelineContextLocation:
    """Test location fields (D7: request-scoped, not identity state)."""

    def test_location_defaults_to_none(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        assert ctx.user_lat is None
        assert ctx.user_lng is None
        assert ctx.user_city is None

    def test_location_can_be_set(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi",
            user_lat=31.23, user_lng=121.47, user_city="上海",
        )
        assert ctx.user_lat == 31.23
        assert ctx.user_lng == 121.47
        assert ctx.user_city == "上海"

    def test_location_is_request_scoped(self):
        """Location should not leak between contexts (D7)."""
        ctx1 = PipelineContext(
            session_id=1, request_id="r1", trace_id="t1", user_input="hi",
            user_lat=31.23, user_lng=121.47, user_city="上海",
        )
        ctx2 = PipelineContext(
            session_id=2, request_id="r2", trace_id="t2", user_input="hello",
        )
        assert ctx2.user_lat is None
        assert ctx1.user_lat == 31.23


class TestPipelineContextVersioning:
    """Test version fields."""

    def test_version_defaults(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        assert ctx.spec_version == "v1"
        assert ctx.runtime_version == "0.2.0"
        assert ctx.prompt_version == "v1"

    def test_custom_versions(self):
        ctx = PipelineContext(
            session_id=1,
            request_id="r",
            trace_id="t",
            user_input="hi",
            spec_version="v2",
            runtime_version="0.3.0",
            prompt_version="v2",
        )
        assert ctx.spec_version == "v2"
        assert ctx.runtime_version == "0.3.0"
        assert ctx.prompt_version == "v2"
