"""Unit tests for app/services/session.py — the core orchestrator.

The session service now delegates to PipelineAdapter for all AI decisions.
Tests mock PipelineAdapter.execute and verify orchestration logic:
status transitions, safety gating, error handling, and response enrichment.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.session import process_analyze_request
from app.enums import SessionStatus
from app.core.exceptions import AIAnalysisError, AIRecommendationError
from app.schemas.session import (
    AnalyzeResponse,
    EmotionAnalysisResponse,
    ScenarioResponse,
    RecommendationItemResponse,
)
from app.spec.runtime.ai_pipeline import PipelineResult
from app.spec.runtime.context import PipelineContext


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_session_obj():
    s = MagicMock()
    s.id = 1
    s.public_id = "test-uuid"
    s.status = SessionStatus.CREATED
    s.budget_exceeded = False
    return s


def _make_pipeline_response():
    """Build a realistic (pipeline_result, AnalyzeResponse, context) tuple."""
    pipeline_result = PipelineResult(
        success=True,
        crisis_detected=False,
        crisis_response=None,
        safety_flag=False,
    )
    response = AnalyzeResponse(
        session_id="test-uuid",
        emotion_analysis=EmotionAnalysisResponse(
            primary_emotion="tired",
            intensity=7,
            confidence=0.85,
        ),
        scenario_reasoning=ScenarioResponse(
            scenario_type="tired_evening",
            strategy="emotional_comfort",
            time_context="evening",
            confidence=0.7,
        ),
        recommendations=[
            RecommendationItemResponse(
                title="安静的咖啡馆",
                description="适合放松的安静场所",
                location_name="安静的咖啡馆",
                activity_type="cafe",
                estimated_time="1小时",
                motivation_message="去坐坐吧",
                reason="安静的环境适合放松",
                emotion_match_score=0.8,
                scenario_fit_score=0.9,
            ),
        ],
        motivation_message="累了就别回家了，找个地方坐坐。",
        runtime_mode="normal",
    )
    context = PipelineContext(
        session_id=1,
        request_id="",
        trace_id="trace-1",
        user_input="test",
        fallback_used={},
    )
    return pipeline_result, response, context


def _mock_safety_state():
    s = MagicMock()
    s.safety_level = "none"
    return s


# ---------------------------------------------------------------------------
# Common mock setup
# ---------------------------------------------------------------------------

def _common_patches():
    """Return a dict of commonly mocked targets for process_analyze_request."""
    session_repo_cls = MagicMock()
    session_repo = session_repo_cls.return_value
    session_repo.create = AsyncMock(return_value=_mock_session_obj())
    session_repo.update_status = AsyncMock()

    rec_repo_cls = MagicMock()
    rec_repo = rec_repo_cls.return_value
    rec_repo.get_pending_feedback = AsyncMock(return_value=None)

    event_svc_cls = MagicMock()

    return {
        "session_repo_cls": session_repo_cls,
        "session_repo": session_repo,
        "rec_repo_cls": rec_repo_cls,
        "event_svc_cls": event_svc_cls,
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@patch("app.services.session.EventService")
@patch("app.services.session.RecommendationRepository")
@patch("app.services.session.EmotionSessionRepository")
@patch("app.services.session.check_and_decay_safety_state", new_callable=AsyncMock)
@patch("app.services.session.load_safety_state", new_callable=AsyncMock)
@patch("app.services.session.PipelineAdapter")
async def test_process_analyze_request_happy_path(
    mock_adapter_cls, mock_load_safety, mock_decay_safety,
    mock_session_repo_cls, mock_rec_repo_cls, mock_event_svc_cls,
):
    mocks = _common_patches()
    mock_session_repo_cls.return_value = mocks["session_repo"]
    mock_rec_repo_cls.return_value.get_pending_feedback = AsyncMock(return_value=None)
    mock_event_svc_cls.return_value.ingest_event = AsyncMock()
    mock_load_safety.return_value = _mock_safety_state()

    mock_adapter = mock_adapter_cls.return_value
    mock_adapter.execute = AsyncMock(return_value=_make_pipeline_response())

    db = AsyncMock()
    result = await process_analyze_request(
        db, user_id=1, device_id="dev-1", text="今天有点累",
    )

    # Session created
    mocks["session_repo"].create.assert_awaited_once()

    # PipelineAdapter.execute called
    mock_adapter.execute.assert_awaited_once()

    # Status transitions: ANALYZING, then COMPLETED
    status_calls = mocks["session_repo"].update_status.call_args_list
    statuses = [c.args[1] for c in status_calls]
    assert SessionStatus.ANALYZING in statuses
    assert SessionStatus.COMPLETED in statuses

    # Response fields
    assert result.session_id == "test-uuid"
    assert result.emotion_analysis.primary_emotion == "tired"
    assert result.recommendations[0].title == "安静的咖啡馆"
    assert result.motivation_message == "累了就别回家了，找个地方坐坐。"


@patch("app.services.session.EventService")
@patch("app.services.session.RecommendationRepository")
@patch("app.services.session.EmotionSessionRepository")
@patch("app.services.session.check_and_decay_safety_state", new_callable=AsyncMock)
@patch("app.services.session.load_safety_state", new_callable=AsyncMock)
@patch("app.services.session.PipelineAdapter")
async def test_process_analyze_request_pipeline_failure(
    mock_adapter_cls, mock_load_safety, mock_decay_safety,
    mock_session_repo_cls, mock_rec_repo_cls, mock_event_svc_cls,
):
    mocks = _common_patches()
    mock_session_repo_cls.return_value = mocks["session_repo"]
    mock_load_safety.return_value = _mock_safety_state()

    mock_adapter = mock_adapter_cls.return_value
    mock_adapter.execute = AsyncMock(side_effect=AIAnalysisError("AI down"))

    db = AsyncMock()
    with pytest.raises(AIAnalysisError):
        await process_analyze_request(
            db, user_id=1, device_id="dev-1", text="test",
        )

    status_calls = mocks["session_repo"].update_status.call_args_list
    failed_calls = [c for c in status_calls if c.args[1] == SessionStatus.FAILED]
    assert len(failed_calls) == 1


@patch("app.services.session.EventService")
@patch("app.services.session.RecommendationRepository")
@patch("app.services.session.EmotionSessionRepository")
@patch("app.services.session.check_and_decay_safety_state", new_callable=AsyncMock)
@patch("app.services.session.load_safety_state", new_callable=AsyncMock)
@patch("app.services.session.PipelineAdapter")
async def test_process_analyze_request_crisis_short_circuit(
    mock_adapter_cls, mock_load_safety, mock_decay_safety,
    mock_session_repo_cls, mock_rec_repo_cls, mock_event_svc_cls,
):
    """When safety_level is LOCKED, pipeline is skipped entirely."""
    mocks = _common_patches()
    mock_session_repo_cls.return_value = mocks["session_repo"]

    mock_safety = MagicMock()
    mock_safety.safety_level = "locked"
    mock_load_safety.return_value = mock_safety

    db = AsyncMock()
    result = await process_analyze_request(
        db, user_id=1, device_id="dev-1", text="test",
    )

    # PipelineAdapter should NOT have been constructed
    mock_adapter_cls.assert_not_called()

    # Session should be FAILED with safety_locked
    status_calls = mocks["session_repo"].update_status.call_args_list
    failed_calls = [c for c in status_calls if c.args[1] == SessionStatus.FAILED]
    assert len(failed_calls) == 1

    # Response should indicate crisis_lock mode
    assert result.runtime_mode == "crisis_lock"


@patch("app.services.session.EventService")
@patch("app.services.session.RecommendationRepository")
@patch("app.services.session.EmotionSessionRepository")
@patch("app.services.session.check_and_decay_safety_state", new_callable=AsyncMock)
@patch("app.services.session.load_safety_state", new_callable=AsyncMock)
@patch("app.services.session.PipelineAdapter")
async def test_process_analyze_request_passes_args_to_adapter(
    mock_adapter_cls, mock_load_safety, mock_decay_safety,
    mock_session_repo_cls, mock_rec_repo_cls, mock_event_svc_cls,
):
    """Verify that session_id, trace_id, etc. are forwarded to PipelineAdapter."""
    mocks = _common_patches()
    mock_session_repo_cls.return_value = mocks["session_repo"]
    mock_rec_repo_cls.return_value.get_pending_feedback = AsyncMock(return_value=None)
    mock_event_svc_cls.return_value.ingest_event = AsyncMock()
    mock_load_safety.return_value = _mock_safety_state()

    mock_adapter = mock_adapter_cls.return_value
    mock_adapter.execute = AsyncMock(return_value=_make_pipeline_response())

    db = AsyncMock()
    await process_analyze_request(
        db, user_id=42, device_id="dev-42", text="今天有点累",
    )

    call_kwargs = mock_adapter.execute.call_args
    assert call_kwargs.kwargs["user_id"] == 42
    assert call_kwargs.kwargs["text"] == "今天有点累"
    assert call_kwargs.kwargs["session_id"] == 1
    assert call_kwargs.kwargs["session_public_id"] == "test-uuid"
    # trace_id is a generated UUID, just verify it's a string
    assert isinstance(call_kwargs.kwargs["trace_id"], str)
