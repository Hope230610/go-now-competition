## Why

Go Now's pipeline has reached a critical maturity point: it produces valid-looking recommendations on every request, but there is no mechanism to declare *how* that recommendation was formed. `PipelineContext` already tracks `fallback_used`, `errors`, `rerank_applied`, and `raw_outputs` per step — but this data is never consumed, exposed, or used to gate quality. The result is **silent correctness failure**: a fully-fallback pipeline looks identical to a fully-LLM pipeline in the API response. For an AI emotional decision system, this is unacceptable — the product's core value is that the system *truly understands* the user, and we currently cannot verify or declare that.

## What Changes

- **Runtime correctness fixes**: Fix scoring rerank type mismatch, per-item rerank mapping, and lazy-loading async safety in `pipeline_adapter.py`.
- **Tracking completion**: Add `fallback_used` entries for `scoring`, `behavioral_state`, and `constraint_gate` — three steps that currently fail silently with no tracking.
- **Decision Integrity Response**: New `DecisionIntegrityResponse` schema added to `AnalyzeResponse`, containing `status`, `degraded_steps`, `fallback_count`, and `decision_source` per step.
- **Integrity aggregation**: `pipeline_adapter.py` constructs `DecisionIntegrityResponse` from existing `PipelineContext` fields — no new data collection, only consumption.
- **Ignition gate upgrade**: L3 criteria upgraded from "Pipeline Alive" to "Decision Integrity Observable" — requires `decision_integrity` present, `status != full_degraded`, and scoring executed.

## Capabilities

### New Capabilities
- `decision-integrity`: Integrity consumption layer — aggregates existing PipelineContext tracking into a structured response field and runtime gate. Covers: integrity status computation, decision source attribution, degraded step identification, and API exposure.

### Modified Capabilities
- `minimal-scoring`: Scoring rerank failure path now writes `fallback_used["scoring"]` to context. Requirement change: scoring step must participate in integrity tracking.
- `reality_validation`: L3 ignition gate criteria updated to require decision integrity observability, not just pipeline completion.

## Impact

**API**: `AnalyzeResponse` gains optional `decision_integrity` field. Backward-compatible (`None` default).

**Code**: `pipeline_adapter.py` — integrity aggregation logic (~20 lines). `ai_pipeline.py` — 3 missing `fallback_used` assignments. `step_executor.py` — scoring fallback tracking. `schemas/session.py` — new `DecisionIntegrityResponse` model.

**Governance**: `fallback_governance.md` §5 Monitoring section already describes `fallback_used` tracking. This change activates that existing governance intent. No new governance documents needed.

**Runtime**: Zero new layers, zero new abstractions. Pipeline topology unchanged.

**Frontend**: No changes. Field present in API but not consumed by UI.
