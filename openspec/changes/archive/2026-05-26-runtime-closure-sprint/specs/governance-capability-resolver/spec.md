## ADDED Requirements

### Requirement: CapabilityPermissions persisted per-user
The output of CapabilityResolver SHALL be persisted to the `runtime_capability_state` table after each governance evaluation. The persisted row SHALL include: capabilities (JSONB), runtime_state, risk_snapshot (JSONB), updated_at, and valid_until (24h from updated_at).

#### Scenario: Capabilities persisted after resolution
- **WHEN** CapabilityResolver produces CapabilityPermissions
- **THEN** the permissions SHALL be persisted to `runtime_capability_state` for the evaluated user

#### Scenario: Validity TTL is 24 hours
- **WHEN** capabilities are persisted
- **THEN** `valid_until` SHALL be set to 24 hours after `updated_at`

### Requirement: Default capabilities when no governance history
For users with no governance evaluation history (new users or users with no adaptive learning data), the system SHALL default to all capabilities True. This is equivalent to ALLOW governance action.

#### Scenario: New user gets all capabilities
- **WHEN** a user has no row in `runtime_capability_state`
- **THEN** the enforcement gate SHALL treat them as having all capabilities enabled

### Requirement: Capability cascade is persisted correctly
When capability revocation cascades (e.g., LEARN=False cascades to WRITE_POLICY, EXPERIMENT, etc.), the persisted capabilities SHALL reflect the fully cascaded state, not the pre-cascade state.

#### Scenario: Cascaded revocation persisted
- **WHEN** REJECT causes LEARN=False which cascades to WRITE_POLICY=False, EXPERIMENT=False
- **THEN** the persisted capabilities SHALL show all three as False
