## MODIFIED Requirements

### Requirement: Experiment configuration storage
The system SHALL store experiment configurations in an `experiment_configs` table with fields: `experiment_id` (unique string), `name`, `hypothesis`, `start_date`, `end_date`, `variants` (JSONB array of `{name, description}`), `min_sample_size`, and `is_active`. **The single-active-experiment constraint is relaxed**: the system SHALL allow one active experiment per intervention dimension. Experiments on different dimensions MAY be active simultaneously. Experiments on the same dimension SHALL NOT be active simultaneously. The system SHALL enforce dimension-level exclusivity at activation time.

#### Scenario: Create experiment config
- **WHEN** an admin creates an experiment with `experiment_id="exp_tone_shift_001"`, two variants, `dimension="MEMORY_INJECTION"`, and `is_active=true`
- **THEN** the config is persisted and retrievable by `experiment_id`

#### Scenario: Only one active experiment per dimension
- **WHEN** a new experiment with `dimension="MEMORY_INJECTION"` is activated while another experiment on `MEMORY_INJECTION` is active
- **THEN** the previous experiment SHALL be deactivated before the new one becomes active

#### Scenario: Experiments on different dimensions coexist
- **WHEN** experiment on `MEMORY_INJECTION` is active and a new experiment on `INFO_DENSITY` is activated
- **THEN** both experiments SHALL be active simultaneously

### Requirement: Session experiment context
The system SHALL store experiment context on the `EmotionSession` as a JSONB column `experiment_context` containing: `{experiment_id, variant, dimension, dimension_value, memory_injected, memory_surface}`. The `dimension` and `dimension_value` fields are added to support dimension-aware attribution. This context SHALL be set before pipeline execution and persisted even if the pipeline fails.

#### Scenario: Experiment context set on session
- **WHEN** a user in the ToneShift variant triggers the pipeline
- **THEN** `emotion_session.experiment_context` is set to `{"experiment_id": "exp_tone_shift_001", "variant": "ToneShift", "dimension": "MEMORY_INJECTION", "dimension_value": "enabled", "memory_injected": true, "memory_surface": "MotivationMessage"}`

#### Scenario: Control variant context
- **WHEN** a user in the Control variant triggers the pipeline
- **THEN** `experiment_context` has `"memory_injected": false` and appropriate dimension metadata

#### Scenario: Context persisted on failure
- **WHEN** the pipeline fails after experiment context is set
- **THEN** the `experiment_context` is still persisted on the session for audit

### Requirement: Deterministic user-to-variant assignment
The system SHALL assign users to experiment variants using `SHA256(user_id + experiment_id) % 100` to compute a hash bucket (0-99). The bucket range SHALL be split evenly across variants. Assignment SHALL be deterministic: the same user always receives the same variant across all sessions for the same experiment.

#### Scenario: First-time user gets assigned
- **WHEN** a user with `user_id=42` triggers the pipeline for the first time during an active experiment
- **THEN** the system computes hash bucket using the combined user_id and experiment_id, maps it to a variant, and persists a variant assignment row

#### Scenario: Returning user gets consistent assignment
- **WHEN** the same user triggers the pipeline in a subsequent session for the same experiment
- **THEN** the system returns the previously assigned variant (no re-computation)

#### Scenario: No active experiment — no assignment
- **WHEN** no experiment has `is_active=true` for the relevant dimension within the current date range
- **THEN** `resolve_for_session()` returns `None` and the pipeline proceeds with default behavior
