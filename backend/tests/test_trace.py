"""Unit tests for app/ai/trace.py — AI reasoning trace recorder."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.ai.trace import record_trace
from app.models import AIReasoningTrace


async def test_record_trace_success():
    db = AsyncMock()
    trace = await record_trace(
        db,
        session_id=1,
        trace_id="tid-123",
        step_type="emotion_analysis",
        input_payload={"text": "hi"},
        output_payload={"result": {}},
        latency_ms=100,
    )
    assert isinstance(trace, AIReasoningTrace)
    assert trace.session_id == 1
    assert trace.trace_id == "tid-123"
    assert trace.step_type == "emotion_analysis"
    assert trace.input_payload == {"text": "hi"}
    assert trace.output_payload == {"result": {}}
    assert trace.latency_ms == 100
    assert trace.is_success is True
    assert trace.span_id is not None
    db.add.assert_called_once_with(trace)
    db.flush.assert_awaited_once()


async def test_record_trace_with_all_optional_fields():
    db = AsyncMock()
    trace = await record_trace(
        db,
        session_id=2,
        trace_id="tid-456",
        step_type="recommendation_generation",
        input_payload={"a": 1},
        output_payload={"b": 2},
        latency_ms=500,
        model_name="gemini-2.0-flash",
        model_version="2.0-flash",
        token_usage_prompt=100,
        token_usage_completion=200,
        token_usage_total=300,
        finish_reason="stop",
        is_success=False,
        error_detail="timeout",
    )
    assert trace.model_name == "gemini-2.0-flash"
    assert trace.model_version == "2.0-flash"
    assert trace.token_usage_prompt == 100
    assert trace.token_usage_completion == 200
    assert trace.token_usage_total == 300
    assert trace.finish_reason == "stop"
    assert trace.is_success is False
    assert trace.error_detail == "timeout"


async def test_record_trace_flush_error():
    db = AsyncMock()
    db.flush.side_effect = RuntimeError("db error")
    try:
        await record_trace(
            db,
            session_id=1,
            trace_id="tid",
            step_type="emotion_analysis",
            input_payload={},
            output_payload={},
            latency_ms=0,
        )
        assert False, "Should have raised"
    except RuntimeError:
        pass
