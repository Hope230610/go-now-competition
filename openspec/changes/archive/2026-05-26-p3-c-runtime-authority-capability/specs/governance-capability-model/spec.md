## ADDED Requirements

### Requirement: Capability definitions
The system SHALL define exactly 5 adaptive capabilities: LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION. Each capability SHALL be a boolean permission that controls a specific adaptive behavior. Capabilities SHALL be defined as a Python StrEnum in `backend/app/schemas/governance.py`.

#### Scenario: All capabilities defined
- **WHEN** the capability model is loaded
- **THEN** it SHALL contain exactly 5 capabilities: LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION

### Requirement: Capability dependency graph
The system SHALL enforce a dependency graph: LEARN is the root capability. WRITE_POLICY depends on LEARN. EXPERIMENT depends on WRITE_POLICY. PERSONALIZE depends on LEARN. MEMORY_MUTATION depends on LEARN. When a capability is revoked, all dependent capabilities SHALL be automatically revoked.

#### Scenario: LEARN revocation cascades
- **WHEN** LEARN is set to False
- **THEN** WRITE_POLICY, PERSONALIZE, EXPERIMENT, and MEMORY_MUTATION SHALL all become False automatically

#### Scenario: WRITE_POLICY revocation cascades to EXPERIMENT
- **WHEN** WRITE_POLICY is set to False and LEARN is True
- **THEN** EXPERIMENT SHALL become False, but PERSONALIZE and MEMORY_MUTATION SHALL remain True

#### Scenario: Independent revocation
- **WHEN** EXPERIMENT is set to False
- **THEN** LEARN, WRITE_POLICY, PERSONALIZE, and MEMORY_MUTATION SHALL remain unchanged

### Requirement: CapabilityPermissions dataclass
The system SHALL define a `CapabilityPermissions` dataclass with fields: LEARN (bool, default True), WRITE_POLICY (bool, default True), PERSONALIZE (bool, default True), EXPERIMENT (bool, default True), MEMORY_MUTATION (bool, default True), reason (str), risk_snapshot (RiskProfile, optional), resolved_at (datetime). SHALL include `revoke_all(reason)` and `all_enabled()` class methods.

#### Scenario: Default permissions are all enabled
- **WHEN** `CapabilityPermissions()` is created with defaults
- **THEN** all 5 capabilities SHALL be True

#### Scenario: revoke_all sets everything to False
- **WHEN** `caps.revoke_all(reason="test")` is called
- **THEN** all 5 capabilities SHALL be False and reason SHALL be set

### Requirement: Capability domain separation
LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, and MEMORY_MUTATION belong to the Adaptive Runtime domain. INTERVENE_HIGH_PRESSURE is NOT a capability — it is controlled by Behavioral Runtime's existing `STATE_PRESSURE_CEILING` mechanism. Governance influences intervention pressure indirectly through LEARN revocation, not directly.

#### Scenario: No INTERVENE capability
- **WHEN** the capability model is defined
- **THEN** it SHALL NOT contain any capability for direct intervention pressure control
