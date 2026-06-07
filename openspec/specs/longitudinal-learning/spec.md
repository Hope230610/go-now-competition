## ADDED Requirements

### Requirement: Multi-timescale preference state
The system SHALL maintain separate `LongitudinalPreferenceState` records per user per signal key per timescale. Four timescales SHALL be supported: `session` (current session only), `short` (7-day rolling window), `medium` (30-day rolling window), `long` (90-day rolling window). Each timescale SHALL have independent value, confidence, observation_count, and decay_rate.

#### Scenario: Four timescales maintained independently
- **WHEN** the system processes preference evidence for signal `outdoor_affinity`
- **THEN** it SHALL update four separate states: session, short, medium, long — each with its own value and confidence

#### Scenario: Session state resets each session
- **WHEN** a new emotion session begins for a user
- **THEN** the session-timescale states SHALL be reset to baseline (value 0.5, confidence 0.0)

### Requirement: Timescale-specific update logic
Each timescale SHALL update differently: session state uses the latest observation only. Short-term state uses EMA with α=0.4. Medium-term state uses EMA with α=0.2. Long-term state uses EMA with α=0.1.

#### Scenario: Session state reflects latest observation
- **WHEN** a user saves an outdoor place in the current session
- **THEN** session-timescale `outdoor_affinity` SHALL reflect the latest observation value directly

#### Scenario: Long-term state resists single-event swings
- **WHEN** a user with long-term `outdoor_affinity` at 0.7 receives a single indoor observation (value 0.2)
- **THEN** long-term value SHALL update to approximately 0.67 (minimal change due to low α)

### Requirement: Timescale-specific decay rates
Each timescale SHALL have its own decay half-life: session = 0 days (resets), short = 7 days, medium = 30 days, long = 90 days. Decay applies to confidence, not value.

#### Scenario: Short-term confidence decays after inactivity
- **WHEN** short-term confidence is 0.8 and no observations occur for 7 days
- **THEN** short-term confidence SHALL decay to approximately 0.4

#### Scenario: Long-term confidence persists through inactivity
- **WHEN** long-term confidence is 0.8 and no observations occur for 7 days
- **THEN** long-term confidence SHALL decay to approximately 0.72 (minimal decay due to 90d half-life)

### Requirement: Cross-timescale consistency check
The system SHALL detect contradictions between timescales. A contradiction occurs when short-term and long-term values diverge by more than 0.4. When detected, the system SHALL log the contradiction and apply a dampening factor (0.7) to both timescales' confidence until convergence.

#### Scenario: Contradiction detected between short and long term
- **WHEN** short-term `outdoor_affinity` is 0.2 and long-term is 0.8
- **THEN** a contradiction SHALL be logged and both timescales' confidence SHALL be multiplied by 0.7

#### Scenario: No contradiction when timescales align
- **WHEN** short-term `outdoor_affinity` is 0.6 and long-term is 0.7
- **THEN** no contradiction SHALL be detected (divergence 0.1 < 0.4 threshold)

### Requirement: Preference profile composition
The scoring system SHALL compose a `PreferenceProfile` from longitudinal states using weighted timescale contribution: session (0.1), short (0.3), medium (0.35), long (0.25). Weights SHALL be applied to signal values, weighted by each timescale's confidence.

#### Scenario: Profile composition with high confidence across timescales
- **WHEN** a user has `outdoor_affinity` with session=0.8/conf=0.0, short=0.7/conf=0.6, medium=0.6/conf=0.7, long=0.5/conf=0.8
- **THEN** composed value SHALL be approximately: 0.1×0.8×0.0 + 0.3×0.7×0.6 + 0.35×0.6×0.7 + 0.25×0.5×0.8, normalized by total confidence weight

#### Scenario: Cold-start profile uses fixed weights
- **WHEN** a user has no longitudinal preference states (new user)
- **THEN** the `PreferenceProfile` SHALL be empty and scoring SHALL use fixed default weights

### Requirement: Identity mutable — no preference locking
The longitudinal system SHALL NOT create permanent identity-level labels from long-term signals. Long-term signals represent "tendencies over the last 90 days", not "who the user is". All signals are mutable and subject to decay.

#### Scenario: Long-term signal labeled as tendency, not identity
- **WHEN** a user has long-term `outdoor_affinity` at 0.9
- **THEN** the system SHALL treat this as "strong recent tendency" — NOT as a fixed identity attribute

#### Scenario: User can override long-term tendency
- **WHEN** a user consistently saves indoor places for 30 days, shifting medium-term `indoor_affinity` to 0.8
- **THEN** the long-term `outdoor_affinity` SHALL begin declining via EMA, demonstrating the user remains capable of change

### Requirement: Anomaly detection in preference evolution
The system SHALL detect anomalous preference shifts: a value change > 0.5 within 7 days for short/medium timescales. When detected, the system SHALL flag the shift, reduce confidence temporarily (×0.5), and require 3+ confirming observations before restoring confidence.

#### Scenario: Rapid preference shift flagged
- **WHEN** short-term `social_space_affinity` changes from 0.2 to 0.8 within 3 days
- **THEN** the shift SHALL be flagged as anomalous and confidence SHALL be reduced by half

#### Scenario: Confirmed shift restores confidence
- **WHEN** the anomalous shift persists across 3 more sessions
- **THEN** confidence SHALL be restored to its pre-anomaly level

### Requirement: Longitudinal state is per-user isolated
The system SHALL NOT use one user's longitudinal preference states to influence another user's recommendations.

#### Scenario: Individual state isolation
- **WHEN** computing longitudinal preferences for user A
- **THEN** the system SHALL only use LongitudinalPreferenceState records belonging to user A

### Requirement: Cross-session behavioral adaptation validation
The system SHALL provide a replay test that proves behavioral signals change recommendation output across simulated multi-day user interactions.

#### Scenario: Recommendation changes after behavioral feedback
- **WHEN** a simulated user completes 7 days of sessions with positive feedback on outdoor places
- **THEN** the Day 7 recommendation set SHALL differ from Day 1 in at least one of: archetype selection, policy decision, or scoring dimensions

#### Scenario: Preference signals shift measurably
- **WHEN** a simulated user provides consistent positive feedback on outdoor/walking activities over 5+ sessions
- **THEN** the composed `PreferenceProfile` SHALL show measurable movement (delta > 0.1) in at least one signal key

#### Scenario: Policy evolves with behavioral state
- **WHEN** a simulated user transitions from "frozen" to "recovering" to "activated" state across sessions
- **THEN** the intervention policy SHALL change at least once (e.g., from `empathy_only` to `gentle_push`)

#### Scenario: Governance holds during adaptation
- **WHEN** the replay test runs the full 7-day simulation
- **THEN** no governance violations SHALL occur (all signals remain within permitted dimensions)
