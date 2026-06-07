## ADDED Requirements

### Requirement: Pipeline-time capability gate
`PipelineAdapter.execute()` SHALL load persisted `CapabilityPermissions` from DB before running the AI pipeline. The gate SHALL run after behavioral state loading and before pipeline execution. If the feature flag `GOVERNANCE_ENFORCEMENT_ENABLED` is False, the gate SHALL be bypassed (current behavior preserved).

#### Scenario: Gate loads persisted capabilities
- **WHEN** PipelineAdapter starts execution with governance enforcement enabled
- **THEN** it SHALL load the user's CapabilityPermissions from `runtime_capability_state` table

#### Scenario: Gate bypassed when flag disabled
- **WHEN** `GOVERNANCE_ENFORCEMENT_ENABLED` is False
- **THEN** the gate SHALL not load capabilities and pipeline SHALL execute with all capabilities defaulting to True

### Requirement: Fail-closed on missing capabilities
If capabilities cannot be loaded (DB error, no row, expired TTL), the gate SHALL return `CapabilityPermissions` with ALL capabilities False. The pipeline SHALL degrade to base scoring, base policy, no adaptive features. This is the FREEZE-equivalent safe path.

#### Scenario: Missing row triggers fail-closed
- **WHEN** no `runtime_capability_state` row exists for the user
- **THEN** all capabilities SHALL default to False

#### Scenario: DB error triggers fail-closed
- **WHEN** the database read for capabilities raises an exception
- **THEN** all capabilities SHALL default to False and the error SHALL be logged

#### Scenario: Expired TTL triggers fail-closed
- **WHEN** the `valid_until` timestamp on the capabilities row is in the past
- **THEN** all capabilities SHALL default to False and the row SHALL be treated as stale

### Requirement: Capabilities injected into pipeline context
The gate SHALL inject loaded capabilities into `PipelineContext` as `capability_permissions`. All downstream adaptive services SHALL read from this context field. No service SHALL re-load capabilities from DB independently.

#### Scenario: Single load, single source of truth
- **WHEN** the gate loads capabilities into context
- **THEN** all adaptive services in the pipeline SHALL use the same CapabilityPermissions instance from context

### Requirement: Feature flag controls enforcement
New environment variable `GOVERNANCE_ENFORCEMENT_ENABLED` (default: False) controls whether the enforcement gate is active. The flag SHALL be checked at pipeline adapter entry point, not at individual service level.

#### Scenario: Flag default is False
- **WHEN** `GOVERNANCE_ENFORCEMENT_ENABLED` is not set
- **THEN** governance enforcement SHALL be disabled (all capabilities default to True)

#### Scenario: Flag enables enforcement
- **WHEN** `GOVERNANCE_ENFORCEMENT_ENABLED` is True
- **THEN** the enforcement gate SHALL load and apply persisted capabilities

### Requirement: Gate writes enforcement audit entry
After loading and applying capabilities, the gate SHALL write a `capability_enforced` audit entry to the governance audit log. The entry SHALL include: user_id, the loaded CapabilityPermissions, the runtime state, and whether the gate was the source of the permissions (vs fail-closed default).

#### Scenario: Audit entry on successful load
- **WHEN** capabilities are loaded successfully from DB
- **THEN** a `capability_enforced` audit entry SHALL be written with source=persisted

#### Scenario: Audit entry on fail-closed
- **WHEN** capabilities default to all-False due to missing/expired data
- **THEN** a `capability_enforced` audit entry SHALL be written with source=fail_closed
