# Production Runtime Kernel: P0 Fixes for Safe User Launch

## Mission

Fix the 5 production-blocking issues discovered during codebase audit. This is a **bug fix + safety hardening** sprint, not architecture redesign.

## Problem Statement

The pipeline's internal safety works correctly, but results leak into a session layer that doesn't understand them:

1. **Crisis response never reaches frontend** — `PipelineResult.crisis_response` exists but `AnalyzeResponse` has no crisis fields; session.py discards the pipeline result.
2. **Crisis state not persisted** — next session starts clean; no cross-session protection.
3. **AI timeout is dead code** — `AI_TIMEOUT_SECONDS=30` stored but never passed to HTTP clients; LLM calls can hang forever.
4. **No economic protection** — unlimited requests, no LLM call budget per session.
5. **Silent degradation** — fallback fires but no metric, no user signal, no log.

## Proposed Solution: Runtime Control Point

One function at the pipeline output boundary that governs all downstream behavior:

```python
resolve_runtime_mode(pipeline_result, safety_state, session_budget)
  -> RuntimeMode(label, allows_persistence, allows_events, status)
```

This replaces scattered `if success` checks with a single control point in `session.py`.

### Key Changes

| Area | Change | ~Lines |
|------|--------|--------|
| `session.py` | Runtime Control Point integration; gated persistence/events | 50 |
| `schemas/session.py` | Add `runtime_mode`, `crisis_resources`, `degraded` to response | 15 |
| `models/emotion_session.py` | Add `llm_call_count`, `budget_exceeded` fields | 10 |
| `ai/client.py` | Wire `AI_TIMEOUT_SECONDS` to actual HTTP timeout; use config in retry | 20 |
| `pipeline_adapter.py` | Add `try/except` around pipeline call; return 503 on failure | 15 |
| `middleware/` | In-memory rate limiter (per device_id, 10/min) | 40 |
| `services/safety_state.py` | New: persist/query crisis state across sessions | 60 |
| Frontend | Handle `runtime_mode=crisis_lock` → hotline screen; `degraded` indicator | 30 |
| POI seed data | 15 entries (5 archetypes × 3 locations) in YAML | 50 |
| Tests | E2E for all P0 flows | 100 |

**Total: ~390 lines changed/added.**

## Governance Impact

This change operates **within** the existing pipeline, not around it. It:
- Does NOT modify the pipeline graph or step ordering
- Does NOT add new pipeline steps
- Does NOT change Spec definitions or YAML configs
- DOES add a control layer at the session service boundary
- DOES fix a bug where crisis data is dropped before reaching the API

**Architecture freeze exception:** This change is classified as a **bug fix + safety hardening**, not an architecture change. The pipeline internals remain frozen.

## Acceptance Criteria

- [ ] Crisis input → `runtime_mode=CRISIS_LOCK` → hotline visible on frontend
- [ ] Subsequent session → safety state persisted → elevated protection
- [ ] Session exceeding LLM budget → `DEGRADED` mode → subtle notice
- [ ] 15+ rapid requests → rate limiter → HTTP 429
- [ ] LLM timeout → fallback triggers → `FALLBACK` mode logged
- [ ] Normal flow → `runtime_mode=NORMAL` + seeded POI in recommendation
- [ ] Crisis session → no fake `recommendation_delivered` event
- [ ] All 8 E2E test scenarios pass
