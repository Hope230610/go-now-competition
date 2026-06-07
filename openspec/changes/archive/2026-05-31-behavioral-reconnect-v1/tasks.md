## 1. Data Layer — Migration & Models

- [x] 1.1 Alembic migration: Add 4 nullable columns to `action_sessions` table (`reconnect_required` bool default true, `last_active_at` datetime, `pending_intervention` nullable string, `resume_priority` nullable float). No data backfill needed. Governance: no policy impact, schema-only change.
- [x] 1.2 Alembic migration: Create `outcome_evaluation_records` table (session_id FK, user_id FK, completion_level int 0-3, reflection_score nullable float, emotion_delta nullable float, intervention_count int default 0, reentry_count int default 0, evaluation_time datetime, confidence float, metadata_ JSONB). Governance: new data collection, privacy review needed for emotion_delta.
- [x] 1.3 Alembic migration: Create `reality_calibration_records` table (user_id FK, week_start date, comfort_score float, activation_score float, divergence_detected bool, calibration_window int). Governance: new per-user analytics, no cross-user data sharing.
- [x] 1.4 Update `ActionSession` model (`backend/app/models/behavior/action_session.py`) with new columns and default values. Add `last_active_at` auto-update on state transitions.
- [x] 1.5 Create `OutcomeEvaluationRecord` model (`backend/app/models/behavior/outcome_evaluation.py`) with table args, indexes on (user_id, evaluation_time), and relationship to ActionSession.
- [x] 1.6 Create `RealityCalibrationRecord` model (`backend/app/models/behavior/reality_calibration.py`) with table args and unique index on (user_id, week_start).
- [x] 1.7 Update `backend/app/models/behavior/__init__.py` to export new models.

## 2. Backend — Behavioral Re-entry Engine

- [x] 2.1 Create `backend/app/services/behavior/reentry_engine.py` — core function `get_unresolved_sessions(user_id, db)` that queries active ActionSessions (state in NAVIGATING/DEPARTED/ARRIVED, <24h old) ordered by resume_priority. Governance: read-only query, no policy impact.
- [x] 2.2 Add resume priority computation logic: P0 = ARRIVED without reflection, P1 = NAVIGATING >10min, P2 = any active >2h. Include dismissal count check (suppress after 3 dismissals).
- [x] 2.3 Add re-entry prompt dismissal tracking — update `metadata_` JSONB on ActionSession with `reentry_dismissal_count` field. Function: `record_reentry_dismissal(session_id, db)`.
- [x] 2.4 Create `backend/app/api/v1/reentry.py` — `GET /api/v1/action/reentry/{user_id}` endpoint returning unresolved sessions with pending interventions, place context, and priority. Governance: user-scoped endpoint, no cross-user data exposure.
- [x] 2.5 Register reentry router in `backend/app/api/v1/__init__.py`.

## 3. Backend — Deferred Intervention Scheduler

- [x] 3.1 Create `backend/app/services/behavior/intervention_scheduler.py` — `evaluate_active_sessions(db)` function that iterates active ActionSessions and applies timing rules from `action_intervention.py`. Sets `pending_intervention` and `resume_priority` fields. Governance: writes to ActionSession, respects pressure ceiling and silence conditions.
- [x] 3.2 Add scheduler idempotency — skip sessions where `pending_intervention` is already set (unless consumed or expired).
- [x] 3.3 Add intervention copy generation — function `generate_intervention_copy(intervention_type, place_name, time_elapsed)` producing copy text per tone constraints (gentle for departure, non-guilt for abandonment, warm for reflection).
- [x] 3.4 Register scheduler task in `CirculationJobQueue` as a recurring 60-second job. Ensure non-blocking: scheduler must not delay event processing jobs.
- [x] 3.5 Add scheduler observability — log scheduler tick results (sessions evaluated, interventions set, sessions skipped) via structlog.

## 4. Backend — Outcome Evaluation Engine

