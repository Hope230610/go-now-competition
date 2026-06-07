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

### Requirement: Behavioral loop detection
The system SHALL detect behavioral loops per user by checking: same behavioral state for 5+ consecutive circulations, same recommendation archetype for 3+ sessions, and outcome scores that show no improvement over 5 sessions. Detected loops SHALL be logged with the loop type and affected user_id.

#### Scenario: State stagnation loop detected
- **WHEN** a user's behavioral runtime state has been "recovery" for 5 consecutive circulation runs
- **THEN** a behavioral_loop event SHALL be logged with type "state_stagnation"

#### Scenario: No loop for active users
- **WHEN** a user's state transitions normally and outcome scores improve
- **THEN** no behavioral_loop event SHALL be logged

### Requirement: Learning instability detection
The system SHALL detect learning instability when: a signal's value changes by more than 0.3 between consecutive updates, or when short-term and long-term timescales diverge by more than 0.4 (cross-timescale contradiction). Instability events SHALL be logged with the affected signal_key, magnitude, and trigger context.

#### Scenario: Signal value spike detected
- **WHEN** `outdoor_affinity` changes from 0.3 to 0.7 in a single update
- **THEN** a learning_instability event SHALL be logged with signal_key "outdoor_affinity" and magnitude 0.4

#### Scenario: Stable updates do not trigger instability
- **WHEN** `indoor_affinity` changes from 0.5 to 0.55 in a single update
- **THEN** no learning_instability event SHALL be logged

### Requirement: Contradiction tracking
The system SHALL track cross-timescale contradictions and log each with: signal_key, short-term value, long-term value, divergence magnitude, and dampening action applied. Contradictions SHALL be aggregated into a per-user contradiction_count metric.

#### Scenario: Contradiction logged with full context
- **WHEN** short-term `exploration_tendency` is 0.2 and long-term is 0.8 (divergence 0.6)
- **THEN** a contradiction event SHALL be logged with all context fields and dampening_factor 0.7 applied

#### Scenario: Contradiction count increments
- **WHEN** a user has 2 contradictions logged in the current week
- **THEN** the user's contradiction_count metric SHALL be 2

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

### Requirement: Structlog trace integration
All orchestration log entries SHALL include: trace_id (format: "{user_id}:{session_id}:{unix_ts}"), stage (current stage name), latency_ms (stage execution time), outcome (success/degraded/failed), and damping_active (boolean). Structured logs SHALL use the project's existing structlog configuration.

#### Scenario: Structured log entry for successful stage
- **WHEN** signal_extraction completes successfully in 45ms
- **THEN** a structlog entry SHALL be emitted with all required fields and outcome "success"

#### Scenario: Structured log entry for failed stage
- **WHEN** recovery_update fails after 3 retries
- **THEN** a structlog entry SHALL be emitted with outcome "failed", the error message, and retry count

### Requirement: Active loop count metric
The system SHALL maintain a count of users currently flagged in a behavioral loop. This count SHALL be exposed via the runtime health endpoint and updated whenever loop detection runs.

#### Scenario: Loop count reflects active flags
- **WHEN** 3 users are currently flagged in behavioral loops
- **THEN** the active_loop_count metric SHALL be 3

#### Scenario: Loop count decreases when loops resolve
- **WHEN** a user's behavioral loop is resolved (state transitions to exploration)
- **THEN** the active_loop_count metric SHALL decrease by 1
