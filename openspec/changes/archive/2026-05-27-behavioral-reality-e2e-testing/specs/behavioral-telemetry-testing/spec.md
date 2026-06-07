## ADDED Requirements

### Requirement: Observatory signal emission test
The behavioral telemetry testing system SHALL verify that the RuntimeObservatoryService emits degradation signals correctly for known scenarios.

#### Scenario: Loop detection signal emitted
- **WHEN** a user's last 5 sessions contain the same archetype 3+ times
- **THEN** the observatory SHALL emit a `recommendation_loop` signal with severity "warning"

#### Scenario: Fatigue cascade signal emitted
- **WHEN** a user's fatigue_level increases for 3+ consecutive sessions AND success_signal decreases for 2+ sessions
- **THEN** the observatory SHALL emit a `fatigue_cascade` signal

#### Scenario: No false positive on healthy state
- **WHEN** a user's sessions show varied archetypes, stable fatigue, and improving success
- **THEN** the observatory SHALL NOT emit any degradation signals

### Requirement: Health score accuracy
The telemetry testing system SHALL verify that the runtime health score accurately reflects system state.

#### Scenario: Healthy state high score
- **WHEN** no degradation signals are flagged
- **THEN** the health score SHALL be ≥ 0.8

#### Scenario: Degraded state low score
- **WHEN** 2+ degradation signals are flagged
- **THEN** the health score SHALL be ≤ 0.5

#### Scenario: Critical state very low score
- **WHEN** a fatigue_cascade with severity "critical" is flagged
- **THEN** the health score SHALL be ≤ 0.3

### Requirement: Remediation directive generation
The telemetry testing system SHALL verify that RemediationDirectives are generated when degradation signals exceed severity thresholds.

#### Scenario: Loop triggers novelty boost
- **WHEN** recommendation_loop is flagged with severity "warning"
- **THEN** a RemediationDirective with action "increase_novelty_boost" SHALL be generated

#### Scenario: Critical fatigue triggers pacing reduction
- **WHEN** fatigue_cascade is flagged with severity "critical"
- **THEN** a RemediationDirective with action "reduce_intervention_frequency" SHALL be generated

#### Scenario: Healthy state produces no directives
- **WHEN** no degradation signals exceed their severity threshold
- **THEN** no RemediationDirectives SHALL be generated

### Requirement: Audit trail completeness test
The telemetry testing system SHALL verify that governance audit log entries are complete and traceable for every pipeline execution.

#### Scenario: Full audit trail for session
- **WHEN** a session completes the full governance pipeline
- **THEN** the audit log SHALL contain entries for: risk_scored, reward_computed, reward_decision, and adaptive_state_change

#### Scenario: Audit entry structure
- **WHEN** a governance audit entry is retrieved
- **THEN** it SHALL contain: entry_type, session_id, user_id, timestamp, decision, and context_snapshot

### Requirement: Behavioral event completeness test
The telemetry testing system SHALL verify that all required behavioral events are emitted during a complete user session lifecycle.

#### Scenario: Full session event sequence
- **WHEN** a user completes a session (input → analysis → recommendation → feedback)
- **THEN** the event log SHALL contain: recommendation_delivered, recommendation_clicked (if applicable), and feedback_submitted (if applicable)

#### Scenario: Non-blocking event failure
- **WHEN** an event emission fails (network timeout, DB error)
- **THEN** the user experience SHALL be unaffected
- **THEN** the test SHALL verify that the recommendation was still delivered successfully

### Requirement: Drift detection in telemetry
The telemetry testing system SHALL verify that the observatory correctly detects motivation decay and emotional recurrence patterns.

#### Scenario: Motivation decay detected
- **WHEN** average satisfaction for motivation-message sessions declines by ≥ 20% over 10 sessions
- **THEN** the observatory SHALL flag `motivation_decay`

#### Scenario: Emotional recurrence detected
- **WHEN** the same primary emotion appears in 4+ consecutive sessions with mood_after "same" or "worse"
- **THEN** the observatory SHALL flag `emotional_recurrence`

#### Scenario: Insufficient data produces no false flag
- **WHEN** a user has fewer than 20 completed sessions
- **THEN** motivation_decay SHALL NOT be flagged (insufficient data)
