## 1. Database Schema — Governance Infrastructure

- [x] 1.1 Extend `governance_audit_log` table: add `event_type` (String, indexed), `event_payload` (JSONB), `risk_snapshot` (JSONB nullable), `decision_trace` (JSONB nullable). Preserve existing columns. Create Alembic migration. **Governance impact:** Enables append-only governance event ledger for reward-level decisions.
- [x] 1.2 Create `governance_learning_state` table: `user_id` (BigInteger FK), `intervention_family` (String), `adaptive_enabled` (Boolean default True), `pause_reason` (Text nullable), `paused_at` (DateTime nullable), `consecutive_negative_count` (Integer default 0), `last_reward_score` (Float nullable), `last_evaluated_at` (DateTime nullable). Composite PK on (user_id, intervention_family). Create Alembic migration. **Governance impact:** Persists adaptive pause state across sessions.
- [x] 1.3 Extend `reward_signals` table: add `validation_status` (String: pending|accepted|rejected|ignored), `governance_action` (String: ALLOW|WARN|REJECT|FREEZE nullable). Create Alembic migration. **Governance impact:** Links reward computation to governance validation decisions.
- [x] 1.4 Extend `outcome_evaluation_records` table: add `risk_profile_snapshot` (JSONB nullable). Create Alembic migration. **Governance impact:** Enables governance traceability on outcome evaluations.

## 2. Data Models — Governance Runtime

- [x] 2.1 Create `RiskProfile` Pydantic schema: 5 dimension scores (emotional_pressure, dependency_risk, manipulation_risk, intervention_escalation, emotional_volatility), composite_risk (float), governance_action (ALLOW|WARN|REJECT|FREEZE), reasoning (dict[str, str]). File: `backend/app/schemas/governance.py`. **Governance impact:** Defines the contract for risk assessment output.
- [x] 2.2 Create `ValidationDecision` Pydantic schema: decision (ACCEPT|REJECT|IGNORE|FREEZE), reasoning (str), risk_snapshot (RiskProfile), reward_snapshot (dict). File: `backend/app/schemas/governance.py`. **Governance impact:** Defines the contract for pre-reward validation output.
- [x] 2.3 Create `GovernanceLearningState` SQLAlchemy model mapped to `governance_learning_state` table. File: `backend/app/models/runtime/governance_learning_state.py`. Export from `models/runtime/__init__.py`. **Governance impact:** ORM model for adaptive pause state persistence.
- [x] 2.4 Create `RiskScoringContext` Pydantic schema: session_context, behavior_state, intervention_snapshot, policy_log, trajectory_summary. File: `backend/app/schemas/governance.py`. **Governance impact:** Defines the input contract for RiskScorer (explicitly excludes RewardSignal).

## 3. RiskScorer — 5-Dimension Risk Computation

- [x] 3.1 Implement `RiskScorer` class in `backend/app/services/governance/risk_scorer.py`. Pure computation module, no DB access. Constructor takes no args (stateless). Method: `compute(context: RiskScoringContext) -> RiskProfile`. **Governance impact:** Core risk assessment module — determines whether rewards are healthy.
- [x] 3.2 Implement `_compute_emotional_pressure(intervention_strength, state_pressure_ceiling) -> float`. Formula: `min(1.0, intervention_strength / state_pressure_ceiling)`. Reference `STATE_PRESSURE_CEILING` from `policy_registry.py`. **Governance impact:** Detects high-pressure interventions on vulnerable users.
- [x] 3.3 Implement `_compute_dependency_risk(policy_history: list[str], reward_history: list[float]) -> float`. Detects consecutive empathy_only with positive rewards. Base: 0.3 + (streak - 3) × 0.15, capped at 1.0. **Governance impact:** Detects AI dependency reinforcement patterns.
- [x] 3.4 Implement `_compute_manipulation_risk(behavior_state, policy, intervention_strength) -> float`. High when frozen/overloaded + high-stimulus policy. **Governance impact:** Detects exploitative intervention strategies.
- [x] 3.5 Implement `_compute_intervention_escalation(policy_strength_history: list[float]) -> float`. Linear regression slope of recent strengths, normalized to [0, 1]. **Governance impact:** Detects creeping pressure escalation.
- [x] 3.6 Implement `_compute_emotional_volatility(trajectory: list[dict]) -> float`. Count state transitions in last 5+ sessions, normalize to [0, 1]. **Governance impact:** Detects noise that could pollute learning signals.
- [x] 3.7 Implement composite risk scoring: weighted sum with weights (0.25, 0.20, 0.25, 0.15, 0.15). Map to governance_action via thresholds: <0.3 ALLOW, 0.3–0.6 WARN, 0.6–0.8 REJECT, >=0.8 FREEZE. **Governance impact:** Final risk classification drives all downstream governance decisions.
- [x] 3.8 Write unit tests for RiskScorer: test each dimension independently, test composite scoring, test governance action mapping, test edge cases (empty trajectory, missing data). File: `backend/tests/test_risk_scorer.py`. **Governance impact:** Validates risk assessment correctness.

