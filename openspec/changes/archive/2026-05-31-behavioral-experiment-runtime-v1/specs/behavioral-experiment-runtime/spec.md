## ADDED Requirements

### Requirement: Intervention dimension taxonomy
The system SHALL maintain a fixed enumeration of intervention dimensions, each representing a behavioral variable that experiments may operate on. Dimensions SHALL include: `EMPATHY_INTENSITY`, `ACTION_PRESSURE`, `INFO_DENSITY`, `LOCATION_OPTION_COUNT`, `MEMORY_INJECTION`, `EXPLANATION_STYLE`, `UNDERSTOODNESS_STYLE`. Each dimension SHALL have a name, description, and the set of allowed variant values.

#### Scenario: Dimension registry lookup
- **WHEN** the system resolves an experiment's dimension
- **THEN** the dimension is validated against the fixed taxonomy and rejected if unknown

#### Scenario: Dimension variant values are constrained
- **WHEN** an experiment defines a variant for `INFO_DENSITY`
- **THEN** the variant value SHALL be one of the allowed values for that dimension (e.g., `minimal`, `standard`, `rich`)

### Requirement: Experiment definition with single dimension
The system SHALL store experiment definitions in an `experiment_definitions` table with fields: `experiment_id` (unique string), `name`, `hypothesis`, `dimension` (one of the taxonomy dimensions), `start_date`, `end_date`, `min_sample_size`, `status` (draft/active/paused/completed/archived), and `created_by`. Each experiment SHALL operate on exactly one dimension. At most one experiment per dimension SHALL be active at a time.

#### Scenario: Create experiment on single dimension
- **WHEN** an admin creates experiment `exp_empathy_001` with dimension `EMPATHY_INTENSITY` and status `active`
- **THEN** the experiment is persisted and retrievable by `experiment_id`

#### Scenario: Reject overlapping active experiment
- **WHEN** a new experiment with dimension `EMPATHY_INTENSITY` is activated while another experiment on `EMPATHY_INTENSITY` is already active
- **THEN** the system SHALL reject the activation and return an error indicating dimension conflict

#### Scenario: Experiments on different dimensions coexist
- **WHEN** experiment `exp_empathy_001` (EMPATHY_INTENSITY) is active and experiment `exp_density_001` (INFO_DENSITY) is activated
- **THEN** both experiments SHALL be active simultaneously (non-overlapping dimensions)

### Requirement: Dimension variant definitions
The system SHALL store dimension variants in a `dimension_variants` table with fields: `experiment_definition_id` (FK), `variant_name` (string), `variant_value` (dimension-specific value), `parameter_overrides` (JSONB containing intervention dial parameters), and `is_control` (boolean). Each experiment SHALL define at least two variants, one of which MUST be the control.

#### Scenario: Variant with parameter overrides
- **WHEN** a variant for `EMPATHY_INTENSITY` with `variant_value: "high"` is defined
- **THEN** `parameter_overrides` SHALL contain at minimum `{"empathy_weight": 0.9}` (or equivalent dial parameter)

#### Scenario: Control variant is mandatory
- **WHEN** an experiment is created with only one variant
- **THEN** the system SHALL reject the creation requiring at least two variants with exactly one marked `is_control`

### Requirement: Deterministic variant assignment
The system SHALL assign users to experiment variants using `SHA256(user_id + experiment_id)` to compute a hash bucket (0-99). The bucket range SHALL be split evenly across variants. Assignment SHALL be deterministic: the same user always receives the same variant across all sessions for the same experiment. A `variant_assignments` table SHALL persist assignments with fields: `user_id`, `experiment_definition_id`, `variant_name`, `hash_bucket`, `assigned_at`.

#### Scenario: First-time user assignment
- **WHEN** user `user_id=42` triggers the pipeline during active experiment `exp_empathy_001` for the first time
- **THEN** the system computes hash bucket, maps to variant, persists a `variant_assignments` row, and returns the assigned variant

#### Scenario: Returning user consistency
- **WHEN** user `user_id=42` triggers the pipeline again for the same experiment
- **THEN** the system returns the previously assigned variant from `variant_assignments` (no re-computation)

#### Scenario: No active experiment
- **WHEN** no experiment is active for the current dimension
- **THEN** variant resolution returns `None` and the pipeline proceeds with default behavior

### Requirement: Exposure record creation
The system SHALL create an `exposure_records` row for every pipeline execution where an experiment variant is active. The exposure record SHALL capture: `session_id` (FK), `experiment_definition_id` (FK), `variant_name`, `applied_parameters` (JSONB — the final intervention dial parameters after all overrides and safety adjustments), `behavioral_state_snapshot` (JSONB — frozen snapshot of the user's behavioral state at exposure time), `policy_applied` (string), and `created_at`. The exposure record SHALL be created BEFORE recommendation generation and persisted even if the pipeline fails.

#### Scenario: Exposure recorded on pipeline execution
- **WHEN** a user in the `high_empathy` variant triggers the pipeline
- **THEN** an `exposure_records` row is created with `variant_name="high_empathy"`, `applied_parameters` containing the final dial settings, and `behavioral_state_snapshot` containing the user's state at that moment

#### Scenario: Exposure persisted on pipeline failure
- **WHEN** the pipeline fails after experiment context is set but before recommendation generation
- **THEN** the `exposure_records` row is still persisted with a `pipeline_outcome: "failed"` marker

#### Scenario: No experiment — no exposure
- **WHEN** no experiment is active for the user
- **THEN** no `exposure_records` row is created for that session

### Requirement: Experiment lifecycle management
The system SHALL support experiment lifecycle transitions: `draft → active → paused/completed → archived`. Each transition SHALL be audited with a timestamp and operator. An experiment in `draft` status SHALL NOT assign variants. An experiment in `paused` status SHALL NOT assign new variants but SHALL continue attributing outcomes for existing assignments. An experiment in `archived` status SHALL NOT participate in any runtime operations.

#### Scenario: Draft experiment does not assign
- **WHEN** the pipeline runs and the only matching experiment is in `draft` status
- **THEN** no variant is assigned and no exposure record is created

#### Scenario: Paused experiment preserves attributions
- **WHEN** an experiment is paused while users have outstanding outcomes
- **THEN** attribution records continue to be created for those users when outcomes are evaluated

#### Scenario: Archived experiment is invisible
- **WHEN** the pipeline resolves experiments for a user
- **THEN** archived experiments are excluded from resolution

### Requirement: Experiment archival policy
The system SHALL archive experiments automatically when: (a) `end_date` has passed AND all outstanding outcome evaluations (24h and 7d windows) have completed, OR (b) an admin manually archives. Archived experiments SHALL retain all data (assignments, exposures, attributions, insights) for audit but SHALL NOT participate in runtime operations.

#### Scenario: Auto-archive after evaluation windows
- **WHEN** an experiment's `end_date` was 10 days ago and all outcome evaluations are complete
- **THEN** the experiment status transitions to `archived`

#### Scenario: Manual archive with pending evaluations
- **WHEN** an admin archives an experiment with outstanding 7-day evaluations
- **THEN** the experiment is archived and pending evaluations continue processing until completion
