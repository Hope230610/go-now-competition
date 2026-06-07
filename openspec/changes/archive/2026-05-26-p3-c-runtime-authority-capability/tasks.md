## 1. Schema Contracts — Capability Model

- [x] 1.1 Add `Capability` StrEnum to `backend/app/schemas/governance.py`: LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION. Add `RUNTIME_STATE` StrEnum: ACTIVE, DEGRADED, SHADOW, FREEZE, RECOVERING, REVALIDATING. **Governance impact:** Defines the typed vocabulary for capability permissions.
- [x] 1.2 Create `CapabilityPermissions` dataclass in `backend/app/schemas/governance.py`: 5 bool fields (all default True), reason (str), risk_snapshot (RiskProfile | None), resolved_at (datetime). Add `all_enabled()` class method and `revoke_all(reason)` method. Add dependency graph logic: revoking LEARN cascades to all, revoking WRITE_POLICY cascades to EXPERIMENT. **Governance impact:** Core data contract for capability propagation.
- [x] 1.3 Create `CapabilityDelta` dataclass: capabilities_changed (dict[Capability, bool]), previous (CapabilityPermissions), current (CapabilityPermissions), reason (str). Used for audit trail of capability transitions. **Governance impact:** Enables audit of every capability change.
- [x] 1.4 Create `RuntimeState` dataclass: state (RUNTIME_STATE), capabilities (CapabilityPermissions), entered_at (datetime), reason (str), recovery_path (str | None). **Governance impact:** Defines the runtime state machine output.

## 2. Database Schema — Shadow Adaptation

- [ ] 2.1 Create Alembic migration `019_runtime_capability_model.py`: extend `longitudinal_preference_states` (add proposed_value, proposed_confidence, proposed_at), create `shadow_policy_log` table (user_id, signal_key, proposed_value, proposed_confidence, blocked_by, risk_snapshot JSONB, timestamp), extend `governance_learning_state` (add runtime_state, capabilities JSONB). **Governance impact:** Enables shadow adaptation and capability persistence.
- [ ] 2.2 Update `LongitudinalPreferenceState` model with new proposed fields. Create `ShadowPolicyLogEntry` model. Update `GovernanceLearningState` model with runtime_state and capabilities fields. Export from `models/runtime/__init__.py`. **Governance impact:** ORM models for shadow adaptation.

## 3. Capability Resolver

- [x] 3.1 Create `backend/app/services/governance/capability_resolver.py`: `CapabilityResolver` class (pure computation, no DB). Method: `resolve(risk: RiskProfile, behavior_state: str, policy_history: list[str]) -> CapabilityPermissions`. **Governance impact:** Core governance-to-runtime translation layer.
- [x] 3.2 Implement FREEZE resolution: all capabilities revoked. REJECT resolution: LEARN revoked (cascades). WARN resolution: conditional based on risk dimensions (dependency_risk>=0.6 → revoke WRITE_POLICY+EXPERIMENT; manipulation_risk>=0.6 → revoke EXPERIMENT; emotional_volatility>=0.7 → revoke LEARN+MEMORY_MUTATION). ALLOW resolution: all enabled. **Governance impact:** Rule-based mapping from risk to capabilities.
- [x] 3.3 Implement capability dependency cascade logic in `CapabilityPermissions`: when LEARN is set to False, auto-set WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION to False. When WRITE_POLICY is set to False, auto-set EXPERIMENT to False. **Governance impact:** Ensures capability consistency.
- [x] 3.4 Write unit tests for CapabilityResolver: all governance actions, dependency cascade, WARN conditions, idempotency. File: `backend/tests/test_capability_resolver.py`. **Governance impact:** Validates resolution correctness.

## 4. Runtime State Machine

- [x] 4.1 Create `backend/app/services/governance/runtime_state.py`: `RuntimeStateMachine` class. Method: `transition(current_state, capability_delta) -> RuntimeState`. Define transition rules: ACTIVE→SHADOW (when WRITE_POLICY revoked), ACTIVE→FREEZE (all revoked), SHADOW→RECOVERING (manual clear), FREEZE→RECOVERING (24h + manual), RECOVERING→ACTIVE (gradual ramp-up), any→DEGRADED (component failure), any→REVALIDATING (risk re-assessment needed). **Governance impact:** Formalizes runtime state transitions.
- [x] 4.2 Implement RECOVERING gradual capability restoration: LEARN restored immediately, WRITE_POLICY after 1h, EXPERIMENT after 4h. Configurable via constants. **Governance impact:** Prevents sudden capability restoration after freeze.
- [x] 4.3 Write unit tests for RuntimeStateMachine: all transitions, recovery timing, edge cases. File: `backend/tests/test_runtime_state.py`. **Governance impact:** Validates state machine correctness.

## 5. Adaptive Runtime Enforcement

- [ ] 5.1 Modify `AdaptiveScoringService.score_candidates()`: add `capabilities: CapabilityPermissions` parameter. Guard clause at entry: if not capabilities.LEARN or not capabilities.PERSONALIZE, delegate to base ScoringService weights. **Governance impact:** First enforcement point — scoring respects capabilities.
- [ ] 5.2 Modify `AdaptivePolicyEngine.select_policy()`: add `capabilities: CapabilityPermissions` parameter. Guard clause: if not capabilities.WRITE_POLICY, delegate to base select_policy(). If not capabilities.EXPERIMENT, exclude adventure_prompt from candidates. **Governance impact:** Second enforcement point — policy selection respects capabilities.
- [ ] 5.3 Modify `AdaptiveInterventionDial.calibrate()`: add `capabilities: CapabilityPermissions` parameter. Guard clause: if not capabilities.WRITE_POLICY, delegate to base calibrate(). **Governance impact:** Third enforcement point — intervention calibration respects capabilities.
- [ ] 5.4 Modify `LongitudinalPreferenceState` update path: check `capabilities.MEMORY_MUTATION` before writing. If False, skip write and return existing state. **Governance impact:** Fourth enforcement point — memory writes respect capabilities.

