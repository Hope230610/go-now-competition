"""Production acceptance tests — verify all governance criteria are met.

These tests serve as a living checklist for release readiness.
Every test verifies a specific acceptance criterion.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path

import pytest

from app.core.config import get_settings


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BACKEND_ROOT = Path(__file__).resolve().parent.parent
GOVERNANCE_DIR = BACKEND_ROOT / "app" / "spec" / "governance"
CONTRACTS_DIR = BACKEND_ROOT / "app" / "spec" / "contracts"
CONTEXT_PATH = BACKEND_ROOT / "app" / "spec" / "runtime" / "context.py"


# ---------------------------------------------------------------------------
# Category 1: Governance Documentation
# ---------------------------------------------------------------------------

class TestGovernanceDocsExist:
    """All governance documentation must exist."""

    EXPECTED_DOCS = [
        "runtime_contracts.md",
        "pipeline_boundaries.md",
        "spec_versioning.md",
        "observability.md",
        "fallback_policy.md",
        "validation_policy.md",
        "frontend_contracts.md",
        "release_acceptance.md",
    ]

    @pytest.mark.governance
    def test_governance_dir_exists(self):
        assert GOVERNANCE_DIR.is_dir(), f"Missing governance dir: {GOVERNANCE_DIR}"

    @pytest.mark.governance
    @pytest.mark.parametrize("doc_name", EXPECTED_DOCS)
    def test_governance_doc_exists(self, doc_name: str):
        doc_path = GOVERNANCE_DIR / doc_name
        assert doc_path.is_file(), f"Missing governance doc: {doc_path}"

    @pytest.mark.governance
    @pytest.mark.parametrize("doc_name", EXPECTED_DOCS)
    def test_governance_doc_not_empty(self, doc_name: str):
        doc_path = GOVERNANCE_DIR / doc_name
        content = doc_path.read_text(encoding="utf-8")
        assert len(content) > 100, f"Governance doc too short: {doc_path}"


# ---------------------------------------------------------------------------
# Category 2: PipelineContext
# ---------------------------------------------------------------------------

class TestPipelineContextExists:
    """PipelineContext must exist and be importable."""

    @pytest.mark.governance
    def test_context_file_exists(self):
        assert CONTEXT_PATH.is_file(), f"Missing PipelineContext: {CONTEXT_PATH}"

    @pytest.mark.governance
    def test_context_importable(self):
        from app.spec.runtime.context import PipelineContext
        assert PipelineContext is not None

    @pytest.mark.governance
    def test_context_has_required_fields(self):
        from app.spec.runtime.context import PipelineContext
        ctx = PipelineContext(
            session_id=1, request_id="r", trace_id="t", user_input="test"
        )
        required_fields = [
            "session_id", "trace_id", "user_input",
            "emotion_analysis", "scenario_result", "recommendations", "motivation_message",
            "compiled_prompts", "raw_outputs", "step_latencies_ms", "fallback_used",
            "spec_version", "runtime_version", "injection_blocked",
        ]
        for field in required_fields:
            assert hasattr(ctx, field), f"PipelineContext missing field: {field}"


# ---------------------------------------------------------------------------
# Category 3: Frozen Contracts
# ---------------------------------------------------------------------------

class TestContractsExist:
    """Frozen API contracts must exist and be importable."""

    @pytest.mark.contract
    def test_contracts_package_exists(self):
        init_path = CONTRACTS_DIR / "__init__.py"
        assert init_path.is_file(), "Missing contracts package"

    @pytest.mark.contract
    def test_all_contracts_importable(self):
        from app.spec.contracts import (
            EmotionAnalysisContract,
            PipelineResultContract,
            RecommendationContract,
            RecommendationItemContract,
        )
        assert EmotionAnalysisContract is not None
        assert RecommendationItemContract is not None
        assert RecommendationContract is not None
        assert PipelineResultContract is not None

    @pytest.mark.contract
    def test_contracts_are_frozen(self):
        from app.spec.contracts.emotion_analysis import EmotionAnalysisContract
        contract = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion=None,
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired",),
            schema_version="v1",
        )
        with pytest.raises(AttributeError):
            contract.primary_emotion = "other"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Category 4: Schema Version Fields
# ---------------------------------------------------------------------------

class TestSchemaVersionPresence:
    """Every output schema must have a schema_version field."""

    @pytest.mark.governance
    def test_all_schemas_have_version(self):
        from app.spec.compiler.schema_compiler import STEP_OUTPUT_SCHEMAS
        for step_name, schema_class in STEP_OUTPUT_SCHEMAS.items():
            assert "schema_version" in schema_class.model_fields, (
                f"Step '{step_name}' schema missing schema_version"
            )


# ---------------------------------------------------------------------------
# Category 5: Version Fields in Config
# ---------------------------------------------------------------------------

class TestVersionFieldsInConfig:
    """Settings must have non-default version fields."""

    @pytest.mark.governance
    def test_spec_version_set(self):
        settings = get_settings()
        assert settings.SPEC_VERSION == "v1"

    @pytest.mark.governance
    def test_runtime_version_set(self):
        settings = get_settings()
        assert settings.RUNTIME_VERSION == "0.2.0"

    @pytest.mark.governance
    def test_app_version_bumped(self):
        settings = get_settings()
        assert settings.APP_VERSION == "0.2.0"


# ---------------------------------------------------------------------------
# Category 6: Pipeline Integration Entry Point
# ---------------------------------------------------------------------------

class TestPipelineEntryPoint:
    """SpecBoundAIPipeline must be the only runtime AI entry point."""

    @pytest.mark.governance
    def test_pipeline_importable(self):
        from app.spec.runtime.ai_pipeline import SpecBoundAIPipeline
        assert SpecBoundAIPipeline is not None

    @pytest.mark.governance
    def test_pipeline_accepts_context(self):
        """Pipeline.execute() must accept a context parameter."""
        import inspect
        from app.spec.runtime.ai_pipeline import SpecBoundAIPipeline
        sig = inspect.signature(SpecBoundAIPipeline.execute)
        assert "context" in sig.parameters, (
            "SpecBoundAIPipeline.execute() must accept 'context' parameter"
        )

    @pytest.mark.governance
    def test_pipeline_result_has_from_context(self):
        from app.spec.runtime.ai_pipeline import PipelineResult
        assert hasattr(PipelineResult, "from_context")

    @pytest.mark.governance
    def test_pipeline_adapter_constructs_context(self):
        """PipelineAdapter.execute() must create PipelineContext."""
        import inspect
        from app.services.pipeline_adapter import PipelineAdapter
        source = inspect.getsource(PipelineAdapter.execute)
        assert "PipelineContext" in source, (
            "PipelineAdapter.execute() must construct PipelineContext"
        )


# ---------------------------------------------------------------------------
# Category 7: Observability (Trace Data)
# ---------------------------------------------------------------------------

class TestObservabilityWiring:
    """Trace recording must use real data, not empty placeholders."""

    @pytest.mark.governance
    def test_trace_uses_real_data(self):
        """PipelineAdapter._persist_results must populate trace with real data."""
        import inspect
        from app.services.pipeline_adapter import PipelineAdapter
        source = inspect.getsource(PipelineAdapter._persist_results)
        assert "compiled_prompts" in source, (
            "Trace input_payload must include compiled_prompt"
        )
        assert "step_latencies_ms" in source, (
            "Trace must use real latency data from context"
        )
        assert "{}" not in source or "input_payload" not in source.split("{}")[0][-20:], (
            "Trace must not use empty dict {} for input_payload"
        )

    @pytest.mark.governance
    def test_trace_failure_isolation(self):
        """Trace recording failures must not crash the pipeline."""
        import inspect
        from app.services.pipeline_adapter import PipelineAdapter
        source = inspect.getsource(PipelineAdapter._persist_results)
        assert "try:" in source and "trace_err" in source, (
            "Trace recording must be wrapped in try/except"
        )

    @pytest.mark.governance
    def test_step_executor_has_timing(self):
        """StepExecutor must measure real latency per step."""
        import inspect
        from app.spec.runtime.step_executor import StepExecutor
        source = inspect.getsource(StepExecutor.execute_emotion_step)
        assert "perf_counter" in source, (
            "StepExecutor must use time.perf_counter() for latency measurement"
        )


# ---------------------------------------------------------------------------
# Category 8: No Frontend Gemini Usage
# ---------------------------------------------------------------------------

class TestNoFrontendGemini:
    """Frontend must not use Gemini directly."""

    @pytest.mark.governance
    def test_frontend_api_service_pure(self):
        """apiService.ts should only call backend API, not Gemini."""
        frontend_path = BACKEND_ROOT.parent / "go_now_frontend" / "src" / "services" / "apiService.ts"
        if frontend_path.is_file():
            content = frontend_path.read_text(encoding="utf-8")
            assert "generativeai" not in content.lower(), (
                "Frontend apiService.ts should not import generativeai"
            )
            assert "google.*ai" not in content.lower() or "api/v1" in content, (
                "Frontend should use backend API, not direct Gemini"
            )


# ---------------------------------------------------------------------------
# Category 9: JSON Repair
# ---------------------------------------------------------------------------

class TestJsonRepair:
    """SchemaEnforcer must handle malformed JSON."""

    @pytest.mark.governance
    def test_trailing_comma_repair(self):
        from app.spec.enforcement.schema_enforcer import SchemaEnforcer
        enforcer = SchemaEnforcer()
        result = enforcer._repair_json('{"key": "value",}')
        assert result is not None
        assert '"key": "value"' in result

    @pytest.mark.governance
    def test_single_quote_repair(self):
        from app.spec.enforcement.schema_enforcer import SchemaEnforcer
        enforcer = SchemaEnforcer()
        result = enforcer._repair_json("{'key': 'value'}")
        assert result is not None
        assert '"key"' in result
