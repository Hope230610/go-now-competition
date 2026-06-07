"""AI reasoning trace recorder — persists each AI step for auditability."""

import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIReasoningTrace


async def record_trace(
    db: AsyncSession,
    *,
    session_id: int,
    trace_id: str,
    step_type: str,
    input_payload: dict,
    output_payload: dict,
    latency_ms: int,
    model_name: str | None = None,
    model_version: str | None = None,
    token_usage_prompt: int | None = None,
    token_usage_completion: int | None = None,
    token_usage_total: int | None = None,
    finish_reason: str | None = None,
    is_success: bool = True,
    error_detail: str | None = None,
) -> AIReasoningTrace:
    trace = AIReasoningTrace(
        session_id=session_id,
        span_id=str(uuid.uuid4()),
        trace_id=trace_id,
        step_type=step_type,
        input_payload=input_payload,
        output_payload=output_payload,
        latency_ms=latency_ms,
        model_name=model_name,
        model_version=model_version,
        token_usage_prompt=token_usage_prompt,
        token_usage_completion=token_usage_completion,
        token_usage_total=token_usage_total,
        finish_reason=finish_reason,
        is_success=is_success,
        error_detail=error_detail,
    )
    db.add(trace)
    await db.flush()
    return trace
