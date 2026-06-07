## ADDED Requirements

### Requirement: Recovery cycle profile
The system SHALL maintain a `RecoveryCycleProfile` per user that models emotional recovery patterns across sessions. The profile SHALL track: recovery velocity (average state improvement between sessions), recovery duration (sessions between negative state and first positive state), relapse interval (sessions between positive state and next negative state), stabilization window (consecutive sessions with state variance below threshold), and resilience score (ratio of recovery attempts to successful recoveries).

#### Scenario: Profile created after minimum sessions
- **WHEN** a user has completed at least 3 emotion sessions
- **THEN** a `RecoveryCycleProfile` SHALL be created with initial values computed from available session pairs

#### Scenario: Profile not created for new user
- **WHEN** a user has fewer than 3 emotion sessions
- **THEN** no `RecoveryCycleProfile` SHALL exist and the system SHALL treat recovery data as unavailable

### Requirement: Session-pair recovery analysis
The system SHALL analyze recovery by computing deltas between consecutive emotion sessions. Each session pair produces: emotion_delta (valence change), state_category (improved / stable / declined), and time_gap (hours between sessions).

#### Scenario: Positive recovery between sessions
- **WHEN** session N has valence -0.4 and session N+1 (6 hours later) has valence 0.1
- **THEN** the pair SHALL produce emotion_delta: 0.5, state_category: "improved", time_gap: 6

#### Scenario: Decline between sessions
- **WHEN** session N has valence 0.2 and session N+1 (24 hours later) has valence -0.3
- **THEN** the pair SHALL produce emotion_delta: -0.5, state_category: "declined", time_gap: 24

#### Scenario: Stable state between sessions
- **WHEN** session N has valence -0.1 and session N+1 (12 hours later) has valence -0.05
- **THEN** the pair SHALL produce emotion_delta: 0.05, state_category: "stable", time_gap: 12

### Requirement: Recovery velocity computation
Recovery velocity SHALL be the exponential moving average of positive emotion_deltas across session pairs with state_category "improved". The EMA SHALL use α = 0.3, giving more weight to recent recovery events.

#### Scenario: Recovery velocity after multiple improvements
- **WHEN** a user has session pairs with emotion_deltas [0.3, 0.5, 0.2, 0.6] where all are "improved"
- **THEN** recovery velocity SHALL be the EMA of these values, weighted toward recent observations

#### Scenario: Recovery velocity with mixed outcomes
- **WHEN** a user has session pairs with state_categories ["improved", "declined", "improved", "stable"]
- **THEN** recovery velocity SHALL only incorporate the "improved" pairs (deltas 0.3 and 0.2)

### Requirement: Relapse interval tracking
The system SHALL track the number of sessions between a positive state (valence > 0.2) and the next negative state (valence < -0.2). The relapse interval SHALL be the EMA of the last 5 such intervals.

#### Scenario: Frequent relapses detected
- **WHEN** a user's relapse intervals are [2, 1, 3, 2, 1] sessions
- **THEN** relapse_interval SHALL be approximately 1.8 sessions (EMA of recent intervals)

#### Scenario: Infrequent relapses detected
- **WHEN** a user's relapse intervals are [10, 12, 8, 15] sessions
- **THEN** relapse_interval SHALL be approximately 11.25 sessions

### Requirement: Stabilization window detection
The system SHALL detect stabilization windows as consecutive sessions where emotion state variance remains below 0.15 (on the -1.0 to 1.0 valence scale). Stabilization windows SHALL be tracked by duration (session count).

#### Scenario: Stabilization window detected
- **WHEN** a user has 5 consecutive sessions with valences [0.1, 0.15, 0.08, 0.12, 0.1]
- **THEN** a stabilization window of duration 5 SHALL be recorded (variance ≈ 0.0007, well below 0.15)

#### Scenario: No stabilization during volatile state
- **WHEN** a user has sessions with valences [-0.3, 0.4, -0.2, 0.5, -0.1]
- **THEN** no stabilization window SHALL be detected (variance well above 0.15)

### Requirement: Resilience score
Resilience score SHALL be computed as: (count of "improved" session pairs) / (total session pairs where initial state was negative). The score SHALL range from 0.0 to 1.0.

#### Scenario: High resilience
- **WHEN** a user has 8 session pairs starting from negative state, and 7 resulted in "improved"
- **THEN** resilience_score SHALL be 0.875

#### Scenario: Low resilience
- **WHEN** a user has 6 session pairs starting from negative state, and only 1 resulted in "improved"
- **THEN** resilience_score SHALL be approximately 0.167

### Requirement: Recovery profile decay
Recovery cycle profile values SHALL decay toward baseline when not reinforced by new session data. Decay SHALL use a 30-day half-life for velocity and resilience, 60-day half-life for relapse interval and stabilization window.

#### Scenario: Velocity decays after inactivity
- **WHEN** recovery_velocity is 0.6 and no new sessions occur for 30 days
- **THEN** velocity SHALL decay to approximately 0.3

#### Scenario: New session resets decay
- **WHEN** velocity has decayed to 0.3 and a new "improved" session pair occurs
- **THEN** velocity SHALL update via EMA incorporating the new delta, not the decayed value

### Requirement: Recovery profile minimum confidence
The recovery cycle profile SHALL include a confidence field that ramps with observation count. Confidence SHALL be: min(0.9, session_pair_count / 10). Profiles below confidence 0.3 SHALL NOT influence scoring or intervention decisions.

#### Scenario: Low-confidence profile excluded from scoring
- **WHEN** a user has 2 session pairs (confidence = 0.2)
- **THEN** recovery cycle data SHALL NOT influence recommendation scoring

#### Scenario: High-confidence profile used in scoring
- **WHEN** a user has 10 session pairs (confidence = 0.9)
- **THEN** recovery cycle data SHALL influence scoring via recovery-aware weighting

### Requirement: Overfitting prevention
The recovery cycle engine SHALL NOT extrapolate recovery patterns from fewer than 3 session pairs. Single recovery events SHALL be treated as noise. The engine SHALL cap maximum recovery velocity at 0.8 to prevent overconfidence from small samples.

#### Scenario: Single improvement not treated as pattern
- **WHEN** a user has exactly 1 "improved" session pair
- **THEN** recovery_velocity SHALL remain at 0.0 (baseline) — insufficient data

#### Scenario: Velocity capped regardless of evidence
- **WHEN** a user has 20 session pairs all with emotion_delta > 0.8
- **THEN** recovery_velocity SHALL NOT exceed 0.8

### Requirement: Recovery profile is per-user isolated
The system SHALL NOT use one user's recovery cycle profile to influence another user's recommendations or scoring.

#### Scenario: Individual profile isolation
- **WHEN** computing recovery data for user A
- **THEN** the system SHALL only use session pairs belonging to user A
