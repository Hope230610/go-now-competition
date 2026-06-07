## 1. Database Models & Migrations

- [x] 1.1 Create Alembic migration for `recovery_cycle_profiles` table (user_id, recovery_velocity, recovery_duration, relapse_interval, stabilization_window, resilience_score, session_pair_count, confidence, last_updated_at). Governance: stores behavioral recovery data — subject to deletion/decay guarantees.
- [x] 1.2 Create Alembic migration for `longitudinal_preference_states` table (user_id, signal_key, timescale [session/short/medium/long], value, confidence, observation_count, last_updated_at, decay_rate, derived_from). Governance: stores multi-timescale behavioral preferences — subject to per-user isolation.
- [x] 1.3 Create Alembic migration for `temporal_behavior_profiles` table (user_id, time_of_day_matrix JSONB, day_of_week_matrix JSONB, session_frequency, active_hours JSONB, confidence, last_updated_at). Governance: stores time-based behavioral patterns — subject to deletion guarantees.
- [x] 1.4 Create Alembic migration for `outcome_evaluation_records` table (recommendation_id, user_id, evaluation_time, emotion_delta, behavioral_completion, stabilization_signal, confidence, evaluation_window). Governance: stores recommendation outcome data — subject to per-user isolation.
- [x] 1.5 Create Alembic migration for `reality_calibration_records` table (user_id, calibration_time, predicted_vs_actual JSONB, calibration_score, divergence_alerts JSONB). Governance: stores reality alignment data — append-only audit trail.
- [x] 1.6 Create Alembic migration for `governance_audit_log` extended table (user_id, signal_key, creation_rationale, usage_context, enforcement_point, timestamp). Governance: mandatory audit trail for all longitudinal signal operations.

## 2. Data Models & Schemas

- [x] 2.1 Create `RecoveryCycleProfile` SQLAlchemy model in `backend/app/models/runtime/` with all fields from spec. Include relationship to UserBehaviorState.
- [x] 2.2 Create `LongitudinalPreferenceState` SQLAlchemy model in `backend/app/models/runtime/` with composite unique constraint on (user_id, signal_key, timescale).
- [x] 2.3 Create `TemporalBehaviorProfile` SQLAlchemy model in `backend/app/models/runtime/` with JSONB columns for matrix data.
- [x] 2.4 Create `OutcomeEvaluationRecord` SQLAlchemy model in `backend/app/models/runtime/` with foreign key to recommendation_items.
- [x] 2.5 Create `RealityCalibrationRecord` SQLAlchemy model in `backend/app/models/runtime/` with append-only semantics.
- [x] 2.6 Create `GovernanceAuditLogEntry` SQLAlchemy model in `backend/app/models/runtime/` for longitudinal governance enforcement.
- [x] 2.7 Create Pydantic schemas in `backend/app/schemas/runtime.py` for all new models: request/response types, internal computation types.

## 3. Recovery Cycle Engine

- [x] 3.1 Create `backend/app/services/recovery_cycle/` module with `session_pair_analyzer.py` — computes emotion_delta, state_category, time_gap between consecutive sessions. Governance: only processes user's own sessions (per-user isolation).
- [x] 3.2 Implement `recovery_velocity.py` — EMA of positive emotion_deltas with α=0.3, capped at 0.8, minimum 3 pairs required. Governance: no overfitting prevention, confidence gating at 0.3.
- [x] 3.3 Implement `relapse_tracker.py` — tracks intervals between positive and negative states, EMA of last 5 intervals. Governance: does not infer "relapse risk" or clinical patterns.
- [x] 3.4 Implement `stabilization_detector.py` — detects consecutive sessions with variance < 0.15, tracks window duration. Governance: treats stabilization as behavioral, not clinical.
- [x] 3.5 Implement `resilience_scorer.py` — computes ratio of successful recoveries to total recovery attempts from negative state. Governance: score is behavioral metric, not psychological assessment.
- [x] 3.6 Implement `recovery_profile_manager.py` — creates/updates RecoveryCycleProfile, applies decay (30d half-life for velocity/resilience, 60d for relapse/stabilization), enforces minimum 3 session pairs. Governance: all operations logged to governance audit trail.

## 4. Longitudinal Preference Memory