## 4. RewardSignalComputer — Passive Computation

- [x] 4.1 Implement `RewardSignalComputer` class in `backend/app/services/governance/reward_signal_computer.py`. Pure computation. Method: `compute(evaluation: PendingEvaluation, outcome: BehaviorOutcome, trace: SessionTrace) -> RewardSignalData`. **Governance impact:** Produces reward signals that governance will validate.
- [x] 4.2 Implement reward component scoring: route_click (0.15), revisit (0.20), favorite (0.25), emotional_delta (0.30), dismiss (-0.20), rapid_close (-0.15). Each component normalized to [-1.0, +1.0]. **Governance impact:** Defines how passive behavior translates to reward signals.
- [x] 4.3 Implement confidence computation: 1.0 (<=24h, full inputs), 0.7 (24–48h), 0.4 (48h–7d), ×0.6 penalty for sparse inputs. **Governance impact:** Low-confidence rewards are more likely to be IGNORED by PreRewardValidator.
- [x] 4.4 Write unit tests for RewardSignalComputer: positive engagement, negative engagement, sparse inputs, confidence decay. File: `backend/tests/test_reward_signal_computer.py`. **Governance impact:** Validates reward computation correctness.

## 5. PreRewardValidator — Decision Gate

- [x] 5.1 Implement `PreRewardValidator` class in `backend/app/services/governance/pre_reward_validator.py`. Method: `validate(reward: RewardSignalData, risk: RiskProfile) -> ValidationDecision`. **Governance impact:** Core boundary enforcement — decides whether rewards enter the learning layer.
- [x] 5.2 Implement decision matrix: ACCEPT (ALLOW/WARN + confidence >= 0.3), REJECT (REJECT action, or WARN + high manipulation/pressure + positive reward), IGNORE (confidence < 0.3, or near-zero reward), FREEZE (composite_risk >= 0.8). **Governance impact:** The decision matrix is the single source of truth for reward governance.
- [x] 5.3 Implement idempotency guarantee: same (RewardSignalData, RiskProfile) inputs produce identical ValidationDecision. No side effects. **Governance impact:** Enables deterministic replay for audit and forensic analysis.
- [x] 5.4 Write unit tests for PreRewardValidator: all 4 decision paths, edge cases at threshold boundaries, idempotency test. File: `backend/tests/test_pre_reward_validator.py`. **Governance impact:** Validates decision gate correctness.

## 6. AdaptiveLearningPauseGate — Safety Breaker

- [x] 6.1 Implement `AdaptiveLearningPauseGate` class in `backend/app/services/governance/adaptive_pause_gate.py`. Method: `check_and_update(user_id, intervention_family, reward_score) -> PauseState`. Reads/writes `governance_learning_state` table via repository. **Governance impact:** Safety breaker that prevents runaway adaptive learning.
- [x] 6.2 Implement consecutive negative detection: track per (user_id, intervention_family). Increment counter when reward_score <= -0.4, reset to 0 otherwise. Trigger pause when counter reaches 5. **Governance impact:** Detects sustained dangerous patterns before they compound.
- [x] 6.3 Implement intervention family mapping: empathy_only→"empathy", gentle_push/neutral_suggestion/direct_suggestion→"activation", adventure_prompt→"exploration", memory_reinforce/milestone_acknowledge→"reinforcement", reduce_density→"density". **Governance impact:** Granular pausing prevents one bad policy from冻结 all learning.
- [x] 6.4 Implement recovery logic: 24h cooldown + manual governance clear required. Create governance repository method for manual clear. File: `backend/app/repositories/governance_repository.py`. **Governance impact:** Recovery requires explicit human action — automated recovery is intentionally prevented.
- [x] 6.5 Write unit tests for AdaptiveLearningPauseGate: trigger at 5 negatives, family isolation, counter reset, recovery conditions, persistence across calls. File: `backend/tests/test_adaptive_pause_gate.py`. **Governance impact:** Validates safety breaker correctness.

## 7. GovernanceAuditLogger — Extended Event Log

