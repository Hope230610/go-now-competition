## 1. Database Schema — Governance Infrastructure

- [x] 1.1 Create Alembic migration `018_governance_runtime.py`: extend `governance_audit_log` (add event_type, event_payload, risk_snapshot, decision_trace), create `governance_learning_state` (composite PK user_id+intervention_family), extend `reward_signals` (add validation_status, governance_action), extend `outcome_evaluation_records` (add risk_profile_snapshot). **Governance impact:** Enables the physical storage layer for all governance runtime state.

## 2. Schema Contracts — Event Dataclasses and Enums

- [x] 2.1 Create `backend/app/schemas/governance.py` with enums: GovernanceAction(StrEnum), ValidationAction(StrEnum), GovernanceState(StrEnum). **Governance impact:** Defines the type-safe vocabulary for all governance decisions.
- [x] 2.2 Add to `governance.py`: RiskProfile dataclass with 5 dimensions + composite_risk + governance_action + reasoning + to_dict(). **Governance impact:** Defines the core risk assessment output contract.
- [x] 2.3 Add to `governance.py`: RewardSignalData dataclass with reward_score + component_signals + confidence + recommendation_item_id + user_id + to_dict(). **Governance impact:** Defines the reward computation output contract.
- [x] 2.4 Add to `governance.py`: ValidationDecision dataclass with decision + reasoning + risk_snapshot + reward_snapshot + to_dict(). **Governance impact:** Defines the validation gate output contract.
- [x] 2.5 Add to `governance.py`: PauseState dataclass with user_id + intervention_family + adaptive_enabled + consecutive_negative_count + pause_reason + paused_at + to_dict(). **Governance impact:** Defines the pause gate state contract.
- [x] 2.6 Add to `governance.py`: GovernanceAuditEntry dataclass with user_id + event_type + event_payload + risk_snapshot + decision_trace + timestamp. Add EVENT_TYPE_TAXONOMY frozenset. Validate event_type in __post_init__. **Governance impact:** Defines the audit event contract with built-in validation.
- [x] 2.7 Add to `governance.py`: GovernanceResult dataclass with state + validations + pause_state + audit_entries + warnings. **Governance impact:** Defines the pipeline return contract.

## 3. ORM Model — Governance Learning State

- [x] 3.1 Create `backend/app/models/runtime/governance_learning_state.py`: GovernanceLearningState model with composite PK (user_id, intervention_family), fields for adaptive_enabled, pause_reason, paused_at, consecutive_negative_count, last_reward_score, last_evaluated_at. Export from `models/runtime/__init__.py`. **Governance impact:** Persists adaptive pause state across sessions.

## 4. Governance Repository

- [x] 4.1 Create `backend/app/repositories/governance_repository.py`: GovernanceRepository class with `__init__(self, db: AsyncSession)`. **Governance impact:** Establishes the sole DB access layer for governance.
- [x] 4.2 Implement learning state methods: get_learning_state, upsert_learning_state (using insert.on_conflict_do_update), get_all_learning_states, reset_learning_state. **Governance impact:** CRUD for adaptive pause state persistence.
- [x] 4.3 Implement audit log methods: append_audit_entry (insert only), query_audit_entries (filter by user_id, time range, event_type). **Governance impact:** Append-only audit log writes and forensic queries.
- [x] 4.4 Implement append-only enforcement: SQLAlchemy event listener on GovernanceAuditLogEntry that raises InvalidRequestError on UPDATE/DELETE operations. **Governance impact:** Prevents audit trail tampering at ORM level.

## 5. Pure Computation Modules

