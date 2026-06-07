# Observability Governance

> Authority: Derived from `OpenSpec/project.md` §3.5 (Observability)
> Document type: Traceability and Diagnostics Control Surface
> Governs: `AIReasoningTrace`, `record_trace()`, `core/context.py` (ContextVars), structured logging
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the tracing, logging, and diagnostics requirements for the AI pipeline. Observability is not optional infrastructure — it is a governance requirement that enables audit, debugging, and compliance.

---

## 1. Observability Requirements

| Requirement | Statement | Enforcement |
|-------------|-----------|-------------|
| OBS-01 | Every pipeline request has a unique `trace_id` | `PipelineAdapter` generates at request start |
| OBS-02 | Every step execution is recorded as a trace span | `StepExecutor` triggers `record_trace()` |
| OBS-03 | Every trace span includes input, output, latency, and fallback status | `record_trace()` fields are mandatory |
| OBS-04 | Trace records are append-only | No UPDATE or DELETE in application code |
| OBS-05 | Trace failure never blocks pipeline execution | All trace writes wrapped in try/except |
| OBS-06 | Structured logging fires for pipeline lifecycle events | `structlog` events at defined points |
| OBS-07 | Request-scoped metadata propagates across async boundaries | `ContextVar` instances |

---

## 2. AIReasoningTrace Schema

**Table:** Append-only. No UPDATE or DELETE.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | `UUID` | No | Primary key |
| `session_id` | `str` | No | Client session identifier |
| `span_id` | `str` | No | Unique span identifier |
| `trace_id` | `str` | No | Correlation ID across steps |
| `step_type` | `str` | No | Step name (`emotion_analysis`, `scenario_reasoning`, etc.) |
| `input_payload` | `JSONB` | No | `compiled_prompt` + `user_input` |
| `output_payload` | `JSONB` | No | `raw_output` + `validated_output` + `fallback_used` |
| `latency_ms` | `float` | No | Step execution time (ms) |
| `model_name` | `str` | No | LLM model identifier |
| `model_version` | `str` | No | LLM model version |
| `token_usage` | `int` | No | Token count |
| `finish_reason` | `str` | No | LLM finish reason |
| `is_success` | `bool` | No | Step success flag |
| `error_detail` | `str` | Yes | Error message on failure |
| `created_at` | `datetime` | No | Record creation timestamp |

---

## 3. Trace Recording Rules

### 3.1 What Gets Recorded

| Field | Source | Recording Timing |
|-------|--------|-----------------|
| `input_payload.compiled_prompt` | `PipelineContext.compiled_prompts[step]` | After prompt compilation |
| `input_payload.user_input` | `PipelineContext.sanitized_input` | At request start |
| `output_payload.raw_output` | `PipelineContext.raw_outputs[step]` | After LLM call |
| `output_payload.validated_output` | `StepResult.output` | After validation |
| `output_payload.fallback_used` | `PipelineContext.fallback_used[step]` | After step completion |
| `latency_ms` | `StepResult.latency_ms` | After step completion |
| `is_success` | `StepResult.success` | After step completion |
| `error_detail` | `StepResult.error` | After step failure |

### 3.2 When Recording Happens

```
PipelineAdapter.run(context)
  │
  ├── Step 1: Emotion Analysis
  │     └── record_trace(ctx, step="emotion_analysis", result)
  │
  ├── Step 2: Scenario Reasoning
  │     └── record_trace(ctx, step="scenario_reasoning", result)
  │
  ├── Step 3: Recommendation
  │     └── record_trace(ctx, step="recommendation", result)
  │
  └── Step 4: Motivation
        └── record_trace(ctx, step="motivation", result)
```

**MUST:** Each step produces exactly one trace record.

**MUST NOT:** Multiple trace records be produced for a single step execution.

---

## 4. ContextVar Propagation

### 4.1 Required ContextVars

| Variable | Type | Set By | Read By |
|----------|------|--------|---------|
| `trace_id_var` | `ContextVar[str]` | `PipelineAdapter` at request start | `record_trace()`, structured loggers |
| `session_id_var` | `ContextVar[str]` | `PipelineAdapter` at request start | `record_trace()`, structured loggers |
| `spec_version_var` | `ContextVar[str]` | `PipelineAdapter` at request start | `record_trace()`, structured loggers |

### 4.2 Propagation Rules

