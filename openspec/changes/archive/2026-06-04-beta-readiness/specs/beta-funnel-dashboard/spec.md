## ADDED Requirements

### Requirement: Beta funnel metrics endpoint
The system SHALL expose `GET /api/v1/metrics/beta` that returns aggregated funnel metrics from InteractionLog data. The endpoint SHALL be read-only and require no authentication beyond device identity.

#### Scenario: Full funnel metrics
- **WHEN** the metrics endpoint is called
- **THEN** the response contains `users` (unique user count), `sessions` (total sessions), `funnel` (object with counts for each stage), `rates` (object with conversion rates), and `period_days` (default 7)

### Requirement: Funnel stage counting
The system SHALL count unique users who reached each funnel stage by querying InteractionLog event types.

#### Scenario: Funnel stages
- **WHEN** the system counts funnel stages
- **THEN** it counts: `emotion_input` (session_started events), `recommendation_generated` (recommendation_delivered events), `navigation_started` (navigation_opened events), `departure_confirmed` (departure_started events), `arrival_confirmed` (arrival_confirmed events), `reflection_submitted` (reflection_submit events)

### Requirement: Conversion rate calculation
The system SHALL calculate conversion rates between adjacent funnel stages.

#### Scenario: Conversion rates
- **WHEN** funnel data exists
- **THEN** the response includes: `recommendation_to_navigation` (navigation_started / recommendation_generated), `navigation_to_arrival` (arrival_confirmed / navigation_started), `arrival_to_reflection` (reflection_submitted / arrival_confirmed)

### Requirement: 7-day return rate
The system SHALL calculate the percentage of users who returned within 7 days of their first session.

#### Scenario: Return rate calculation
- **WHEN** the metrics endpoint is called
- **THEN** `repeat_rate` is the percentage of users with >= 2 sessions within the period

### Requirement: Sample size annotation
The system SHALL annotate metrics with sample sizes. Metrics based on fewer than 10 data points SHALL be marked as unreliable.

#### Scenario: Low sample size
- **WHEN** fewer than 10 users have generated events in the period
- **THEN** the response includes `sample_size_warning: true` and rates are still computed but flagged

### Requirement: Abandonment rate
The system SHALL calculate the ratio of abandoned action sessions to total action sessions.

#### Scenario: Abandonment rate
- **WHEN** there are action sessions in the period
- **THEN** `abandonment_rate` is `abandoned_count / total_action_sessions`
