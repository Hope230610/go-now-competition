## ADDED Requirements

### Requirement: Reality Reconnection Score computation
The system SHALL compute a Reality Reconnection Score (RRS) per action session as a weighted composite of five category scores. RRS SHALL be a float between 0.0 and 1.0.

#### Scenario: Full signal vector produces RRS
- **WHEN** a `PseudoRealitySignal` record has all six signal categories populated with confidence ≥ 0.3
- **THEN** RRS SHALL be computed as: 0.25 × activation_score + 0.20 × reality_contact_score + 0.20 × (1.0 - abandonment_penalty) + 0.20 × reflection_stability + 0.15 × trajectory_improvement

#### Scenario: Missing reality contact (session still active)
- **WHEN** an action session is still in NAVIGATING or DEPARTED state (no closure yet)
- **THEN** reality_contact_score and reflection_stability SHALL be set to 0.0, and remaining weights SHALL be renormalized: activation 0.36, abandonment 0.29, trajectory 0.22

#### Scenario: First session with no trajectory data
- **WHEN** the user has fewer than 2 completed `PseudoRealitySignal` records
- **THEN** trajectory_improvement SHALL be set to 0.5 (neutral prior) and remaining weights SHALL not be renormalized

### Requirement: RRS confidence level
Each RRS score SHALL carry a confidence value between 0.0 and 1.0, computed from the average confidence of the contributing signal categories.

#### Scenario: High-confidence RRS
- **WHEN** all five contributing category scores have confidence ≥ 0.8
- **THEN** RRS confidence SHALL be ≥ 0.8

#### Scenario: Low-confidence RRS
- **WHEN** 3 of 5 contributing categories have confidence < 0.3
- **THEN** RRS confidence SHALL be < 0.4

#### Scenario: Degraded signal produces low-confidence RRS
- **WHEN** the signal vector was computed in degraded mode (computation failure)
- **THEN** RRS confidence SHALL be 0.1

### Requirement: RRS feeds InterventionDial strength
The InterventionDial SHALL accept RRS as an input parameter. RRS SHALL modulate the empathy_weight and action_weight of the `InterventionProfile`. Higher RRS values SHALL allow slightly stronger action prompts; lower RRS values SHALL shift toward empathy.

#### Scenario: High RRS increases action weight
- **WHEN** RRS ≥ 0.7 with confidence ≥ 0.5
- **THEN** action_weight SHALL be increased by up to 0.1 above the policy default, and empathy_weight SHALL be decreased proportionally

#### Scenario: Low RRS increases empathy weight
- **WHEN** RRS ≤ 0.3 with confidence ≥ 0.5
- **THEN** empathy_weight SHALL be increased by up to 0.15 above the policy default, and action_weight SHALL be decreased proportionally

#### Scenario: Low-confidence RRS ignored
- **WHEN** RRS confidence < 0.3
- **THEN** the InterventionDial SHALL NOT use RRS for strength calibration — it SHALL use the policy default strength only

### Requirement: RRS stored per session
The system SHALL persist the computed RRS in a `RealityReconnectionScore` record linked to the `ActionSession`. The record SHALL store: RRS value, confidence, component category scores, contributing signal count, and computation timestamp.

#### Scenario: RRS record created on session closure
- **WHEN** an action session reaches ARRIVED, ABANDONED, or REFLECTED
- **THEN** a `RealityReconnectionScore` record SHALL be created with the final RRS computation

#### Scenario: RRS record updated on state transition
- **WHEN** an action session transitions from NAVIGATING to DEPARTED (intermediate scoring)
- **THEN** an existing RRS record for this session SHALL be updated with the intermediate RRS, retaining the final score when the session closes

### Requirement: RRS per-user isolation
The system SHALL NOT use one user's RRS data to influence another user's scoring or intervention calibration.

#### Scenario: Individual RRS computation
- **WHEN** computing RRS for user A
- **THEN** the system SHALL only use `PseudoRealitySignal` records belonging to user A for trajectory_improvement computation

### Requirement: Reality Tolerance Index
The system SHALL compute a Reality Tolerance Index (RTI) per user, aggregating across recent sessions (last 14 days). RTI SHALL measure the user's capacity to sustain reality contact without emotional collapse. RTI SHALL be a float between 0.0 and 1.0.

#### Scenario: High tolerance user
- **WHEN** a user consistently shows dwell_stability ≥ 0.6 and rapid_return_frequency ≤ 0.2 across recent sessions
- **THEN** RTI SHALL be ≥ 0.7

#### Scenario: Low tolerance user
- **WHEN** a user shows high rapid_return_frequency (≥ 0.5) or emotional collapse signals (reflection_sentiment drops > 0.4 after reality contact)
- **THEN** RTI SHALL be ≤ 0.3

#### Scenario: RTI influences RRS weight distribution
- **WHEN** RTI < 0.3 for a user
- **THEN** the reality_contact component weight in RRS SHALL be reduced from 0.20 to 0.10, redistributing to reflection_stability (increased to 0.30) — acknowledging that low-tolerance users need less reality-contact emphasis