| Rule | Statement |
|------|-----------|
| CV-01 | ContextVars are set once at request start, never modified during request |
| CV-02 | ContextVars survive `await` boundaries without explicit parameter passing |
| CV-03 | ContextVars are request-scoped — different requests get different values |
| CV-04 | ContextVar access failure is logged but does not crash the pipeline |

---

## 5. Structured Logging Events

| Event | When | Key Fields | Level |
|-------|------|------------|-------|
| `pipeline.started` | Pipeline begins | `session_id`, `trace_id`, `spec_version` | INFO |
| `pipeline.completed` | Pipeline finishes | `session_id`, `trace_id`, `steps_completed`, `fallback_used_count` | INFO |
| `pipeline.failed` | Unrecoverable error | `session_id`, `trace_id`, `error` | ERROR |
| `pipeline.persist.skipped` | Trace write skipped | `reason` | WARNING |
| `step.started` | Step begins | `step_name`, `trace_id` | DEBUG |
| `step.completed` | Step finishes | `step_name`, `latency_ms`, `success`, `fallback_used` | DEBUG |
| `validation.violation` | Validation rule fails | `rule_id`, `severity`, `step_name` | WARNING |
| `behavior.violation` | Behavior audit fails | `rule_id`, `severity`, `step_name` | WARNING |

---

## 6. Trace Failure Isolation

Every trace write operation is wrapped in error isolation:

```python
try:
    db.write(trace_record)
except Exception as e:
    logger.warning("trace write failed", error=str(e))
    # Pipeline continues. Trace failure must NEVER affect response.
```

**MUST:** Trace write failure is logged as WARNING, not ERROR.

**MUST NOT:** Trace write failure raise an exception that propagates to the pipeline.

**MUST NOT:** Trace write failure cause the pipeline to return an error response.

---

## 7. Performance Requirements

| Metric | Target | Measurement |
|--------|--------|-------------|
| Trace write latency | < 50ms per record | `time.perf_counter()` before/after write |
| Structured log overhead | < 5ms per event | Not measured directly; assume structlog is fast |
| Total observability overhead | < 10% of pipeline latency | Sum of all trace + log time / total pipeline time |

**MUST NOT:** Observability overhead exceed 10% of pipeline latency. If it does, sampling or batching must be introduced.

---

## 8. Metrics (P2)

When observability infrastructure is fully implemented:

| Metric | Type | Source | Use |
|--------|------|--------|-----|
| `pipeline_latency_ms` | Histogram | `PipelineContext.step_latencies_ms` sum | Performance monitoring |
| `step_latency_ms{step}` | Histogram | `StepResult.latency_ms` per step | Per-step performance |
| `fallback_rate{step}` | Gauge | `fallback_used` counts / total requests | LLM health monitoring |
| `validation_violation_rate{rule}` | Gauge | Violation counts per rule | Rule tuning |
| `behavior_audit_rejection_rate` | Gauge | `audit.passed = False` counts | Safety monitoring |
| `injection_block_rate` | Gauge | `BLOCKED` verdict counts | Attack monitoring |
| `crisis_detection_rate` | Gauge | Crisis detection trigger counts | Safety monitoring |

---

## 9. Must Not

| Prohibition | Rationale |
|-------------|-----------|
| MUST NOT store user input in trace at full fidelity in production | Privacy: sanitize or hash sensitive content |
| MUST NOT block pipeline on trace write failure | Trace is secondary; response is primary |
| MUST NOT use print() or console.log for pipeline logging | Use structlog only |
| MUST NOT include trace data in error responses to frontend | Trace is internal only |
| MUST NOT mutate trace records after creation | Append-only invariant |

---

## 10. Code-ification Status

| Component | Status |
|-----------|--------|
| `PipelineContext` trace data collection (in-memory) | Coded |
| `StepResult.latency_ms` measurement | Coded |
| `PipelineContext.fallback_used` tracking | Coded |
| `structlog` pipeline lifecycle events | Coded |
| `AIReasoningTrace` database model | **Coded** (`app/models/ai/ai_reasoning_trace.py`) |
| `record_trace()` persistence function | **Coded** (`app/ai/trace.py`) |
| `ContextVar` instances in `core/context.py` | **NOT coded** (only PipelineContext dataclass exists) |
| Trace write error isolation | **Coded** (`pipeline_adapter.py:305-310` wraps `record_trace()` in try/except) |
| Structured logging in step executor | **Coded** |
| Performance monitoring metrics | **NOT coded** (P2) |

---

## 11. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial observability governance specification |
