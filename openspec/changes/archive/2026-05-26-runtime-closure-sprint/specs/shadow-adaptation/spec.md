## ADDED Requirements

### Requirement: Proposed values computed per enforcement path
Proposed values SHALL be computed for each of the 4 enforcement paths: scoring weights, policy parameters, reward admission, and learning persistence. Each computation SHALL produce a proposed value that is stored separately from the active value.

#### Scenario: Each path has independent proposed/active
- **WHEN** the system computes adaptive updates
- **THEN** proposed and active values SHALL be tracked independently for scoring, policy, reward, and learning

### Requirement: Shadow policy log entries include governance context
Each `shadow_policy_log` entry SHALL include: the `CapabilityPermissions` that blocked the write, the `RiskProfile` snapshot, the `RuntimeState` at time of computation, and the specific capability that prevented promotion.

#### Scenario: Full governance context in shadow log
- **WHEN** a proposed value is blocked from promotion
- **THEN** the shadow_policy_log entry SHALL contain capabilities, risk profile, runtime state, and blocking capability name

### Requirement: Shadow log is append-only
The `shadow_policy_log` table SHALL be append-only, using the same `ImmutableRecordMixin` as `governance_audit_log`. Entries SHALL NOT be updatable or deletable.

#### Scenario: Shadow log entry is immutable
- **WHEN** a shadow_policy_log entry is written
- **THEN** no subsequent UPDATE or DELETE SHALL succeed on that row

### Requirement: Proposed values overwritten on recomputation
When new proposed values are computed for the same (user_id, signal_key), the existing proposed fields SHALL be overwritten (not appended). The shadow_policy_log preserves the history; the `proposed_value` field on the preference state reflects only the latest proposal.

#### Scenario: Latest proposal wins
- **WHEN** a second proposed value is computed for the same signal_key
- **THEN** the proposed_value field SHALL be overwritten with the new value and proposed_at SHALL be updated