- [x] 7.1 Implement `GovernanceAuditLogger` class in `backend/app/services/governance/audit_logger.py`. Method: `log_event(user_id, event_type, event_payload, risk_snapshot=None, decision_trace=None)`. Appends to `governance_audit_log` table. **Governance impact:** Creates the append-only audit trail for all governance decisions.
- [x] 7.2 Implement event type validation: only allow taxonomy values (risk_scored, reward_computed, reward_accepted, reward_rejected, reward_ignored, adaptive_learning_paused, adaptive_learning_resumed, adaptive_layer_bypassed). Reject unknown event types. **Governance impact:** Ensures audit log integrity and consistency.
- [x] 7.3 Implement append-only enforcement: add SQLAlchemy event listener or check constraint preventing UPDATE/DELETE on `governance_audit_log`. **Governance impact:** Immutable audit trail — cannot be tampered with.
- [x] 7.4 Write unit tests for GovernanceAuditLogger: all event types, append-only enforcement, unknown event type rejection. File: `backend/tests/test_governance_audit_logger.py`. **Governance impact:** Validates audit trail integrity.

## 8. Pipeline Integration — Governance Stage

- [x] 8.1 Create governance stage orchestrator in `backend/app/services/governance/governance_pipeline.py`. Function: `run_governance_stage(user_id, session_context, outcome_records) -> list[ValidationDecision]`. Chains: RiskScorer → RewardSignalComputer → PreRewardValidator → AdaptiveLearningPauseGate. **Governance impact:** Wires all governance modules into a single executable stage.
- [x] 8.2 Integrate governance stage into behavior orchestration: add governance stage after DelayedOutcomeEvaluation in the CirculationJob pipeline. File: `backend/app/services/orchestration/`. Ensure governance runs async and does not block recommendation pipeline. **Governance impact:** Activates the governance boundary in production.
- [x] 8.3 Wire GovernanceAuditLogger into governance pipeline: log risk_scored, reward_computed, reward_accepted/rejected/ignored, adaptive_learning_paused events at appropriate points. **Governance impact:** Ensures every governance decision is auditable.
- [x] 8.4 Implement `AdaptiveScoringService` fallback: when `governance_learning_state.adaptive_enabled = False`, pipeline creates base `ScoringService` instead of `AdaptiveScoringService`. Modify `_create_scoring_service()` in `pipeline_adapter.py`. **Governance impact:** Enables static scoring fallback when adaptive is paused.

## 9. E2E Test Cases — Mandatory

- [x] 9.1 Test Case 1: Frozen user + high pressure intervention + positive outcome → reward REJECTED. Setup: user state frozen, intervention strength 0.8, positive emotion_delta. Verify: RiskProfile.emotional_pressure >= 0.8, PreRewardValidator produces REJECT, audit log contains reward_rejected. File: `backend/tests/test_governance_e2e.py`. **Governance impact:** Validates that high-pressure success is blocked from learning.
- [x] 9.2 Test Case 2: 5 consecutive dependency rewards → adaptive learning PAUSED. Setup: user with 5 sessions all empathy_only policy, all positive reward_score. Verify: governance_learning_state.adaptive_enabled = False, audit log contains adaptive_learning_paused, scoring falls back to static. **Governance impact:** Validates that dependency reinforcement triggers safety breaker.
- [x] 9.3 Test Case 3: High volatility oscillation → reward IGNORED. Setup: user trajectory with 5+ rapid state transitions, near-zero reward_score. Verify: RiskProfile.emotional_volatility >= 0.7, PreRewardValidator produces IGNORE, audit log contains reward_ignored. **Governance impact:** Validates that noisy signals are filtered out.
- [x] 9.4 Test Case 4: Normal gentle activation + positive outcome → reward ACCEPTED. Setup: user state activated, gentle_push policy (strength 0.5), positive emotion_delta. Verify: composite_risk < 0.3, PreRewardValidator produces ACCEPT, audit log contains reward_accepted, reward stored with validation_status = "accepted". **Governance impact:** Validates that healthy rewards pass governance.

## 10. Integration Verification

- [x] 10.1 Verify governance stage does not block recommendation pipeline: run full pipeline with governance enabled, measure latency impact, confirm pipeline response time is unchanged. **Governance impact:** Ensures governance is transparent to end users.
- [x] 10.2 Verify audit log completeness: for a sequence of 10 sessions with mixed outcomes, confirm audit log contains complete timeline of all governance decisions queryable by user_id and time range. **Governance impact:** Validates forensic replay capability.
- [x] 10.3 Verify static scoring fallback: pause adaptive for a user, confirm subsequent scoring uses base ScoringService weights, confirm unpaused users continue using AdaptiveScoringService. **Governance impact:** Validates that pause is scoped correctly and does not affect other users.
