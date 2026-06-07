## ADDED Requirements

### Requirement: Governance lifecycle states
The governance pipeline SHALL maintain an internal lifecycle state machine with states: IDLE, SCORING, COMPUTING, VALIDATING, PAUSING, COMPLETE, DEGRADED, REJECTED, FROZEN. The state SHALL be tracked within `governance_pipeline.py` and SHALL NOT be exposed to the stage pipeline or external callers.

#### Scenario: Normal flow through all states
- **WHEN** the governance pipeline runs successfully
- **THEN** the state SHALL transition: IDLE → SCORING → COMPUTING → VALIDATING → PAUSING → COMPLETE

#### Scenario: Risk scoring failure
- **WHEN** RiskScorer raises an exception during SCORING state
- **THEN** the state SHALL transition to DEGRADED and the pipeline SHALL continue with default risk profile (all dimensions = 0.0, action = WARN)

### Requirement: State transitions produce audit events
Each state transition SHALL produce a corresponding audit event entry. SCORING→COMPUTING produces risk_scored, COMPUTING→VALIDATING produces reward_computed, VALIDATING→PAUSING produces reward_{accepted|rejected|ignored}, PAUSING→COMPLETE produces adaptive_learning_paused (if triggered).

#### Scenario: Every transition logged
- **WHEN** the governance pipeline transitions from SCORING to COMPUTING
- **THEN** a risk_scored audit entry SHALL be appended to the audit buffer

#### Scenario: DEGRADED state logs warning
- **WHEN** the pipeline enters DEGRADED state
- **THEN** a governance_degraded audit entry SHALL be logged with the failure reason

### Requirement: Terminal state semantics
COMPLETE means the pipeline finished and the reward was accepted or ignored. REJECTED means PreRewardValidator blocked the reward. FROZEN means AdaptiveLearningPauseGate froze the adaptive layer. Only COMPLETE allows downstream adaptive processing. REJECTED and FROZEN are terminal for the current governance run.

#### Scenario: COMPLETE allows adaptive refresh
- **WHEN** governance state is COMPLETE and validation decision is ACCEPT
- **THEN** the downstream ADAPTIVE_REFRESH stage SHALL proceed

#### Scenario: REJECTED blocks adaptive refresh
- **WHEN** governance state is REJECTED
- **THEN** the downstream ADAPTIVE_REFRESH stage SHALL be SKIPPED

#### Scenario: FROZEN blocks adaptive refresh
- **WHEN** governance state is FROZEN
- **THEN** the downstream ADAPTIVE_REFRESH stage SHALL be SKIPPED and the pause state SHALL be persisted

### Requirement: DEGRADED resilience
When the pipeline enters DEGRADED state due to RiskScorer failure, it SHALL use a default RiskProfile (all dimensions 0.0, governance_action WARN) and continue. PreRewardValidator SHALL still run with the degraded profile. The degradation reason SHALL be recorded in GovernanceResult.warnings.

#### Scenario: Degraded risk scoring still validates rewards
- **WHEN** RiskScorer fails and pipeline enters DEGRADED
- **THEN** PreRewardValidator SHALL run with default RiskProfile and the reward SHALL be validated normally

#### Scenario: Degradation reason captured
- **WHEN** the pipeline completes in DEGRADED state
- **THEN** GovernanceResult.warnings SHALL contain the RiskScorer error message
