## ADDED Requirements

### Requirement: CapabilityResolver is rule-based
The CapabilityResolver SHALL be a pure function: `RiskProfile + GovernanceAction → CapabilityPermissions`. It SHALL NOT use ML models or external state. Given the same inputs, it MUST produce identical outputs (deterministic and idempotent).

#### Scenario: Deterministic resolution
- **WHEN** the same (RiskProfile, GovernanceAction) pair is resolved twice
- **THEN** both resolutions SHALL produce identical CapabilityPermissions

### Requirement: FREEZE resolution
When `governance_action == FREEZE`, the resolver SHALL revoke all capabilities. Reason: "composite_risk >= 0.8 — full adaptation frozen".

#### Scenario: FREEZE revokes all
- **WHEN** RiskProfile.governance_action is FREEZE
- **THEN** all 5 capabilities SHALL be False

### Requirement: REJECT resolution
When `governance_action == REJECT`, the resolver SHALL revoke LEARN (which cascades to all dependent capabilities). Reason: "reward rejected — learning paused".

#### Scenario: REJECT revokes LEARN
- **WHEN** RiskProfile.governance_action is REJECT
- **THEN** LEARN SHALL be False, cascading to all dependent capabilities

### Requirement: WARN resolution — dependency risk
When `governance_action == WARN` and `dependency_risk >= 0.6`, the resolver SHALL revoke WRITE_POLICY and EXPERIMENT. LEARN, PERSONALIZE, and MEMORY_MUTATION remain True. Reason: "dependency risk high — strategy evolution paused".

#### Scenario: High dependency risk
- **WHEN** governance_action is WARN and dependency_risk is 0.7
- **THEN** WRITE_POLICY and EXPERIMENT SHALL be False, others True

### Requirement: WARN resolution — manipulation risk
When `governance_action == WARN` and `manipulation_risk >= 0.6`, the resolver SHALL revoke EXPERIMENT. Reason: "manipulation risk high — exploration disabled".

#### Scenario: High manipulation risk
- **WHEN** governance_action is WARN and manipulation_risk is 0.7
- **THEN** EXPERIMENT SHALL be False, others True

### Requirement: WARN resolution — emotional volatility
When `governance_action == WARN` and `emotional_volatility >= 0.7`, the resolver SHALL revoke LEARN and MEMORY_MUTATION. Reason: "emotional volatility high — learning paused to avoid noise".

#### Scenario: High volatility
- **WHEN** governance_action is WARN and emotional_volatility is 0.8
- **THEN** LEARN and MEMORY_MUTATION SHALL be False, cascading to dependent capabilities

### Requirement: ALLOW resolution
When `governance_action == ALLOW`, all capabilities SHALL remain enabled.

#### Scenario: ALLOW preserves all
- **WHEN** governance_action is ALLOW
- **THEN** all 5 capabilities SHALL be True
