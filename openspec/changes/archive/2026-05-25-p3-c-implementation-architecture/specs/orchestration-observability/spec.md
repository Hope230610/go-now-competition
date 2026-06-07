## MODIFIED Requirements

### Requirement: Orchestration health metrics
The system SHALL compute and expose orchestration health metrics: circulation_success_rate (% of runs completing all stages), avg_circulation_latency_ms (mean end-to-end latency), governance_block_rate (% of mutations blocked), staleness_distribution (histogram of state freshness), governance_reward_rejection_rate (% of rewards rejected by PreRewardValidator), governance_pause_count (number of active adaptive learning pauses), governance_risk_distribution (histogram of composite_risk scores across recent sessions). Metrics SHALL be recomputed on each orchestrator cycle, not polled.

#### Scenario: Health metrics reflect current orchestration state
- **WHEN** the orchestrator completes a circulation cycle
- **THEN** the health metrics SHALL be updated and available via the runtime health endpoint

#### Scenario: Degraded stages lower success rate
- **WHEN** 3 of the last 10 circulation runs had a degraded stage
- **THEN** circulation_success_rate SHALL be 0.7

#### Scenario: Governance reward metrics tracked
- **WHEN** 20 rewards are governed in a cycle and 3 are rejected
- **THEN** governance_reward_rejection_rate SHALL be 0.15

#### Scenario: Pause count reflects active freezes
- **WHEN** 2 users have active adaptive learning pauses
- **THEN** governance_pause_count SHALL be 2

### Requirement: Runtime explainability
The orchestrator SHALL maintain an explainability trace for each circulation run: which stages ran, what inputs they received, what outputs they produced, what state transitions occurred, and what governance decisions were made. The trace SHALL be queryable by trace_id. Governance reward decisions SHALL be included in the trace with full RiskProfile, ValidationDecision, and PauseState details.

#### Scenario: Trace available for debugging
- **WHEN** a developer queries the trace for a specific circulation run by trace_id
- **THEN** the system SHALL return a complete execution trace with stage-by-stage inputs, outputs, latencies, and outcomes

#### Scenario: Trace includes governance decisions
- **WHEN** governance_validation blocks a signal update
- **THEN** the trace SHALL include the blocked signal, the governance rule that triggered the block, and the timestamp

#### Scenario: Trace includes governance reward details
- **WHEN** governance_reward stage runs
- **THEN** the trace SHALL include the RiskProfile, ValidationDecision, and any PauseState changes for each evaluated reward