- [x] 4.1 Create `backend/app/services/behavior/outcome_evaluator.py` — `create_outcome_record(session_id, action_state, db)` function. Sets completion_level based on state (0=no_action, 1=departed, 2=arrived, 3=reflected). Governance: new data creation, per-user isolated.
- [x] 4.2 Add emotion_delta computation — `compute_emotion_delta(action_session, next_session)` function. Finds user's next EmotionSession within 48h, computes valence difference. Returns (delta, confidence) tuple.
- [x] 4.3 Add delayed evaluation trigger — integrate with `InterventionScheduler` to create OutcomeEvaluationRecord at 24h post-recommendation for sessions that haven't been evaluated yet.
- [x] 4.4 Add sparse feedback fallback — `get_effective_outcome_confidence(user_id, db)` function. Returns 0.5 multiplier when <30% of sessions have emotion_delta data.
- [x] 4.5 Wire OutcomeEvaluationRecord creation into action state transition flow — when ActionSession transitions to ARRIVED/ABANDONED/REFLECTED, trigger record creation/update.

## 5. Backend — Reality Calibration Engine

- [x] 5.1 Create `backend/app/services/behavior/reality_calibrator.py` — `compute_weekly_scores(user_id, week_start, db)` function. Computes comfort_score from engagement signals and activation_score from behavioral outcomes. Governance: per-user isolated, minimum 30 sessions required.
- [x] 5.2 Add divergence detection — `detect_divergence(user_id, db)` function. Checks 3+ consecutive weekly windows for comfort↑ + activation↓ trend. Sets `comfort_loop_risk` flag.
- [x] 5.3 Add divergence response — when `comfort_loop_risk` is true, increase action_weight by 0.1 in InterventionDial calibration (bounded by policy ceiling). Modify `backend/app/services/behavior/intervention_dial.py` to accept reality calibration context.
- [x] 5.4 Add weekly calibration task — register in CirculationJobQueue as weekly job. Creates RealityCalibrationRecord per active user.
- [x] 5.5 Add calibration minimum threshold check — skip users with <30 completed sessions.

## 6. Frontend — Resume Card Component

- [x] 6.1 Create `go_now_frontend/src/components/ResumeCard.tsx` — component displaying unresolved session with place name, time since action, and re-entry prompt text. Shows at top of Home.tsx.
- [x] 6.2 Add re-entry API call — `fetchReentrySessions(userId)` in `apiService.ts` calling `GET /api/v1/action/reentry/{user_id}`.
- [x] 6.3 Integrate ResumeCard into Home.tsx — fetch re-entry sessions on app mount, render ResumeCard if unresolved sessions exist. ResumeCard actions: "去看看" (navigate to session), "不了" (dismiss with dismissal count increment).
- [x] 6.4 Add Resume Card dismissal API — `dismissReentry(sessionId)` calling `POST /api/v1/action/{sessionId}/reentry/dismiss`.

## 7. Frontend — Reflection Prompt Component

- [x] 7.1 Create `go_now_frontend/src/components/ReflectionPrompt.tsx` — emotional self-report UI with options: 开心 / 一般 / 没感觉 / 更累, plus optional text input and skip button.
- [x] 7.2 Integrate ReflectionPrompt into Result.tsx — show after arrival confirmation. Also show via ResumeCard when re-entry has P0 (reflection pending) session.
- [x] 7.3 Wire reflection submission to existing `submitReflection()` API call in apiService.ts.
- [x] 7.4 Add reflection prompt styling — match existing design system (TailwindCSS), gentle/curious tone per spec, non-blocking layout.

## 8. Integration & Testing

- [x] 8.1 Unit tests for re-entry engine — test priority ordering, dismissal suppression, stale session exclusion. Create in `backend/tests/test_reentry_engine.py`.
- [x] 8.2 Unit tests for intervention scheduler — test timing rule evaluation, idempotency, silence conditions, copy generation. Create in `backend/tests/test_intervention_scheduler.py`.
- [x] 8.3 Unit tests for outcome evaluator — test completion level scoring, emotion delta computation, sparse feedback fallback. Create in `backend/tests/test_outcome_evaluator.py`.
- [x] 8.4 Unit tests for reality calibrator — test comfort/activation score computation, divergence detection, minimum threshold. Create in `backend/tests/test_reality_calibrator.py`.
- [x] 8.5 Integration test: Full reconnect flow — create ActionSession → simulate user leaving → scheduler ticks → user returns → re-entry prompt → reflection → outcome evaluation → calibration update. Create in `backend/tests/test_reconnect_flow_integration.py`.
- [x] 8.6 Verify zero impact on existing pipeline — run existing test suite to confirm no regressions in emotion → recommendation flow.