- [x] 4.1 Create `backend/app/services/longitudinal_preference/` module with `timescale_manager.py` — manages four timescales (session/short/medium/long) with independent EMA α values (session=1.0, short=0.4, medium=0.2, long=0.1). Governance: per-user isolation enforced.
- [x] 4.2 Implement `cross_timescale_checker.py` — detects contradictions when short/long diverge by >0.4, applies 0.7 dampening factor, logs contradictions. Governance: contradiction logging is append-only.
- [x] 4.3 Implement `longitudinal_profile_composer.py` — composes PreferenceProfile from multi-timescale states using weights (session=0.1, short=0.3, medium=0.35, long=0.25) weighted by confidence. Governance: composition is deterministic, no hidden weighting.
- [x] 4.4 Implement `anomaly_detector.py` — flags value shifts >0.5 within 7 days, reduces confidence ×0.5, requires 3 confirming observations to restore. Governance: anomaly detection is logged for audit.
- [x] 4.5 Implement `identity_mutable_guard.py` — ensures long-term signals are labeled as tendencies not identity, all signals subject to decay, user can override via recent behavior. Governance: prevents identity locking.

## 5. Temporal Intelligence

- [x] 5.1 Create `backend/app/services/temporal_intelligence/` module with `time_of_day_learner.py` — maintains 24-slot vector updated via EMA α=0.2, normalized to sum=1.0. Governance: per-user isolation, no cross-user temporal inference.
- [x] 5.2 Implement `day_of_week_learner.py` — maintains 7-slot vector updated via EMA α=0.15. Governance: same isolation requirements.
- [x] 5.3 Implement `session_frequency_tracker.py` — computes sessions/week over 30d, daily EMA update α=0.1. Governance: frequency data is behavioral, not engagement metric.
- [x] 5.4 Implement `temporal_weight_applicator.py` — applies weight multiplier (1.0-1.2 for active hours, 0.8-1.0 for inactive) to scoring. Governance: weight is advisory, not mandatory override.
- [x] 5.5 Implement `temporal_drift_handler.py` — handles pattern drift via 30d half-life EMA decay, prevents stale patterns from dominating. Governance: drift handling is logged.
- [x] 5.6 Implement `cold_start_handler.py` — returns neutral weight 1.0 for users without TemporalBehaviorProfile (<10 sessions), dampened weight for low-confidence profiles. Governance: cold start is deterministic.

## 6. Behavioral Outcome Learning

- [x] 6.1 Create `backend/app/services/outcome_learning/` module with `outcome_evaluator.py` — creates OutcomeEvaluationRecord at 24h and 7d evaluation windows. Governance: evaluation is "associated with" not "caused by" — no causal claims.
- [x] 6.2 Implement `emotion_outcome_scorer.py` — computes emotion_delta × stabilization_multiplier for outcome scoring. Governance: score is aggregate evidence, not individual recommendation effectiveness.
- [x] 6.3 Implement `behavioral_completion_detector.py` — detects visit within 48h as completion, tracks independently from emotional outcome. Governance: completion is behavioral signal, not engagement optimization.
- [x] 6.4 Implement `outcome_confidence_decay.py` — applies confidence decay based on follow-up session timing (1.0 at 24h, 0.7 at 48h, 0.4 at 7d, 0.0 if no session). Governance: confidence decay is deterministic.
- [x] 6.5 Implement `sparse_feedback_handler.py` — falls back to engagement signals with ×0.5 confidence when <30% recommendations have outcome evaluations. Governance: fallback is transparent, logged in metadata.
- [x] 6.6 Implement `outcome_preference_bridge.py` — feeds outcome scores as evidence to longitudinal preference system. Governance: no individual-type effectiveness ranking, only aggregate weight adjustments.

## 7. Reality Alignment

- [x] 7.1 Create `backend/app/services/reality_alignment/` module with `reality_calibrator.py` — creates weekly RealityCalibrationRecord comparing predicted vs actual behavior. Governance: calibration is per-user, append-only.
- [x] 7.2 Implement `correction_signal_processor.py` — treats dismissals, negative feedback, and abandonment as ground truth overriding longitudinal predictions. Governance: user corrections always win — prevents system from overriding user intent.
- [x] 7.3 Implement `divergence_handler.py` — applies accelerated confidence decay proportional to divergence magnitude, triggers signal reset after 3 consecutive low calibrations (<0.2). Governance: reset is logged, user data is not silently lost.
- [x] 7.4 Implement `loop_detector.py` — detects self-reinforcing loops via system-initiated vs organic interaction ratio, dampens confidence when loop detected. Governance: loop detection prevents addictive recommendation patterns.
- [x] 7.5 Implement `uncertainty_scorer.py` — maintains uncertainty score per signal, reduces signal weight when uncertainty >0.7. Governance: uncertainty is transparent, logged in scoring metadata.
- [x] 7.6 Implement `behavioral_verifier.py` — monthly verification that personalization outperforms baseline, dampens longitudinal influence if underperforming. Governance: verification prevents self-reinforcing hallucinated learning.

