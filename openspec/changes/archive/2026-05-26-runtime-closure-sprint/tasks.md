## 1. Foundation — Feature Flag and Immutable Audit

- [x] 1.1 Add `GOVERNANCE_ENFORCEMENT_ENABLED` env var and config setting to `backend/app/core/config.py`. Default: False. **Governance impact:** Zero behavioral change when flag is off.
- [x] 1.2 Create `ImmutableRecordMixin` in `backend/app/models/base.py`. Override `__setattr__` and `__delete__` to raise `ImmutableRecordError` on non-INSERT operations. **Governance impact:** Enables append-only enforcement primitive.
- [x] 1.3 Apply `ImmutableRecordMixin` to `GovernanceAuditLogEntry` model. Add `ImmutableRecordError` custom exception class. **Governance impact:** Audit entries become immutable at ORM level.
- [x] 1.4 Add PostgreSQL trigger on `governance_audit_log` table via Alembic migration 019. Trigger raises exception on UPDATE/DELETE. **Governance impact:** Secondary defense layer for audit immutability.
- [x] 1.5 Apply `ImmutableRecordMixin` to `ShadowPolicyLogEntry` (new model, created in step 2.1). **Governance impact:** Shadow log entries become immutable.
- [x] 1.6 Write unit tests: `ImmutableRecordMixin` blocks UPDATE/DELETE, allows INSERT. PostgreSQL trigger blocks raw SQL UPDATE/DELETE. **Governance impact:** Validates append-only guarantee.

## 2. Data Model — RuntimeCapabilityState and ShadowPolicyLog

- [x] 2.1 Create `RuntimeCapabilityState` model: user_id (PK), capabilities (JSONB), runtime_state (VARCHAR), risk_snapshot (JSONB), proposed_runtime (JSONB), active_runtime (JSONB), last_active_snapshot (JSONB), updated_at, valid_until. Alembic migration 019. **Governance impact:** Persists capability permissions per-user for pipeline-time enforcement.
- [x] 2.2 Create `ShadowPolicyLogEntry` model: id (PK), user_id, signal_key, proposed_value, proposed_confidence, blocked_by (capability name), risk_snapshot (JSONB), runtime_state, timestamp. Immutable (step 1.5). **Governance impact:** Append-only record of what the system wanted to learn but was prevented from learning.
- [x] 2.3 Extend `LongitudinalPreferenceState` with proposed_value, proposed_confidence, proposed_at fields (nullable). Alembic migration 020. **Governance impact:** Enables proposed vs active separation for preference signals.
- [x] 2.4 Write unit tests for new models: CRUD operations, nullable proposed fields, JSONB serialization. **Governance impact:** Validates data model correctness.

## 3. Capability Persistence — Governance Pipeline Output

- [x] 3.1 Modify `GovernancePipeline.run_governance_stage()` to persist `CapabilityPermissions` and `RuntimeAdaptationState` to `runtime_capability_state` after resolution. Use `GovernanceRepository.upsert_capability_state()`. **Governance impact:** Makes governance decisions persistent instead of ephemeral.
- [x] 3.2 Add `upsert_capability_state()` and `get_capability_state()` methods to `GovernanceRepository`. **Governance impact:** Repository layer for capability state persistence.
- [x] 3.3 Modify `RuntimeStateMachine.transition()` to persist state transitions with trigger metadata and capability snapshot. **Governance impact:** State transitions become auditable and recoverable.
- [x] 3.4 Add default capabilities for new users: when no row exists in `runtime_capability_state`, treat as ALL capabilities True (ALLOW equivalent). **Governance impact:** New users are not blocked by governance.
- [x] 3.5 Write integration tests: governance pipeline persists capabilities after evaluation, missing row defaults to all-True, capability cascade is persisted correctly. **Governance impact:** Validates persistence layer.

## 4. Runtime Enforcement Gate — Pipeline-Time Gating

- [x] 4.1 Create `GovernanceCapabilityGate` class in `backend/app/services/governance/capability_gate.py`. Load persisted capabilities from DB, apply TTL check, fail-closed on error. **Governance impact:** Core enforcement mechanism — single point of capability loading.
- [x] 4.2 Insert gate into `PipelineAdapter.execute()` after behavioral state loading, before AI pipeline. Gate writes `capability_permissions` into `PipelineContext`. Check `GOVERNANCE_ENFORCEMENT_ENABLED` flag. **Governance impact:** Every pipeline execution is gated (when flag is on).
- [x] 4.3 Gate writes `capability_enforced` audit entry after loading capabilities. Entry includes source=persisted or source=fail_closed. **Governance impact:** Audit trail for enforcement decisions.
- [x] 4.4 Add guard clauses to `AdaptiveScoringService.score_candidates()`: check capabilities.LEARN and capabilities.PERSONALIZE. **Governance impact:** Adaptive scoring is blocked when capabilities revoked.
- [x] 4.5 Add guard clauses to `AdaptivePolicyEngine.select_policy()`: check capabilities.WRITE_POLICY and capabilities.EXPERIMENT. **Governance impact:** Adaptive policy overrides blocked when capabilities revoked.
- [x] 4.6 Add guard clauses to `AdaptiveInterventionDial.calibrate()`: check capabilities.WRITE_POLICY. **Governance impact:** Adaptive intervention adjustments blocked when capabilities revoked.
- [x] 4.7 Add guard clause to LongitudinalPreferenceState updater: check capabilities.MEMORY_MUTATION. **Governance impact:** Learning persistence blocked when capabilities revoked.
- [x] 4.8 Write e2e governance tests: FREEZE state blocks adaptive scoring, REJECT blocks policy updates, WARN conditional blocking, all capabilities revoked = base pipeline only. **Governance impact:** Validates the full enforcement loop.

