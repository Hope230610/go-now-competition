## MODIFIED Requirements

### Requirement: Event type taxonomy
The governance audit log SHALL support the following event types: `risk_scored`, `reward_computed`, `reward_accepted`, `reward_rejected`, `reward_ignored`, `adaptive_learning_paused`, `adaptive_learning_resumed`, `adaptive_layer_bypassed`, `governance_degraded`, `capability_resolved`, `capability_enforced`, `capability_revoked`, `capability_restored`, `shadow_proposed`, `shadow_blocked`.

#### Scenario: New capability events logged
- **WHEN** the CapabilityResolver produces a CapabilityPermissions
- **THEN** a `capability_resolved` event SHALL be logged with the full permissions and reason

#### Scenario: Shadow events logged on blocked writes
- **WHEN** WRITE_POLICY=False and proposed weights are computed
- **THEN** a `shadow_blocked` event SHALL be logged with proposed values and blocking capability