## 8. Governance v2 Integration

- [x] 8.1 Extend existing governance enforcement to cover longitudinal signal creation — reject prohibited dimensions (depression_severity, anxiety_level, etc.). Governance: enforcement is at creation point.
- [x] 8.2 Extend governance enforcement to scoring pipeline — intercept prohibited signals that bypass creation checks. Governance: enforcement is at usage point.
- [x] 8.3 Implement mandatory audit trail for all longitudinal operations — signal creation, usage, modification, deletion. Governance: audit trail is append-only, cannot be modified or deleted.
- [x] 8.4 Extend signal deletion to cover all longitudinal data — LongitudinalPreferenceState, RecoveryCycleProfile, TemporalBehaviorProfile, OutcomeEvaluationRecord, RealityCalibrationRecord. Governance: deletion must complete within 24h, logged.
- [x] 8.5 Implement governance validation endpoint for admin inspection — list all longitudinal signals for a user, verify no prohibited dimensions exist, export audit trail. Governance: validation is read-only, admin-only.

## 9. Integration with Existing Pipeline

- [x] 9.1 Integrate recovery cycle data into adaptive scoring — use recovery_velocity and resilience_score to weight environment recommendations. Governance: recovery data usage logged in scoring metadata.
- [x] 9.2 Integrate longitudinal preference states into PreferenceProfile composition — replace single-timescale PreferenceSignal with multi-timescale LongitudinalPreferenceState. Governance: composition weights are transparent.
- [x] 9.3 Integrate temporal weights into scoring pipeline — apply temporal_weight_applicator output as multiplier. Governance: temporal weight is advisory.
- [x] 9.4 Integrate outcome learning into preference signal updates — outcome scores provide evidence for environment/activity affinity signals. Governance: no causal claims in outcome attribution.
- [x] 9.5 Integrate reality alignment into scoring — reality calibration score modulates longitudinal signal influence. Governance: reality alignment prevents self-reinforcing loops.
- [x] 9.6 Wire async job triggers — session completion triggers longitudinal state updates, recovery analysis, temporal profile updates. Governance: async jobs are idempotent, no duplicate processing.

## 10. Observability & API

- [x] 10.1 Add observability endpoints for admin: GET longitudinal profile summary (recovery cycle, temporal, outcome stats). Governance: admin-only, no PII exposure beyond necessary.
- [x] 10.2 Add observability endpoint for governance audit: GET governance audit log filtered by user/date/signal_key. Governance: append-only, read-only access.
- [x] 10.3 Add runtime metrics for longitudinal system — track signal confidence distribution, contradiction rate, reality calibration scores, outcome evaluation coverage. Governance: metrics are aggregate, no individual user data in metrics.
- [x] 10.4 Update existing observability dashboard to include longitudinal system health indicators. Governance: dashboard access is admin-only.

## 11. Testing & Validation

- [x] 11.1 Write unit tests for recovery cycle engine — session pair analysis, velocity computation, relapse tracking, stabilization detection, resilience scoring, decay, confidence gating. Governance: verify per-user isolation in all tests.
- [x] 11.2 Write unit tests for longitudinal preference memory — timescale management, cross-timescale contradiction, profile composition, anomaly detection, identity mutable guard. Governance: verify no prohibited signal creation.
- [x] 11.3 Write unit tests for temporal intelligence — time-of-day learning, day-of-week learning, frequency tracking, temporal weighting, drift handling, cold start. Governance: verify per-user isolation.
- [x] 11.4 Write unit tests for outcome learning — evaluation creation, emotion scoring, completion detection, confidence decay, sparse feedback, preference bridge. Governance: verify no causal claims.
- [x] 11.5 Write unit tests for reality alignment — calibration, correction processing, divergence handling, loop detection, uncertainty scoring, verification. Governance: verify user corrections override longitudinal patterns.
- [x] 11.6 Write integration tests for governance v2 — prohibited signal rejection at creation and scoring, audit trail completeness, signal deletion completeness, cross-user isolation. Governance: governance tests are mandatory.
- [x] 11.7 Write integration tests for pipeline integration — recovery/longitudinal/temporal/outcome data flows through scoring correctly, async jobs trigger correctly, cold start fallback works. Governance: verify no data leakage across users.
- [x] 11.8 Write end-to-end test: full longitudinal learning lifecycle — user with 10+ sessions, verify recovery profile evolves, temporal patterns emerge, outcome evaluations occur, reality calibration runs, governance audit trail is complete.
