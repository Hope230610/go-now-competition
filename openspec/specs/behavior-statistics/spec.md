## ADDED Requirements

### Requirement: Success rate aggregation
The system SHALL compute `emotion → scenario → success_rate` from feedback data, where success is defined as `went_out == true AND satisfaction >= 4`.

#### Scenario: Successful outcome increases success rate
- **WHEN** feedback is submitted with `went_out: true, satisfaction: 5` for emotion="fatigue", scenario="nature"
- **THEN** the success count for `fatigue→nature` increments by 1

#### Scenario: Failed outcome does not increase success rate
- **WHEN** feedback is submitted with `went_out: false` for emotion="fatigue", scenario="nature"
- **THEN** the attempt count for `fatigue→nature` increments by 1 but the success count does not

#### Scenario: Low satisfaction does not count as success
- **WHEN** feedback is submitted with `went_out: true, satisfaction: 2`
- **THEN** the attempt count increments but the success count does not (satisfaction < 4)

### Success rate computation
The system SHALL compute success rate as `successes / attempts` for each emotion→scenario pair.

#### Scenario: Compute rate with sufficient data
- **WHEN** emotion="fatigue", scenario="nature" has 10 attempts and 7 successes
- **THEN** the success rate is 0.70

#### Scenario: Insufficient data returns no signal
- **WHEN** an emotion→scenario pair has fewer than 10 attempts
- **THEN** no success rate is computed (scoring falls back to default)

### Success rate storage
The system SHALL store success rates in a structure accessible to the scoring service.

#### Scenario: Storage structure
- **WHEN** feedback is processed
- **THEN** the system maintains `attempts`, `successes`, and `avg_satisfaction` per emotion→scenario pair

### Usage restriction
The success rate data SHALL be used only for: (1) scoring `history_boost` in the minimal-scoring system, (2) debugging insight, and (3) product validation queries.

#### Scenario: Not used for user profiling
- **WHEN** success rates are computed
- **THEN** no individual user profile is created or updated beyond the aggregate statistics

#### Scenario: Not used for UI display
- **WHEN** success rates are computed
- **THEN** no success rate data is returned in any API response to the frontend
