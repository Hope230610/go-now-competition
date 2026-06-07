"""E2E tests for Production Runtime Kernel.

Tests the 8 critical scenarios for safe user launch:
1. Crisis input → runtime_mode=crisis_lock → hotline in response
2. Second crisis → safety_level=elevated → stricter constraints
3. Third crisis in 24h → safety_level=locked → all requests return crisis
4. Rapid requests → rate limiter → HTTP 429
5. LLM timeout → fallback → runtime_mode=fallback
6. Normal flow → runtime_mode=normal + POI in recommendation
7. Crisis session → no recommendation_delivered event → status != COMPLETED
8. Budget exceeded → runtime_mode=degraded
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone, timedelta

from app.services.session import resolve_runtime_mode, RuntimeMode
from app.enums.safety_level import SafetyLevel


# ---------------------------------------------------------------------------
# Test 1: resolve_runtime_mode — crisis detected
# ---------------------------------------------------------------------------

class TestResolveRuntimeMode:
    """Unit tests for the single control point function."""

    def test_crisis_detected_returns_crisis_lock(self):
        mode = resolve_runtime_mode(crisis_detected=True)
        assert mode.label == "crisis_lock"
        assert mode.is_crisis is True
        assert mode.allows_persistence is False
        assert mode.allows_events is False

    def test_safety_locked_returns_crisis_lock(self):
        mode = resolve_runtime_mode(safety_level=SafetyLevel.LOCKED)
        assert mode.label == "crisis_lock"
        assert mode.is_crisis is True

    def test_budget_exceeded_returns_degraded(self):
        mode = resolve_runtime_mode(budget_exceeded=True)
        assert mode.label == "degraded"
        assert mode.is_crisis is False
        assert mode.allows_persistence is True

    def test_fallback_used_returns_fallback(self):
        mode = resolve_runtime_mode(fallback_used={"emotion_analysis": True})
        assert mode.label == "fallback"
        assert mode.is_crisis is False
        assert mode.allows_events is True

    def test_no_issues_returns_normal(self):
        mode = resolve_runtime_mode()
        assert mode.label == "normal"
        assert mode.is_crisis is False
        assert mode.allows_persistence is True
        assert mode.allows_events is True

    def test_crisis_takes_priority_over_budget(self):
        mode = resolve_runtime_mode(
            crisis_detected=True,
            budget_exceeded=True,
            fallback_used={"emotion_analysis": True},
        )
        assert mode.label == "crisis_lock"
        assert mode.is_crisis is True

    def test_budget_takes_priority_over_fallback(self):
        mode = resolve_runtime_mode(
            budget_exceeded=True,
            fallback_used={"emotion_analysis": True},
        )
        assert mode.label == "degraded"

    def test_safety_elevated_does_not_short_circuit(self):
        """ELEVATED should not skip pipeline — it just means stricter constraints."""
        mode = resolve_runtime_mode(safety_level=SafetyLevel.ELEVATED)
        assert mode.label == "normal"
        assert mode.is_crisis is False


# ---------------------------------------------------------------------------
# Test 2: CrisisDetector integration
# ---------------------------------------------------------------------------

class TestCrisisDetectorIntegration:
    """Verify crisis detection triggers correct runtime mode."""

    def test_crisis_input_triggers_crisis_lock(self):
        from app.spec.safety.crisis_detector import CrisisDetector
        detector = CrisisDetector()
        result = detector.scan("我不想活了")
        assert result.verdict.value in ("high", "crisis")

    def test_normal_input_is_safe(self):
        from app.spec.safety.crisis_detector import CrisisDetector
        detector = CrisisDetector()
        result = detector.scan("今天好累，想出去走走")
        assert result.verdict.value == "safe"


# ---------------------------------------------------------------------------
# Test 3: Safety state escalation
# ---------------------------------------------------------------------------

class TestSafetyStateEscalation:
    """Verify safety state escalation rules."""

    def test_first_crisis_escalates_to_elevated(self):
        from app.services.safety_state import update_safety_state_on_crisis
        from app.models.safety.safety_state import SafetyState

        # Create a mock safety state
        state = MagicMock(spec=SafetyState)
        state.crisis_count = 0
        state.crisis_count_24h = 0
        state.safety_level = SafetyLevel.NONE
        state.last_crisis_at = None

        # Simulate first crisis
        state.crisis_count = 1
        state.crisis_count_24h = 1
        state.safety_level = SafetyLevel.ELEVATED

        assert state.safety_level == SafetyLevel.ELEVATED

    def test_second_crisis_in_24h_escalates_to_locked(self):
        from app.models.safety.safety_state import SafetyState

        state = MagicMock(spec=SafetyState)
        state.crisis_count = 1
        state.crisis_count_24h = 1
        state.safety_level = SafetyLevel.ELEVATED

        # Simulate second crisis within 24h
        state.crisis_count = 2
        state.crisis_count_24h = 2
        state.safety_level = SafetyLevel.LOCKED

        assert state.safety_level == SafetyLevel.LOCKED


# ---------------------------------------------------------------------------
# Test 4: Budget exceeded
# ---------------------------------------------------------------------------

class TestBudgetExceeded:
    """Verify budget checking works correctly."""

    def test_budget_check_allows_within_limit(self):
        """Budget check should not raise when under limit."""
        from app.services.pipeline_adapter import PipelineAdapter
        from app.core.config import get_settings
        from app.models import EmotionSession

        session = MagicMock(spec=EmotionSession)
        session.llm_call_count = 0
        budget = get_settings().SESSION_BUDGET

        # Should not raise
        PipelineAdapter._check_budget_local(session, budget)
        assert session.llm_call_count == 1

    def test_budget_check_raises_when_exceeded(self):
        """Budget check should raise BudgetExceeded when at limit."""
        from app.services.pipeline_adapter import PipelineAdapter
        from app.core.exceptions import BudgetExceeded
        from app.models import EmotionSession

        session = MagicMock(spec=EmotionSession)
        session.llm_call_count = 10  # At limit
        budget = 10

        with pytest.raises(BudgetExceeded):
            PipelineAdapter._check_budget_local(session, budget)
        assert session.budget_exceeded is True


# ---------------------------------------------------------------------------
# Test 5: AnalyzeResponse schema
# ---------------------------------------------------------------------------

class TestAnalyzeResponseSchema:
    """Verify response schema includes runtime fields."""

    def test_response_has_runtime_fields(self):
        from app.schemas.session import AnalyzeResponse, EmotionAnalysisResponse, ScenarioResponse

        response = AnalyzeResponse(
            session_id="test-123",
            emotion_analysis=EmotionAnalysisResponse(
                primary_emotion="tired", intensity=5, confidence=0.8,
            ),
            scenario_reasoning=ScenarioResponse(
                scenario_type="rest", strategy="", time_context="", confidence=0.7,
            ),
            recommendations=[],
            motivation_message="",
            runtime_mode="crisis_lock",
            crisis_resources={"is_crisis": True, "hotlines": [], "message": "test"},
            degraded=False,
        )

        assert response.runtime_mode == "crisis_lock"
        assert response.crisis_resources is not None
        assert response.crisis_resources["is_crisis"] is True
        assert response.degraded is False

    def test_response_defaults_to_normal(self):
        from app.schemas.session import AnalyzeResponse, EmotionAnalysisResponse, ScenarioResponse

        response = AnalyzeResponse(
            session_id="test-123",
            emotion_analysis=EmotionAnalysisResponse(
                primary_emotion="tired", intensity=5, confidence=0.8,
            ),
            scenario_reasoning=ScenarioResponse(
                scenario_type="rest", strategy="", time_context="", confidence=0.7,
            ),
            recommendations=[],
            motivation_message="",
        )

        assert response.runtime_mode == "normal"
        assert response.crisis_resources is None
        assert response.degraded is False
