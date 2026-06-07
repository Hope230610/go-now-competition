## Why

The governance system computes risk scores, capability permissions, and runtime state transitions — but **none of these are enforced on the main pipeline**. CapabilityResolver produces `CapabilityPermissions` that no pipeline step reads. FREEZE revokes all capabilities in the resolver, but the next user session still runs the full adaptive pipeline. The system has comprehensive *analysis* and zero *authority*. This means governance can detect harm but cannot stop it — a silent drift failure mode that grows more dangerous as adaptive learning accumulates.

## What Changes

- **Pipeline-time governance gate**: CapabilityPermissions from the last governance evaluation are persisted per-user and checked before every pipeline execution. FREEZE → base scoring only, no adaptive features. REJECT → no learning writes, no policy overrides. WARN → conditional capability restrictions based on risk dimensions.
- **Enforcement on 4 critical paths**: adaptive scoring selection, policy update persistence, reward signal admission, and learning weight persistence — each gated by the capability model.
- **Append-only audit ledger**: ORM event listeners enforce immutability on `governance_audit_log` rows. Once written, audit entries cannot be UPDATEd or DELETEd. Anti-mutation guarantee at the database level.
- **Shadow adaptation architecture**: Proposed adaptations (scoring weights, policy parameters) are written to a shadow layer. Only governance-approved proposals activate. Rollback reverts to last active snapshot.
- **Runtime state persistence**: `RuntimeStateMachine` transitions (ACTIVE → SHADOW → FREEZE → RECOVERING) are persisted to DB and loaded at session start, not recomputed from scratch each time.
- **Failure semantics**: All governance enforcement failures are fail-closed — if capabilities cannot be resolved, the pipeline degrades to the most conservative path (base scoring, empathy_only policy, no adaptive writes).

## Capabilities

### New Capabilities
- `runtime-enforcement-gate`: Pipeline-time gate that reads persisted CapabilityPermissions and blocks pipeline steps that lack authorization
- `append-only-audit-enforcement`: ORM-level immutability guarantee for governance audit ledger with anti-mutation listeners
- `shadow-adaptation-lifecycle`: Proposed vs active runtime separation with safe rollout and rollback semantics

### Modified Capabilities
- `governance-capability-resolver`: Resolver output must be persisted and loaded at pipeline start, not just computed post-session
- `runtime-capability-enforcement`: Must actually gate pipeline execution, not just produce permission objects
- `runtime-state-semantics`: State machine must persist transitions to DB and be loaded per-session
- `shadow-adaptation`: Must implement proposed → active promotion with governance approval gate

## Impact

- **Core pipeline**: `PipelineAdapter.execute()` and `SpecBoundAIPipeline.execute()` gain a pre-step governance check
- **Governance pipeline**: `GovernancePipeline` must persist `CapabilityPermissions` and `RuntimeAdaptationState` per-user
- **Scoring service**: `AdaptiveScoringService` gated by persisted capability check, not just pause gate
- **Session service**: Loads runtime state from DB at session start; FREEZE state forces conservative path
- **ORM models**: New `RuntimeCapabilityState` table, immutable audit constraint on `governance_audit_log`
- **Alembic**: New migration for capability state persistence + audit immutability constraint
- **API**: Governance state read endpoints for observability (no user-facing changes)
- **Tests**: E2e governance tests verifying FREEZE/WARN/REJECT actually block pipeline steps
