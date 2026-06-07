# Runtime Ignition: Freeze + Prove

## Mission

This is NOT a design change. This is a constraint protocol.

**Goal:** Prove the system forms a complete, functional loop — Frontend to Backend to Gemini to DB to Frontend.

**Non-goal:** Optimization, decomposition, new features, new runtime layers.

## Phase Freeze Statement

Effective immediately, the following are **BLOCKED** until Ignition completes:

- New Runtime layers or subsystems
- New pipeline steps or pipeline reordering
- New governance documents or governance expansion
- New cognitive models or archetype system changes
- Architecture decomposition or restructuring
- New Spec definitions or spec expansion
- New safety layers or safety system changes

The following are **ALLOWED**:

- Bug fixes required for Ignition
- Environment configuration (.env, docker, migration)
- Wiring fixes (imports, dependencies, connection issues)
- Prompt calibration (tone, wording, output quality)
- Frontend instrumentation (behavioral event tracking)

## Ignition Levels

### L0 — Container Alive

- [ ] `docker-compose up` starts without error
- [ ] API service reports healthy on `/health`
- [ ] PostgreSQL container passes healthcheck

### L1 — Database Alive

- [ ] `alembic upgrade head` completes successfully
- [ ] All 11 tables created (emotion_sessions, emotion_snapshots, emotion_analyses, scenarios, recommendations, recommendation_items, motivation_messages, ai_reasoning_traces, interaction_logs, users, explainability_records)
- [ ] Default anonymous user created on first request

### L2 — API Alive

- [ ] `POST /api/v1/sessions/analyze` returns HTTP 200
- [ ] Request body `{"text": "test"}` produces valid JSON response
- [ ] Response contains: emotion_analysis, scenario_reasoning, recommendations, motivation_message

### L3 — Decision Integrity Observable

- [ ] Gemini API call succeeds (real API key, real model)
- [ ] Emotion analysis output is non-empty and structurally valid
- [ ] Recommendation items contain title, description, reason
- [ ] Motivation message is non-empty
- [ ] Pipeline completes without fallback (or fallback is explicitly tested)
- [ ] DB records created (emotion_analysis, scenario, recommendation, motivation)
- [ ] `decision_integrity` present in API response
- [ ] `decision_integrity.status != "full_degraded"` under normal LLM conditions
- [ ] Scoring rerank executed (`rerank_applied == True` or `fallback_used["scoring"]` tracked)
- [ ] `fallback_count` matches actual fallback usage in logs

### L4 — Full Loop Alive

- [ ] Frontend renders Home page
- [ ] User submits text via frontend form
- [ ] Frontend calls `POST /api/v1/sessions/analyze`
- [ ] Backend processes through full pipeline
- [ ] Response renders on Result page with real recommendation
- [ ] No console errors on frontend
- [ ] No unhandled errors in backend logs

## Pass / Fail Criteria

**PASS:**
- L4 achieved
- 5 consecutive successful E2E runs with different inputs
- No crashes, no unhandled exceptions, no silent failures

**FAIL:**
- Any broken link in the pipeline chain
- Any level fails to complete after reasonable debugging
- Gemini consistently returns errors (configuration issue)

**ESCALATE:**
- If L0-L2 take more than 4 hours combined → reassess project structure
- If L3-L4 take more than 8 hours → reassess pipeline complexity

## Exit Condition

Once L4 is achieved AND pass criteria are met:

1. Move to **Reality Validation** phase (see `openspec/specs/reality_validation.md`)
2. Begin Prompt Calibration Sprint (tone, resonance, activation)
3. Begin Frontend Instrumentation (behavioral event tracking)
4. Begin small-scale user testing (5-10 people)

## Architecture State at Ignition

The system at Ignition time is:

```
backend/
├── app/spec/runtime/ai_pipeline.py      (970 lines — FROZEN)
├── app/spec/runtime/step_executor.py    (696 lines — FROZEN)
├── app/services/pipeline_adapter.py     (401 lines — FROZEN)
├── app/services/session.py              (77 lines — FROZEN)
└── ... all other spec/ files            (~7K LOC — FROZEN)

Total: ~18K LOC Python backend
```

This architecture will NOT be modified until product validity is confirmed.
