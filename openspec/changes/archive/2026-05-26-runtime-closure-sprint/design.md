## Context

The Go Now governance system has two layers: a **Behavior Control Layer** (pipeline-time, actively gates LLM instructions and pipeline path) and a **Reward Governance Layer** (post-session, evaluates outcomes and computes risk). Currently:

- The Behavior Control Layer works: policy engine, intervention dial, pressure ceiling, silent path, constraint gate, and post-pipeline audit all actively modify pipeline output.
- The Reward Governance Layer computes everything correctly but **enforces nothing on the main pipeline**: `CapabilityPermissions` are produced but never read by pipeline steps. `RuntimeStateMachine` transitions are computed but never persisted or loaded. FREEZE/REJECT/WARN only gate what enters the adaptive learning layer, not what the system produces for users.

The gap: governance can detect harm but cannot stop it. A user in FREEZE state still receives full adaptive recommendations in their next session.

## Goals / Non-Goals

**Goals:**
- Persist `CapabilityPermissions` per-user and check them at pipeline start (runtime enforcement gate)
- Persist `RuntimeAdaptationState` transitions to DB and load them per-session
- Enforce 4 critical paths: adaptive scoring, policy updates, reward admission, learning persistence
- Add ORM-level append-only guarantee on governance audit log
- Implement shadow adaptation lifecycle: proposed → governance approval → active promotion with rollback
- All governance enforcement failures are fail-closed (conservative degradation)

**Non-Goals:**
- Changing the RiskScorer algorithm or risk thresholds
- Adding new risk dimensions
- Modifying the Behavior Control Layer (already working)
- UI/API changes for governance dashboards
- Multi-user or cross-user governance (governance is per-user)
- Changing the existing Adaptive Pause Gate behavior (already works)

## Decisions

### D1: Governance Gate at PipelineAdapter Entry Point

**Decision**: Insert a `GovernanceCapabilityGate` at the top of `PipelineAdapter.execute()`, after loading behavioral state but before running the AI pipeline. This gate loads persisted `CapabilityPermissions` from DB and injects them into `PipelineContext`.

**Rationale**: The PipelineAdapter is the single entry point to the pipeline. Placing the gate here means every pipeline execution is gated. The gate runs after behavioral state loading (needs DB) but before the AI pipeline (needs capabilities).

**Alternative considered**: Gate inside `SpecBoundAIPipeline.execute()` — rejected because the pipeline spec shouldn't know about persistence. The adapter is the right layer for DB interactions.

### D2: Persisted Capability State Table

**Decision**: New `runtime_capability_state` table: `(user_id PK, capabilities JSONB, runtime_state VARCHAR, risk_snapshot JSONB, updated_at TIMESTAMP, valid_until TIMESTAMP)`. The gate checks `valid_until` — if expired, degrades to conservative defaults.

**Rationale**: Storing capabilities as JSONB avoids a full relational model for a 5-boolean payload. `valid_until` prevents stale capabilities from persisting indefinitely. Default TTL: 24h (aligns with governance pipeline cadence).

**Alternative considered**: Store in `governance_learning_state` — rejected because that table is per-intervention-family and has different semantics.

### D3: Fail-Closed Default

**Decision**: If capabilities cannot be loaded from DB (DB error, missing row, expired TTL), the gate returns `CapabilityPermissions` with ALL capabilities False (equivalent to FREEZE). Pipeline degrades to base scoring, base policy, no adaptive features.

**Rationale**: Silent drift is the failure mode to avoid. Failing closed means the user gets a slightly less personalized recommendation instead of an uncontrolled adaptive pipeline. The behavior control layer (policy engine, intervention dial) still works — those are independent of capability permissions.

### D4: ORM Event Listener for Append-Only Audit

**Decision**: SQLAlchemy `after_flush` event listener on `GovernanceAuditLogEntry` model. After INSERT, revoke UPDATE/DELETE permissions on the session. Implement via custom `ImmutableMixin` that overrides `__setattr__` and `__delete__` to raise `ImmutableRecordError` on non-INSERT operations.

**Rationale**: ORM-level enforcement is the earliest interception point. Database-level constraints (e.g., PostgreSQL RULE or trigger) are a secondary defense. The mixin approach is non-invasive to existing code.

**Alternative considered**: PostgreSQL-level immutable table (using RULE or trigger) — as secondary defense, not primary. ORM enforcement gives better error messages and stack traces during development.

### D5: Shadow → Active Promotion via Governance Approval

**Decision**: Shadow adaptations are computed and stored in `LongitudinalPreferenceState.proposed_*` fields. Promotion to active requires: (1) `WRITE_POLICY=True` in current capabilities, (2) no pending FREEZE/REJECT in the last governance cycle. Promotion is atomic: proposed fields copy to active fields in a single DB transaction.

**Rationale**: Two-step promotion (compute → approve) prevents unreviewed adaptations from affecting users. The atomic promotion prevents partial states.

### D6: Feature Flag Strategy

**Decision**: New feature flag `GOVERNANCE_ENFORCEMENT_ENABLED` (default: False initially). The gate checks this flag — if disabled, capabilities default to all-True (current behavior). This allows safe rollout: enable in staging, then production, with instant rollback via flag.

**Rationale**: The governance enforcement change affects every pipeline execution. A feature flag provides a kill switch without code deployment.

## Risks / Trade-offs

| Risk | Mitigation |
|------|------------|
| Gate latency adds to pipeline startup | Gate is a single DB read (indexed PK lookup). Expected < 5ms. Cache capabilities in request context after first load. |
| Stale capabilities (TTL expired) | Expired = conservative defaults. Governance pipeline runs every 24h; TTL matches. |
| ORM immutable mixin breaks legitimate UPDATE operations on governance tables | Mixin only applied to `GovernanceAuditLogEntry`. Other governance tables (learning_state, reward_signals) remain mutable. |
| Feature flag creates two behavioral paths | Intentional. The non-enforced path is the current behavior. The enforced path is the new behavior. Flag removal is a clean-up task after validation. |
| Promotion race condition (two concurrent sessions promote simultaneously) | PostgreSQL row-level locking on `LongitudinalPreferenceState` during promotion. First writer wins; second reads promoted state. |
| Shadow accumulation (proposed values never promoted if governance stays in WARN) | Shadow log entries older than 7 days are archived. Proposed fields are overwritten on next computation (not appended). |
