## Context

Go Now's AI pipeline (`SpecBoundAIPipeline` → `StepExecutor` → `PipelineAdapter`) produces structured recommendations through a 6-step process: emotion analysis, cognitive resolution, space matching, scenario reasoning, archetype selection + constraint gate, scoring rerank, and expression generation.

`PipelineContext` already tracks per-step metadata: `fallback_used`, `raw_outputs`, `step_latencies_ms`, `validation_results`, `rerank_applied`, and `errors`. This data is logged via `pipeline.completed` structlog events but never exposed in the API response or used for runtime quality decisions.

The system is in Architecture Freeze (runtime-ignition). This change is classified as a bug fix + observability activation, consistent with allowed changes during freeze.

## Goals / Non-Goals

**Goals:**
- Expose decision integrity state via `AnalyzeResponse.decision_integrity`
- Close 3 tracking gaps: scoring, behavioral_state, constraint_gate
- Upgrade L3 ignition gate from "Pipeline Alive" to "Decision Integrity Observable"
- Fix scoring rerank runtime bugs (type mismatch, per-item mapping)

**Non-Goals:**
- Behavioral Confidence (requires P2 behavior history)
- Explainability UI (frontend does not consume the field)
- Assertion framework or new runtime layers
- Contract layer or schema governance expansion

## Decisions

### D1: Integrity aggregation lives in `pipeline_adapter.py`, not in `PipelineContext`

**Decision:** Build `DecisionIntegrityResponse` from `PipelineContext` at the point where `AnalyzeResponse` is constructed (line 430 of `pipeline_adapter.py`).

**Why:** `PipelineContext` is a data carrier, not a builder. Adding aggregation logic to `PipelineContext` would violate its single-responsibility. The adapter already owns the transformation from internal state to API response. Adding ~15 lines of aggregation there keeps the change minimal and localized.

**Alternative considered:** Method on `PipelineContext.build_integrity_response()` — rejected because it would require `PipelineContext` to know about API response schemas, creating a circular dependency.

### D2: `decision_integrity` defaults to `None` for backward compatibility

**Decision:** `AnalyzeResponse.decision_integrity: DecisionIntegrityResponse | None = None`.

**Why:** Existing clients (frontend, tests) don't expect this field. `None` default means zero breaking changes. The field is populated only when `PipelineContext` is available (which it always is in normal flow, but not in error/fallback paths).

### D3: `decision_source` values are `"llm"`, `"rule"`, or `"none"`

**Decision:** Per-step attribution uses three discrete values.

**Why:** These map directly to the existing degradation levels in `fallback_policy.md`: L1 (LLM) = `"llm"`, L3 (rule-based) = `"rule"`, not attempted = `"none"`. Schema repair (L2) is not a separate source — it's part of the LLM path that succeeded after repair. Keeping three values avoids over-specification while covering all real scenarios.

**Alternative considered:** Numeric confidence per step — rejected because we don't have reliable per-step confidence signals yet. Discrete attribution is truthful; numeric would be fabricated.

### D4: Integrity status computation is a pure function of `fallback_used`

**Decision:** `status` is computed as:
- `"healthy"` — all steps used LLM path (no fallbacks)
- `"partial_degraded"` — at least one fallback, but not all
- `"full_degraded"` — all steps used fallback

**Why:** This is deterministic, testable, and maps directly to the `fallback_used` dict. No LLM call, no scoring service dependency, no behavior history needed.

### D5: Scoring/rerank bugs fixed inline, not as separate change

**Decision:** The 3 runtime correctness fixes (type mismatch, per-item mapping, lazy-loading) are included in this change because they are prerequisites for scoring to appear in `decision_source`. Without these fixes, scoring always falls back, making integrity reporting inaccurate.

## Risks / Trade-offs

- **[Risk] `decision_integrity` field grows over time** → Mitigate by keeping it flat (4 fields max) and not nesting behavioral confidence. Future extensions go in a separate field.
- **[Risk] Frontend team sees unused field in API** → Mitigate by documenting it as internal-first in the API schema description.
- **[Risk] `fallback_used` dict may have missing keys** → Mitigate by using `.get()` with defaults when building integrity response. Never let missing tracking crash the response.
