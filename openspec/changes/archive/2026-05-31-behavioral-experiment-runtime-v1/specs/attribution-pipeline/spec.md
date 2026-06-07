## ADDED Requirements

### Requirement: Attribution record creation
The system SHALL create an `attribution_records` row when an outcome evaluation is completed for a recommendation that has an associated exposure record. The attribution record SHALL link: `exposure_record_id` (FK), `outcome_evaluation_record_id` (FK), `experiment_definition_id` (FK), `variant_name`, `dimension`, `evaluation_window` (24h or 7d), and `attribution_confidence` (float 0-1). Attribution confidence SHALL be computed from: (a) whether the behavioral state snapshot was available, (b) time delta between exposure and evaluation, and (c) evaluation confidence from the outcome evaluator.

#### Scenario: Attribution created on outcome evaluation
- **WHEN** a 24h outcome evaluation completes for a recommendation that has an exposure record with `variant_name="low_pressure"`
- **THEN** an `attribution_records` row is created linking the exposure to the outcome evaluation with the appropriate confidence score

#### Scenario: No exposure — no attribution
- **WHEN** a 24h outcome evaluation completes for a recommendation with no associated exposure record
- **THEN** the outcome evaluation proceeds normally but no `attribution_records` row is created

#### Scenario: Attribution confidence reflects data quality
- **WHEN** the behavioral_state_snapshot is missing from the exposure record
- **THEN** the attribution_confidence SHALL be reduced by 0.2 (or equivalent penalty)

### Requirement: Behavioral state snapshot at exposure time
Each exposure record SHALL contain a `behavioral_state_snapshot` JSONB field capturing the user's behavioral state at the moment of intervention. The snapshot SHALL include: `state_label` (frozen/resistant/activated/exploratory/recovering/overloaded), `momentum` (float), `resistance` (float), `fatigue` (float), `p_go_out` (float), `trajectory_summary` (last 3 policy names), and `snapshot_timestamp`. The snapshot SHALL be computed from `BehaviorAggregator` output at exposure time, not recomputed later.

#### Scenario: Snapshot captures current state
- **WHEN** a user with `state_label: "resistant"`, `momentum: -0.2`, `resistance: 0.7` triggers the pipeline
- **THEN** the exposure record's `behavioral_state_snapshot` contains these exact values

#### Scenario: Snapshot is immutable
- **WHEN** the user's behavioral state changes in a subsequent session
- **THEN** the previous exposure record's snapshot remains unchanged

### Requirement: Delayed attribution evaluation windows
The system SHALL evaluate attribution at two windows: 24 hours and 7 days after recommendation delivery. Each window SHALL produce a separate attribution record. The 24h window SHALL evaluate immediate behavioral response (click, scroll-back, text selection, session duration). The 7d window SHALL evaluate behavioral completion (went_out, satisfaction) when available.

#### Scenario: 24h attribution evaluation
- **WHEN** 24 hours have passed since a recommendation with an active exposure record
- **THEN** the system computes 24h attribution metrics (action_rate, engagement signals) and creates an attribution record with `evaluation_window: "24h"`

#### Scenario: 7d attribution evaluation
- **WHEN** 7 days have passed since a recommendation with an active exposure record
- **THEN** the system computes 7d attribution metrics (behavioral_completion, emotion_delta) and creates an attribution record with `evaluation_window: "7d"`

#### Scenario: Missing 7d data
- **WHEN** the 7d evaluation window closes but no user feedback was received
- **THEN** the attribution record is created with `behavioral_completion: null` and `attribution_confidence` reduced

### Requirement: Attribution confidence scoring
The system SHALL compute attribution confidence as a composite score (0-1) based on: (a) behavioral_state_snapshot availability (weight 0.3), (b) evaluation confidence from the outcome evaluator (weight 0.4), and (c) time-proximity factor — closer evaluation windows score higher (weight 0.3). Attributions with confidence below 0.3 SHALL be flagged as `low_confidence` but NOT excluded from analysis.

#### Scenario: High-confidence attribution
- **WHEN** the exposure has a complete state snapshot, the outcome evaluator confidence is 0.9, and the evaluation window is 24h
- **THEN** the attribution_confidence SHALL be approximately 0.85-0.95

#### Scenario: Low-confidence flag
- **WHEN** the attribution_confidence computes to 0.25
- **THEN** the attribution record is flagged as `low_confidence` but included in analysis with appropriate weighting

### Requirement: Attribution chain traceability
The system SHALL provide a method to trace the full attribution chain for any recommendation: session → exposure record → recommendation → outcome evaluation → attribution record. This chain SHALL be queryable by session_id, experiment_id, or user_id.

#### Scenario: Trace by session
- **WHEN** an analyst queries the attribution chain for `session_id=123`
- **THEN** the system returns the complete chain: session metadata, exposure record with state snapshot, recommendation details, outcome evaluations, and attribution records

#### Scenario: Trace by experiment
- **WHEN** an analyst queries all attributions for `experiment_id="exp_empathy_001"`
- **THEN** the system returns all attribution records for that experiment, ordered by evaluation window and variant