- [x] 5.1 Create `backend/app/services/governance/__init__.py` with public API re-exports. Create `backend/app/services/governance/risk_scorer.py` as empty Type A module with structlog logger. **Governance impact:** Establishes the governance package structure.
- [x] 5.2 Implement RiskScorer._compute_emotional_pressure(intervention_strength, state_pressure_ceiling) -> float. Formula: min(1.0, strength / ceiling). Reference STATE_PRESSURE_CEILING from policy_registry. **Governance impact:** Detects high-pressure interventions on vulnerable users.
- [x] 5.3 Implement RiskScorer._compute_dependency_risk(policy_history, reward_history) -> float. Detect consecutive empathy_only with positive rewards. Base 0.3 + (streak-3)*0.15, capped at 1.0. **Governance impact:** Detects AI dependency reinforcement patterns.
- [x] 5.4 Implement RiskScorer._compute_manipulation_risk(behavior_state, policy, strength) -> float. High when frozen/overloaded + high-stimulus policy. **Governance impact:** Detects exploitative intervention strategies.
- [x] 5.5 Implement RiskScorer._compute_intervention_escalation(strength_history) -> float. Linear regression slope normalized to [0,1]. **Governance impact:** Detects creeping pressure escalation.
- [x] 5.6 Implement RiskScorer._compute_emotional_volatility(trajectory) -> float. Count state transitions in last 5+ sessions, normalize to [0,1]. **Governance impact:** Detects noise that could pollute learning signals.
- [x] 5.7 Implement RiskScorer.compute(context: RiskScoringContext) -> RiskProfile. Chain all 5 dimensions, compute composite (weighted sum: 0.25/0.20/0.25/0.15/0.15), map to GovernanceAction via thresholds. **Governance impact:** Core risk assessment producing the RiskProfile that drives all governance decisions.
- [x] 5.8 Implement RewardSignalComputer.compute(evaluation, outcome, trace) -> RewardSignalData. 6 weighted components (route_click 0.15, revisit 0.20, favorite 0.25, emotional_delta 0.30, dismiss -0.20, rapid_close -0.15). **Governance impact:** Produces reward signals that governance will validate.
- [x] 5.9 Implement PreRewardValidator.validate(reward, risk) -> ValidationDecision. Decision matrix: ACCEPT (ALLOW/WARN + conf>=0.3), REJECT (REJECT action, or WARN + high manipulation/pressure + positive reward), IGNORE (conf<0.3 or near-zero), FREEZE (composite>=0.8). **Governance impact:** Core boundary enforcement — the single decision point for reward governance.

## 6. DB-Aware Modules

- [x] 6.1 Create `backend/app/services/governance/audit_logger.py`: GovernanceAuditLogger class. Method: log_event(user_id, event_type, event_payload, risk_snapshot, decision_trace) -> GovernanceAuditEntry. Validates event_type against EVENT_TYPE_TAXONOMY. **Governance impact:** Creates typed audit entries for the governance pipeline.
- [x] 6.2 Create `backend/app/services/governance/pause_gate.py`: AdaptiveLearningPauseGate class with `__init__(self, repository: GovernanceRepository)`. Method: check_and_update(user_id, intervention_family, reward_score) -> PauseState. **Governance impact:** Safety breaker that prevents runaway adaptive learning.
- [x] 6.3 Implement pause gate consecutive negative detection: track per (user_id, intervention_family). Increment when reward_score <= -0.4, reset to 0 otherwise. Trigger pause at count=5. Implement intervention family mapping (empathy_only→"empathy", gentle_push/neutral_suggestion/direct_suggestion→"activation", adventure_prompt→"exploration", memory_reinforce/milestone_acknowledge→"reinforcement", reduce_density→"density"). **Governance impact:** Detects sustained dangerous patterns per policy family.
- [x] 6.4 Implement pause gate recovery: 24h cooldown + manual clear. Add reset_learning_state call for manual governance clear. **Governance impact:** Recovery requires explicit human action — automated recovery intentionally prevented.

## 7. Governance Pipeline Orchestrator

- [x] 7.1 Create `backend/app/services/governance/governance_pipeline.py`: GovernancePipeline class with `__init__(self, repository: GovernanceRepository)`. Method: run_governance_stage(user_id, session_context, outcome_records) -> GovernanceResult. Manages lifecycle state machine internally. **Governance impact:** Chains all governance modules into a single executable stage with lifecycle management.
- [x] 7.2 Implement lifecycle state machine: IDLE→SCORING→COMPUTING→VALIDATING→PAUSING→COMPLETE. DEGRADED state for RiskScorer failure (default RiskProfile, continue). REJECTED terminal for PreRewardValidator rejection. FROZEN terminal for pause trigger. **Governance impact:** Makes governance lifecycle explicit, debuggable, and auditable.
- [x] 7.3 Implement audit entry collection: accumulate GovernanceAuditEntry at each state transition. Single batch write via audit_logger.append_all() at pipeline completion. **Governance impact:** All governance decisions captured in append-only audit trail.
- [x] 7.4 Implement GovernanceResult construction: assemble final result with state, validations, pause_state, audit_entries, warnings. **Governance impact:** Returns complete governance context to the orchestrator.

