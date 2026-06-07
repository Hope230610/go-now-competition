## ADDED Requirements

### Requirement: Runtime state definitions
The system SHALL define 6 runtime states: ACTIVE, DEGRADED, SHADOW, FREEZE, RECOVERING, REVALIDATING. Each state SHALL have concrete behavioral semantics for learning, policy writing, personalization, experimentation, shadow behavior, and recovery path.

#### Scenario: All states defined
- **WHEN** the runtime state model is loaded
- **THEN** it SHALL contain exactly 6 states with defined semantics

### Requirement: ACTIVE state semantics
In ACTIVE state: all capabilities enabled, no shadow logging, normal pipeline execution. This is the default state when governance action is ALLOW.

#### Scenario: ACTIVE allows everything
- **WHEN** runtime state is ACTIVE
- **THEN** all capabilities SHALL be True and shadow logging SHALL be inactive

### Requirement: DEGRADED state semantics
In DEGRADED state: learning at reduced confidence, policy writing enabled, personalization enabled, experiment disabled, shadow at reduced capacity. Recovery: automatic when the failing component recovers.

#### Scenario: DEGRADED disables experiments
- **WHEN** runtime state is DEGRADED
- **THEN** EXPERIMENT SHALL be False, others may be True

### Requirement: SHADOW state semantics
In SHADOW state: learning enabled, policy writing blocked, personalization enabled, experiment disabled, full shadow logging active. Recovery: capability restore via governance action.

#### Scenario: SHADOW logs proposed
- **WHEN** runtime state is SHADOW
- **THEN** proposed values SHALL be computed and logged, but not applied

### Requirement: FREEZE state semantics
In FREEZE state: all learning blocked, policy writing blocked, personalization read-only, experiments blocked, shadow computation stopped. Recovery: 24h cooldown + manual governance clear.

#### Scenario: FREEZE stops everything
- **WHEN** runtime state is FREEZE
- **THEN** all capabilities SHALL be False and shadow computation SHALL stop

### Requirement: RECOVERING state semantics
In RECOVERING state: capabilities restored gradually over configurable ramp-up period. Learning restored first, then policy writing, then experimentation. Shadow logging active during recovery.

#### Scenario: RECOVERING restores gradually
- **WHEN** runtime state transitions to RECOVERING
- **THEN** LEARN SHALL be restored immediately, WRITE_POLICY after 1h, EXPERIMENT after 4h

### Requirement: REVALIDATING state semantics
In REVALIDATING state: all capabilities blocked, risk re-assessment in progress. System waits for RiskScorer to produce a new RiskProfile before transitioning to ACTIVE, SHADOW, or FREEZE.

#### Scenario: REVALIDATING waits for risk assessment
- **WHEN** runtime state is REVALIDATING
- **THEN** all capabilities SHALL be False until new RiskProfile is computed
