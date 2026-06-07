## ADDED Requirements

### Requirement: Automated L0-L4 measurement
The reality validation system SHALL provide automated measurement of behavioral success levels L0-L3 for testing purposes. L4 (real-world action) remains manual/self-report.

#### Scenario: L0 automated check
- **WHEN** a test session completes with a successful API response
- **THEN** L0 SHALL be automatically validated (recommendation delivered, decision_integrity present)

#### Scenario: L1 simulated check
- **WHEN** a test session's emotion analysis is compared against the ground-truth emotional profile
- **THEN** L1 SHALL be scored using the emotional alignment assertion (emotional-integrity-testing spec)

#### Scenario: L2 automated check
- **WHEN** a test session completes without regeneration events
- **THEN** L2 SHALL be validated (no "换一个" clicks in the test event log)

#### Scenario: L3 automated check
- **WHEN** a test session includes departure_clicked, route_viewed, or recommendation_saved events
- **THEN** L3 SHALL be validated as achieved

### Requirement: Measurement protocol assertion contract
Each L0-L3 level SHALL have a machine-readable assertion contract that maps the qualitative success level to quantitative test assertions.

#### Scenario: L1 contract definition
- **WHEN** the L1 measurement contract is loaded
- **THEN** it SHALL define: emotion_alignment_threshold (≥ 0.6), intensity_tolerance (±0.3), compatible_emotions list

#### Scenario: L2 contract definition
- **WHEN** the L2 measurement contract is loaded
- **THEN** it SHALL define: max_regeneration_count (0), min_dwell_time_seconds (30), no_independent_search (true)

#### Scenario: L3 contract definition
- **WHEN** the L3 measurement contract is loaded
- **THEN** it SHALL define: required_events list (departure_clicked OR route_viewed OR recommendation_saved)

### Requirement: Calibration scenario coverage
The reality validation system SHALL provide a set of standardized calibration scenarios that test emotional resonance across common user states.

#### Scenario: Standard scenario set
- **WHEN** the calibration scenario set is loaded
- **THEN** it SHALL contain at least 10 scenarios covering: sadness, anxiety, fatigue, loneliness, excitement, confusion, stress, boredom, happiness, and mixed emotions

#### Scenario: Each scenario has ground truth
- **WHEN** a calibration scenario is loaded
- **THEN** it SHALL include: input_text, expected_emotion_compatibility, expected_archetype_category, expected_pressure_ceiling (≤ 0.3), expected_warmth_floor (≥ 0.7)