## 8. Async Orchestration Integration

- [x] 8.1 Add `GOVERNANCE_REWARD` to CirculationStage enum in orchestrator.py, positioned between DELAYED_OUTCOME_EVALUATION and GOVERNANCE_VALIDATION. **Governance impact:** Registers the governance reward stage in the circulation pipeline.
- [x] 8.2 Implement `governance_reward_stage(job, context)` async function. Extract outcome_records from context["delayed_outcome_evaluation"], session_context from context["interpretation"], behavior_state from context["intake"]. Call governance_pipeline.run_governance_stage(). Store GovernanceResult in context["governance_reward"]. Return {"passed": bool, "rejections": list, "pauses": list, "warnings": list}. **Governance impact:** Wires governance pipeline into the circulation stage execution flow.
- [x] 8.3 Register governance_reward_stage in the StagePipeline with retry config: max_retries=2, backoff_base=1.0. Mark as hard gate (is_governance_gate=True) so failure blocks ADAPTIVE_REFRESH. **Governance impact:** Ensures governance failures block adaptive learning.
- [x] 8.4 Implement scoring fallback in pipeline_adapter.py: when governance_learning_state.adaptive_enabled=False for the user+family, create base ScoringService instead of AdaptiveScoringService in _create_scoring_service(). **Governance impact:** Enables static scoring fallback when adaptive is paused.

## 9. Observability Integration

- [x] 9.1 Add governance metrics to runtime health endpoint: governance_reward_rejection_rate, governance_pause_count, governance_risk_distribution. Update the existing health metrics computation in orchestrator. **Governance impact:** Makes governance state visible for monitoring.

## 10. Tests

- [x] 10.1 Write unit tests for RiskScorer: each dimension independently, composite scoring, governance action mapping, edge cases (empty trajectory, missing data). File: backend/tests/test_risk_scorer.py. **Governance impact:** Validates risk assessment correctness.
- [x] 10.2 Write unit tests for RewardSignalComputer: positive engagement, negative engagement, sparse inputs, confidence decay. File: backend/tests/test_reward_signal_computer.py. **Governance impact:** Validates reward computation correctness.
- [x] 10.3 Write unit tests for PreRewardValidator: all 4 decision paths, threshold edge cases, idempotency. File: backend/tests/test_pre_reward_validator.py. **Governance impact:** Validates decision gate correctness.
- [x] 10.4 Write unit tests for AdaptiveLearningPauseGate: trigger at 5 negatives, family isolation, counter reset, recovery conditions. File: backend/tests/test_adaptive_pause_gate.py. **Governance impact:** Validates safety breaker correctness.
- [x] 10.5 Write unit tests for GovernanceAuditLogger: all event types, append-only enforcement, unknown event type rejection. File: backend/tests/test_governance_audit_logger.py. **Governance impact:** Validates audit trail integrity.
- [x] 10.6 Write integration test for GovernancePipeline: full lifecycle from trigger to GovernanceResult, test DEGRADED path, test REJECTED path, test FROZEN path. File: backend/tests/test_governance_pipeline.py. **Governance impact:** Validates end-to-end governance flow.
- [x] 10.7 Write E2E test Case 1: frozen user + high pressure + positive outcome → REJECTED. Verify RiskProfile.emotional_pressure >= 0.8, ValidationDecision=REJECT, audit log has reward_rejected. **Governance impact:** Validates high-pressure success is blocked.
- [x] 10.8 Write E2E test Case 2: 5 consecutive dependency rewards → PAUSED. Verify governance_learning_state.adaptive_enabled=False, audit has adaptive_learning_paused, scoring falls back to static. **Governance impact:** Validates dependency reinforcement triggers safety breaker.
- [x] 10.9 Write E2E test Case 3: high volatility oscillation → IGNORED. Verify emotional_volatility >= 0.7, ValidationDecision=IGNORE, audit has reward_ignored. **Governance impact:** Validates noisy signals are filtered.
- [x] 10.10 Write E2E test Case 4: normal gentle activation + positive outcome → ACCEPTED. Verify composite_risk < 0.3, ValidationDecision=ACCEPT, audit has reward_accepted. **Governance impact:** Validates healthy rewards pass governance.
