# Observability

Tracing, logging, and diagnostics for the AI pipeline. Designed for production debugging without performance overhead.

---

## AIReasoningTrace — Append-Only Trace Store

**File:** `models/trace.py`
**Table:** Append-only (no UPDATE or DELETE in application code)

| Column | Type | Description |
|--------|------|-------------|
| `session_id` | `str` | Client session |
| `span_id` | `str` | Unique span identifier |
| `trace_id` | `str` | Correlation ID across steps |
| `step_type` | `str` | Step name (e.g. `emotion_analysis`) |
| `input_payload` | `JSONB` | Compiled prompt + user input |
| `output_payload` | `JSONB` | Raw output + validated output + fallback flag |
| `latency_ms` | `float` | Step execution time |
| `model_name` | `str` | LLM model identifier |
| `model_version` | `str` | LLM model version |
| `token_usage` | `int` | Token count for the call |
| `finish_reason` | `str` | LLM finish reason |
| `is_success` | `bool` | Whether step succeeded |
| `error_detail` | `str \| None` | Error message on failure |

---

## Trace Recording

**File:** `ai/trace.py:record_trace()`

Called by `PipelineAdapter` after each step. Populates trace fields from `PipelineContext` and `StepResult`.

**Input payload contents:**
- `compiled_prompt` — the prompt sent to the LLM
- `user_input` — the user's original text

**Output payload contents:**
- `raw_output` — unprocessed LLM response
- `validated_output` — post-validation, post-repair output
- `fallback_used` — whether rule-based fallback was used

**Latency measurement:** `StepExecutor` uses `time.perf_counter()` at step start and end, computing delta in milliseconds.

---

## ContextVar Propagation

**File:** `core/context.py`

Three `ContextVar` instances propagate request-scoped metadata across async boundaries:

| Variable | Purpose |
|----------|---------|
| `trace_id_var` | Correlates all trace records for a single request |
| `session_id_var` | Links trace records to user session |
| `spec_version_var` | Identifies which spec version produced the output |

These are set by `PipelineAdapter` at request start and read by `record_trace()` and structured loggers. They survive `await` boundaries without explicit parameter passing.

---

## Structured Logging

**Library:** `structlog`

All pipeline lifecycle events use structured log format. Key events:

| Event | When | Key Fields |
|-------|------|------------|
| `pipeline.started` | Pipeline begins execution | `session_id`, `trace_id`, `spec_version` |
| `pipeline.completed` | Pipeline finishes (success or graceful failure) | `session_id`, `trace_id`, `steps_completed`, `fallback_used_count` |
| `pipeline.failed` | Pipeline encounters unrecoverable error | `session_id`, `trace_id`, `error` |
| `pipeline.persist.skipped` | Trace write skipped (not an error) | `reason` |

Additional per-step events may be emitted by individual components.

---

## Trace Failure Isolation

Every trace write operation is wrapped in `try/except`. A failure to persist trace data must never crash or affect the pipeline response.

```
record_trace(...)
  |
  +---> try: db.write(trace_record)
  +---> except Exception: log.warning("trace write failed")  # pipeline continues
```

**Rationale:** Observability is important but never at the cost of request reliability. The pipeline must return a response to the user even if tracing infrastructure is unavailable.
