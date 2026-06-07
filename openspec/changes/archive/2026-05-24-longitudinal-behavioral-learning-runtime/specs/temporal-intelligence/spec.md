## ADDED Requirements

### Requirement: Temporal behavior profile
The system SHALL maintain a `TemporalBehaviorProfile` per user that models time-based behavioral patterns. The profile SHALL contain: time_of_day_matrix (24 hour slots), day_of_week_matrix (7 day slots), session_frequency (average sessions per week), and active_hours (hours with >0.1 activity probability).

#### Scenario: Profile created after sufficient data
- **WHEN** a user has at least 10 sessions across 7+ days
- **THEN** a `TemporalBehaviorProfile` SHALL be created with initial matrix values

#### Scenario: Profile not created for sparse data
- **WHEN** a user has fewer than 10 sessions or sessions within fewer than 3 days
- **THEN** no `TemporalBehaviorProfile` SHALL exist and temporal weighting SHALL be skipped

### Requirement: Time-of-day pattern learning
The system SHALL learn a 24-slot vector representing the user's activity probability by hour. Each slot SHALL be updated via EMA (α=0.2) when a session occurs in that hour. Values SHALL represent relative activity likelihood, normalized to sum to 1.0 across the 24 slots.

#### Scenario: Evening activity pattern emerges
- **WHEN** a user consistently has sessions at 19:00-21:00 (12 of 15 sessions)
- **THEN** slots 19, 20, 21 SHALL have values > 0.15 each, while morning slots SHALL have values < 0.02

#### Scenario: Nocturnal pattern detected
- **WHEN** a user has 8 of 10 sessions between 22:00 and 02:00
- **THEN** slots 22, 23, 0, 1 SHALL dominate the time-of-day matrix

### Requirement: Day-of-week pattern learning
The system SHALL learn a 7-slot vector representing the user's activity probability by day of week. Each slot SHALL be updated via EMA (α=0.15) when a session occurs on that day.

#### Scenario: Weekend pattern emerges
- **WHEN** a user has 10 of 12 sessions on Saturday or Sunday
- **THEN** Saturday and Sunday slots SHALL have significantly higher values than weekday slots

#### Scenario: Uniform distribution
- **WHEN** a user has sessions evenly distributed across all days
- **THEN** all 7 slots SHALL have approximately equal values (~0.143 each)

### Requirement: Session frequency tracking
Session frequency SHALL be computed as the average number of sessions per week over the last 30 days. Frequency SHALL be updated daily using EMA with α=0.1.

#### Scenario: Frequent user
- **WHEN** a user has 15 sessions in the last 30 days
- **THEN** session_frequency SHALL be approximately 3.5 sessions/week

#### Scenario: Infrequent user
- **WHEN** a user has 2 sessions in the last 30 days
- **THEN** session_frequency SHALL be approximately 0.5 sessions/week

### Requirement: Temporal weighting for scoring
The scoring system SHALL apply temporal weight to recommendations based on alignment with the user's temporal profile. A recommendation made at the user's active hour SHALL receive a weight multiplier of 1.0-1.2. A recommendation at an inactive hour SHALL receive 0.8-1.0.

#### Scenario: Recommendation at active time
- **WHEN** a user's time-of-day matrix shows peak activity at hour 20 (value 0.12) and a recommendation is made at 20:30
- **THEN** the temporal weight multiplier SHALL be 1.0-1.2

#### Scenario: Recommendation at inactive time
- **WHEN** a user's time-of-day matrix shows low activity at hour 8 (value 0.01) and a recommendation is made at 08:30
- **THEN** the temporal weight multiplier SHALL be 0.8-1.0 (not punitive, just lower weight)

### Requirement: Temporal drift handling
Temporal patterns SHALL handle behavioral drift through EMA decay. When a user's active hours shift (e.g., from evening to morning), the old pattern SHALL decay with 30-day half-life while new observations build the updated pattern.

#### Scenario: Shift from evening to morning activity
- **WHEN** a user who was active at 19:00-21:00 begins having sessions at 07:00-09:00 for 2 weeks
- **THEN** evening slots SHALL decline and morning slots SHALL rise, converging over ~30 days

#### Scenario: Stable pattern persists
- **WHEN** a user's active hours remain consistent for 60 days
- **THEN** the temporal profile SHALL show stable, high-confidence values for those hours

### Requirement: Cold-start temporal handling
For users without a TemporalBehaviorProfile, the system SHALL NOT apply temporal weighting. All hours and days SHALL be treated equally (weight 1.0).

#### Scenario: New user gets neutral temporal weight
- **WHEN** a user has no TemporalBehaviorProfile (fewer than 10 sessions)
- **THEN** temporal weight for all recommendations SHALL be 1.0 (neutral)

#### Scenario: Sparse-profile user gets dampened temporal weight
- **WHEN** a user has a TemporalBehaviorProfile with confidence below 0.3
- **THEN** temporal weight SHALL be dampened: 1.0 ± (0.1 × confidence), limiting influence

### Requirement: Weekly bucket reset
The system SHALL maintain a "current week" bucket that rotates every 7 days. At rotation, the previous week's data SHALL be incorporated into the running EMA. This prevents stale weekly data from dominating the profile.

#### Scenario: Weekly rotation on Monday
- **WHEN** the current week bucket rotates on Monday
- **THEN** the previous week's session counts SHALL update the EMA and a fresh bucket SHALL begin

#### Scenario: No sessions in a week
- **WHEN** a user has no sessions during an entire week
- **THEN** the weekly rotation SHALL still occur with no new observations — the EMA remains unchanged

### Requirement: Temporal profile is per-user isolated
The system SHALL NOT use one user's temporal profile to influence another user's recommendations.

#### Scenario: Individual profile isolation
- **WHEN** computing temporal weights for user A
- **THEN** the system SHALL only use TemporalBehaviorProfile records belonging to user A