## 5. Shadow Adaptation Lifecycle

- [x] 5.1 Implement `ShadowAdaptationManager` in `backend/app/services/governance/shadow_manager.py`. Methods: `compute_proposed()`, `promote_to_active()`, `rollback_to_snapshot()`. **Governance impact:** Controls what adaptations are applied vs just proposed.
- [x] 5.2 Implement proposed/active separation in adaptive scoring: write computed weights to `proposed_runtime.scoring_weights`, promote only when WRITE_POLICY=True. **Governance impact:** Scoring weight changes are governed, not automatic.
- [x] 5.3 Implement proposed/active separation in adaptive policy: write computed parameters to `proposed_runtime.policy_params`, promote only when WRITE_POLICY=True. **Governance impact:** Policy parameter changes are governed, not automatic.
- [x] 5.4 Implement governance approval gate: promotion requires WRITE_POLICY=True AND no FREEZE/REJECT in last 24h. Atomic DB transaction. **Governance impact:** Prevents unreviewed adaptations from affecting users.
- [x] 5.5 Implement rollback semantics: FREEZE preserves `last_active_snapshot`, RECOVERING restores from snapshot with gradual ramp-up. **Governance impact:** Safe recovery from governance events.
- [x] 5.6 Implement auto-rollback: if promoted adaptation causes composite_risk increase >= 0.1 within 1 session, rollback to last_active_snapshot and log shadow_blocked audit entry. **Governance impact:** Self-healing mechanism for bad promotions.
- [x] 5.7 Write e2e tests: proposed computed but not applied during WRITE_POLICY=False, promotion on governance approval, FREEZE preserves snapshot, recovery restores from snapshot, auto-rollback on risk spike. **Governance impact:** Validates full shadow lifecycle.

## 6. Runtime State Persistence and Recovery

- [x] 6.1 Modify `PipelineAdapter` to load runtime state from `runtime_capability_state` at session start. Derive initial capabilities from persisted state. **Governance impact:** Session starts with correct governance state, not defaults.
- [x] 6.2 Implement RECOVERING ramp-up check: on session start, check elapsed time since recovery start. LEARN immediate, WRITE_POLICY 1h, EXPERIMENT 4h. **Governance impact:** Gradual capability restoration after FREEZE.
- [x] 6.3 Load `last_active_snapshot` on RECOVERING transition. Restore capabilities from snapshot per ramp-up schedule. **Governance impact:** Warm-start recovery instead of cold-start.
- [x] 6.4 Write tests: recovery timing (LEARN immediate, WRITE_POLICY after 1h, EXPERIMENT after 4h), snapshot restoration, state persistence across sessions. **Governance impact:** Validates recovery semantics.

## 7. Observability and Audit

- [x] 7.1 Add governance enforcement metrics: enforcement_gate_load_ms, enforcement_fallback_count, capability_block_count per capability type, promotion_success_count, rollback_count. **Governance impact:** Visibility into governance effectiveness.
- [x] 7.2 Add observability endpoint `GET /api/v1/governance/state/{user_id}` returning current runtime state, capabilities, last governance evaluation, and shadow adaptation status. **Governance impact:** Operational visibility for governance decisions.
- [x] 7.3 Add shadow adaptation metrics: proposed_count, promoted_count, blocked_count, rollback_count. **Governance impact:** Visibility into shadow adaptation lifecycle.
- [x] 7.4 Write integration test for full governance cycle: session with ALLOW → session with WARN → verify capability blocking → session with FREEZE → verify all blocked → recovery → verify gradual restoration. **Governance impact:** Validates complete governance lifecycle end-to-end.

## 8. Cleanup and Flag Graduation

- [ ] 8.1 Remove `GOVERNANCE_ENFORCEMENT_ENABLED` feature flag (set default to True, then remove check). **Governance impact:** Governance enforcement becomes always-on.
- [x] 8.2 Archive shadow_policy_log entries older than 7 days via scheduled task. **Governance impact:** Prevents unbounded shadow log growth.
- [x] 8.3 Final validation: run full test suite, verify all e2e governance tests pass, verify no behavioral change when flag was off. **Governance impact:** Confirms safe deployment.
