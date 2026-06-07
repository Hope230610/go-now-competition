## ADDED Requirements

### Requirement: Outcome evaluation attribution linkage
When an outcome evaluation record is created, the system SHALL check for a matching exposure record via the recommendation's session. If an exposure record exists, the system SHALL populate the outcome evaluation record's `attribution_record_id` FK and create a corresponding `attribution_records` row linking the exposure to the outcome evaluation. This linkage SHALL occur automatically within the circulation job's outcome evaluation stage.

#### Scenario: Outcome evaluation with attribution
- **WHEN** a 24h outcome evaluation is computed for a recommendation from session 123 that has an exposure record
- **THEN** an `attribution_records` row is created linking the exposure record to the outcome evaluation, and the outcome evaluation's `attribution_record_id` is populated

#### Scenario: Outcome evaluation without attribution
- **WHEN** a 24h outcome evaluation is computed for a recommendation from a session with no exposure record (pre-experiment or non-experiment session)
- **THEN** the outcome evaluation proceeds normally with `attribution_record_id: null`

### Requirement: Feedback submission with experiment metadata
The feedback submission endpoint SHALL persist experiment attribution metadata alongside the feedback. When feedback is submitted for a recommendation that has an active experiment context, the system SHALL store the experiment variant and dimension in the feedback record for downstream analysis.

#### Scenario: Feedback with experiment context
- **WHEN** feedback is submitted for a recommendation from a session with `experiment_context.variant="high_empathy"`
- **THEN** the feedback record includes `experiment_variant: "high_empathy"` and `experiment_dimension: "EMPATHY_INTENSITY"`

#### Scenario: Feedback without experiment context
- **WHEN** feedback is submitted for a recommendation from a session with no experiment context
- **THEN** the feedback record has `experiment_variant: null` and `experiment_dimension: null`
