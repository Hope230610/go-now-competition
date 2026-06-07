"""Governance compliance tests — verify runtime policies are enforced."""

from __future__ import annotations

import pytest

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
    STEP_OUTPUT_SCHEMAS,
)
from app.spec.core.registry import get_spec_registry
from app.spec.enforcement.fallback_manager import FallbackManager
from app.spec.enforcement.schema_enforcer import SchemaEnforcer
from app.spec.runtime.ai_behavior_controller import AIBehaviorController
from app.spec.runtime.context import PipelineContext


class TestSchemaVersionPresence:
    """Every pipeline step output must include schema_version."""

    def test_emotion_has_schema_version(self):
        output = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.7,
            raw_labels_matched=["tired"],
        )
        assert output.schema_version == "v1"

    def test_scenario_has_schema_version(self):
        output = ScenarioOutput(
            scenario_type="rest",
            strategy="rest",
            time_context="afternoon",
            confidence=0.7,
            matched_rules=["rule"],
        )
        assert output.schema_version == "v1"

    def test_recommendation_has_schema_version(self):
        output = RecommendationOutput(
            items=[
                RecommendationItemOutput(
                    title="Cafe",
                    description="Quiet",
                    reason="Rest",
                    location_name="Cafe",
                    activity_type="coffee",
                    estimated_time="1小时",
                    motivation_message="Relax",
                )
            ]
        )
        assert output.schema_version == "v1"

    def test_motivation_has_schema_version(self):
        output = MotivationMessageOutput(message="Take a walk")
        assert output.schema_version == "v1"

    def test_all_step_schemas_have_schema_version(self):
        """Every step output schema should include a schema_version field."""
        for step_name, schema_class in STEP_OUTPUT_SCHEMAS.items():
            assert "schema_version" in schema_class.model_fields, (
                f"Step '{step_name}' schema missing schema_version field"
            )


class TestPipelineContextTraceId:
    """PipelineContext must carry trace_id through all steps."""

    def test_trace_id_preserved(self):
        ctx = PipelineContext(
            session_id=1,
            request_id="req-1",
            trace_id="trace-abc",
            user_input="test",
        )
        assert ctx.trace_id == "trace-abc"
        # Simulate step writes
        ctx.fallback_used["emotion_analysis"] = True
        ctx.fallback_used["scenario"] = False
        assert ctx.trace_id == "trace-abc"  # unchanged


class TestFallbackSpecCompliance:
    """Fallback outputs must pass schema validation."""

    def test_emotion_fallback_valid(self):
        fm = FallbackManager()
        fallback = fm.get_emotion_fallback("有点累")
        assert isinstance(fallback, EmotionAnalysisOutput)
        registry = get_spec_registry()
        valid_ids = registry.get_emotion_ids()
        assert fallback.primary_emotion in valid_ids

    def test_scenario_fallback_valid(self):
        fm = FallbackManager()
        registry = get_spec_registry()
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.3,
            raw_labels_matched=["fatigue"],
        )
        fallback = fm.get_scenario_fallback(emotion)
        assert isinstance(fallback, ScenarioOutput)
        valid_types = [st.id for st in registry.scenario_rules.types]
        assert fallback.scenario_type in valid_types

    def test_recommendation_fallback_valid(self):
        fm = FallbackManager()
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.3,
            raw_labels_matched=["fatigue"],
        )
        fallback = fm.get_recommendation_fallback(emotion)
        assert isinstance(fallback, RecommendationOutput)
        assert 1 <= len(fallback.items) <= 3

    def test_motivation_fallback_valid(self):
        fm = FallbackManager()
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.3,
            raw_labels_matched=["fatigue"],
        )
        fallback = fm.get_motivation_fallback(emotion)
        assert isinstance(fallback, MotivationMessageOutput)
        assert len(fallback.message) <= 60

    def test_minimal_response_complete(self):
        fm = FallbackManager()
        minimal = fm.get_minimal_response()
        assert "emotion_analysis" in minimal
        assert "scenario_reasoning" in minimal
        assert "recommendation" in minimal
        assert "motivation_message" in minimal

    def test_all_7_emotions_have_fallbacks(self):
        """Every emotion in the taxonomy must have a fallback recommendation."""
        registry = get_spec_registry()
        fm = FallbackManager()
        for emotion_id in registry.get_emotion_ids():
            emotion = EmotionAnalysisOutput(
                primary_emotion=emotion_id,
                intensity=5,
                confidence=0.3,
                raw_labels_matched=[emotion_id],
            )
            rec = fm.get_recommendation_fallback(emotion)
            assert isinstance(rec, RecommendationOutput)
            assert len(rec.items) >= 1, f"No fallback recommendation for {emotion_id}"


class TestVersionFields:
    """Version fields must be non-empty in all outputs and context."""

    def test_context_version_fields(self):
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="hi"
        )
        assert ctx.spec_version
        assert ctx.runtime_version
        assert ctx.prompt_version

    def test_all_outputs_have_schema_version(self):
        """All output schemas must default schema_version to non-empty."""
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.7,
            raw_labels_matched=["tired"],
        )
        assert emotion.schema_version

        scenario = ScenarioOutput(
            scenario_type="rest",
            strategy="rest",
            time_context="afternoon",
            confidence=0.7,
            matched_rules=["rule"],
        )
        assert scenario.schema_version

        rec = RecommendationOutput(
            items=[
                RecommendationItemOutput(
                    title="Cafe",
                    description="Quiet",
                    reason="Rest",
                    location_name="Cafe",
                    activity_type="coffee",
                    estimated_time="1小时",
                    motivation_message="Relax",
                )
            ]
        )
        assert rec.schema_version

        mot = MotivationMessageOutput(message="Take a walk")
        assert mot.schema_version


class TestBehaviorAudit:
    """Behavior audit violations must trigger safe defaults for critical rules."""

    def test_coercion_in_motivation_detected(self):
        """Coercion patterns should be detected in behavior audit (severity=high)."""
        registry = get_spec_registry()
        controller = AIBehaviorController(registry)
        output = MotivationMessageOutput(message="出门吧！走！")
        audit = controller.audit_motivation_output(output)
        # Coercion is "high" severity (audit-only), not "critical" (blocking).
        # Actual blocking happens via MotivationValidator MOT-V02.
        assert len(audit.violations) > 0
        coercion_violations = [v for v in audit.violations if v.rule_id == "CHOICE-003"]
        assert len(coercion_violations) > 0

    def test_safe_motivation_passes_audit(self):
        registry = get_spec_registry()
        controller = AIBehaviorController(registry)
        safe = controller.get_safe_default_motivation()
        audit = controller.audit_motivation_output(safe)
        assert audit.passed
