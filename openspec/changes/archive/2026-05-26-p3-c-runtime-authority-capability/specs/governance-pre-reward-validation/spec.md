## MODIFIED Requirements

### Requirement: Pre-reward validation gate
The PreRewardValidator SHALL decide whether a computed RewardSignal is allowed to enter the adaptive learning layer. The decision SHALL be based on the combination of RiskProfile and RewardSignal. The validator SHALL now output `CapabilityPermissions` via the `CapabilityResolver` instead of a simple ACCEPT/REJECT/IGNORE/FREEZE decision.

#### Scenario: Validation resolves capabilities
- **WHEN** PreRewardValidator processes a reward
- **THEN** it SHALL produce a `ValidationResult` containing both the original decision (ACCEPT/REJECT/IGNORE/FREEZE) AND the resolved `CapabilityPermissions`

#### Scenario: FREEZE resolves to all capabilities revoked
- **WHEN** governance_action is FREEZE
- **THEN** CapabilityPermissions SHALL have all capabilities set to False

#### Scenario: REJECT resolves to LEARN revoked
- **WHEN** governance_action is REJECT
- **THEN** CapabilityPermissions SHALL have LEARN=False (cascading to all dependent)