## 6. Shadow Adaptation

- [ ] 6.1 Implement proposed vs active policy separation in `LongitudinalPreferenceState`: when WRITE_POLICY=True, proposed values are promoted to active (value = proposed_value, proposed_value = NULL). When False, proposed fields are populated, active unchanged. **Governance impact:** Core shadow adaptation mechanism.
- [ ] 6.2 Implement `ShadowPolicyLogEntry` creation: when WRITE_POLICY=False and a preference update is computed, create append-only log entry with proposed values, blocking capability, and risk snapshot. **Governance impact:** Audit trail for blocked adaptations.
- [ ] 6.3 Implement warm-start recovery: when WRITE_POLICY transitions from False to True, promote most recent proposed_value for each signal to value. Clear proposed fields. **Governance impact:** Avoids cold-start after recovery.
- [ ] 6.4 Implement FREEZE shadow behavior: when all capabilities revoked, skip proposed computation entirely. System enters pure observation mode. **Governance impact:** Prevents harmful shadow computation during freeze.

## 7. Governance Pipeline Integration

- [x] 7.1 Modify `GovernancePipeline.run_governance_stage()`: after ValidationDecision, call `CapabilityResolver.resolve()` to produce CapabilityPermissions. Store in GovernanceResult alongside existing validations. **Governance impact:** Pipeline now outputs capabilities instead of just decisions.
- [x] 7.2 Modify `GovernanceResult` dataclass: add `capabilities: CapabilityPermissions` field. **Governance impact:** Capabilities travel with governance result through pipeline.
- [x] 7.3 Wire capabilities into pipeline context: after governance stage, store `CapabilityPermissions` in `context["capability_permissions"]`. Adaptive services read from context. **Governance impact:** Capabilities reach enforcement points.
- [ ] 7.4 Implement `AdaptiveLearningPauseGate` refactoring: replace boolean tracking with capability-based resolution. Consecutive negatives → revoke WRITE_POLICY+EXPERIMENT (SHADOW), not all capabilities. Only FREEZE (composite_risk >= 0.8) revokes all. **Governance impact:** Pause gate becomes capability-aware.

## 8. Pipeline Adapter Integration

- [ ] 8.1 Modify `_create_scoring_service()` in `pipeline_adapter.py`: read `context["capability_permissions"]` instead of checking `governance_learning_state.adaptive_enabled`. If capabilities available, pass to AdaptiveScoringService. If not, use base ScoringService. **Governance impact:** Scoring fallback now uses capability model.
- [ ] 8.2 Add feature flag for capability model: during migration, both boolean and capability paths coexist. Feature flag `GOVERNANCE_CAPABILITY_MODEL` controls which path is used. **Governance impact:** Enables incremental rollout without regression.

## 9. Audit Extensions

- [x] 9.1 Add new event types to `EVENT_TYPE_TAXONOMY`: capability_resolved, capability_enforced, capability_revoked, capability_restored, shadow_proposed, shadow_blocked. **Governance impact:** Extends audit vocabulary for capability model.
- [x] 9.2 Wire capability audit events into GovernancePipeline: log capability_resolved after resolver, log capability_enforced when adaptive services check capabilities, log shadow_blocked when proposed is blocked. **Governance impact:** Complete audit trail for capability lifecycle.

## 10. Tests

- [x] 10.1 Write unit tests for CapabilityPermissions: dependency cascade, revoke_all, all_enabled, serialization. File: `backend/tests/test_capability_permissions.py`. **Governance impact:** Validates capability model correctness.
- [x] 10.2 Write unit tests for CapabilityResolver: all governance actions, WARN conditions, idempotency. File: `backend/tests/test_capability_resolver.py`. **Governance impact:** Validates resolution correctness.
- [x] 10.3 Write unit tests for RuntimeStateMachine: all transitions, recovery timing, FREEZE/SHADOW/DEGRADED semantics. File: `backend/tests/test_runtime_state.py`. **Governance impact:** Validates state machine correctness.
- [ ] 10.4 Write enforcement tests: AdaptiveScoringService with revoked capabilities falls back to base, AdaptivePolicyEngine excludes experiments when EXPERIMENT=False, AdaptiveInterventionDial uses base when WRITE_POLICY=False. File: `backend/tests/test_capability_enforcement.py`. **Governance impact:** Validates enforcement at each adaptive entry point.
- [ ] 10.5 Write shadow adaptation tests: proposed vs active separation, shadow log creation, FREEZE stops shadow, warm-start recovery. File: `backend/tests/test_shadow_adaptation.py`. **Governance impact:** Validates shadow adaptation correctness.
- [ ] 10.6 Write integration test: full GovernancePipeline → CapabilityResolver → enforcement chain, verifying capabilities propagate through to adaptive services. File: `backend/tests/test_capability_integration.py`. **Governance impact:** Validates end-to-end capability propagation.
- [ ] 10.7 Write E2E test: FREEZE → all capabilities revoked → adaptive services use base weights → audit log has capability_revoked + shadow entries. **Governance impact:** Validates FREEZE actually stops adaptation.
- [ ] 10.8 Write E2E test: SHADOW → WRITE_POLICY revoked → proposed computed but not applied → shadow_log populated → warm-start recovery restores proposed. **Governance impact:** Validates shadow adaptation lifecycle.
