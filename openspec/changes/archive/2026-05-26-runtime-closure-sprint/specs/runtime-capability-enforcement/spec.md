## ADDED Requirements

### Requirement: Capabilities loaded from persistence at pipeline start
Before any adaptive service is invoked, `PipelineAdapter` SHALL load the user's persisted `CapabilityPermissions` from `runtime_capability_state`. The loaded capabilities SHALL be injected into `PipelineContext.capability_permissions` before the AI pipeline begins execution.

#### Scenario: Capabilities loaded before pipeline
- **WHEN** PipelineAdapter starts execution for a user with persisted capabilities
- **THEN** capabilities SHALL be in PipelineContext before Step 2.0 (probability estimation)

### Requirement: Capability check at each adaptive service entry
Each adaptive service (AdaptiveScoringService, AdaptivePolicyEngine, AdaptiveInterventionDial, LongitudinalPreferenceState updater) SHALL check its relevant capability at entry. The check SHALL be a single guard clause at the method top. If the capability is False, the service SHALL delegate to its base (non-adaptive) counterpart.

#### Scenario: Guard clause pattern
- **WHEN** an adaptive service method is called
- **THEN** the first operation SHALL be a capability check, before any adaptive computation

### Requirement: Enforcement is synchronous and blocking
Capability checks SHALL be synchronous (not deferred or async-fire-and-forget). If a capability is revoked, the fallback SHALL be applied before any adaptive computation occurs. No adaptive computation SHALL execute after a capability check fails.

#### Scenario: No adaptive computation after block
- **WHEN** WRITE_POLICY=False and AdaptivePolicyEngine is called
- **THEN** zero adaptive computation SHALL occur — the base policy decision SHALL be returned immediately
