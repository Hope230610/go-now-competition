## MODIFIED Requirements

### Requirement: Multi-timescale preference state
The system SHALL maintain separate `LongitudinalPreferenceState` records per user per signal key per timescale. Four timescales SHALL be supported: `session` (current session only), `short` (7-day rolling window), `medium` (30-day rolling window), `long` (90-day rolling window). Each timescale SHALL have independent value, confidence, observation_count, and decay_rate. The existing single-timescale `PreferenceSignal` model SHALL be extended to support these four timescales.

#### Scenario: Four timescales maintained independently
- **WHEN** the system processes preference evidence for signal `outdoor_affinity`
- **THEN** it SHALL update four separate states: session, short, medium, long — each with its own value and confidence

#### Scenario: Session state resets each session
- **WHEN** a new emotion session begins for a user
- **THEN** the session-timescale states SHALL be reset to baseline (value 0.5, confidence 0.0)

### Requirement: Timescale-specific decay rates
Each timescale SHALL have its own decay half-life: session = 0 days (resets), short = 7 days, medium = 30 days, long = 90 days. Decay applies to confidence, not value. The existing `decay_rate` field on `PreferenceSignal` SHALL be supplemented with per-timescale decay rates.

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

### Requirement: Preference profile generation
The signal aggregator SHALL produce a `PreferenceProfile` that summarizes all active signals for a user. The profile SHALL be used as input to adaptive scoring. Profile composition SHALL use weighted timescale contribution: session (0.1), short (0.3), medium (0.35), long (0.25), weighted by each timescale's confidence.

#### Scenario: Profile includes all above-threshold signals
- **WHEN** a user has 8 signals with confidence >= 0.1
- **THEN** the `PreferenceProfile` SHALL contain all 8 signals with their current value and confidence

#### Scenario: Empty profile for new user
- **WHEN** a user has no behavior events
- **THEN** the `PreferenceProfile` SHALL be empty (no signals) and scoring SHALL use fixed weights

#### Scenario: Multi-timescale profile composition
- **WHEN** a user has `outdoor_affinity` with session=0.8/conf=0.0, short=0.7/conf=0.6, medium=0.6/conf=0.7, long=0.5/conf=0.8
- **THEN** composed value SHALL incorporate all timescales weighted by their contribution factors and confidence

### Requirement: Signal computation is async
Signal extraction and aggregation SHALL run as a post-session job, not inline with the recommendation pipeline. This SHALL extend to longitudinal state updates — they SHALL be computed asynchronously after session completion.

#### Scenario: Signal extraction does not block pipeline
- **WHEN** the recommendation pipeline executes
- **THEN** it SHALL NOT wait for signal extraction; it uses the last-computed PreferenceProfile

#### Scenario: Signal extraction triggered after feedback
- **WHEN** a user submits recommendation feedback
- **THEN** the system SHALL enqueue an async signal extraction job for that user

#### Scenario: Longitudinal state update async
- **WHEN** a session completes
- **THEN** longitudinal preference state updates, recovery cycle analysis, and temporal profile updates SHALL be enqueued as async jobs
