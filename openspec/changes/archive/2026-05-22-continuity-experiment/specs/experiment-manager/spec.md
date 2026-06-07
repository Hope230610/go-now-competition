## ADDED Requirements

### Requirement: Experiment configuration storage
The system SHALL store experiment configurations in an `experiment_configs` table with fields: `experiment_id` (unique string), `name`, `hypothesis`, `start_date`, `end_date`, `variants` (JSONB array of `{name, description}`), `min_sample_size`, and `is_active`. Only one experiment SHALL be active at a time.

#### Scenario: Create experiment config
- **WHEN** an admin creates an experiment with `experiment_id="exp_tone_shift_001"`, two variants, and `is_active=true`
- **THEN** the config is persisted and retrievable by `experiment_id`

#### Scenario: Only one active experiment
- **WHEN** a new experiment is activated while another is active
- **THEN** the previous experiment SHALL be deactivated before the new one becomes active

### Requirement: Deterministic user-to-variant assignment
The system SHALL assign users to experiment variants using `SHA256(user_id) % 100` to compute a hash bucket (0-99). The bucket range SHALL be split evenly across variants. Assignment SHALL be deterministic: the same user always receives the same variant across all sessions.

#### Scenario: First-time user gets assigned
- **WHEN** a user with `user_id=42` triggers the pipeline for the first time during an active experiment
- **THEN** the system computes `hash_bucket = SHA256("42") % 100`, maps it to a variant, and persists a `UserAssignment` row

#### Scenario: Returning user gets consistent assignment
- **WHEN** the same user triggers the pipeline in a subsequent session
- **THEN** the system returns the previously assigned variant (no re-computation)

#### Scenario: No active experiment — no assignment
- **WHEN** no experiment has `is_active=true` within the current date range
- **THEN** `resolve_for_session()` returns `None` and the pipeline proceeds with default behavior (memory always injected)

### Requirement: Session experiment context
The system SHALL store experiment context on the `EmotionSession` as a JSONB column `experiment_context` containing: `{experiment_id, variant, memory_injected, memory_surface}`. This context SHALL be set before pipeline execution and persisted even if the pipeline fails.

#### Scenario: Experiment context set on session
- **WHEN** a user in the ToneShift variant triggers the pipeline
- **THEN** `emotion_session.experiment_context` is set to `{"experiment_id": "exp_tone_shift_001", "variant": "ToneShift", "memory_injected": true, "memory_surface": "MotivationMessage"}`

#### Scenario: Control variant context
- **WHEN** a user in the Control variant triggers the pipeline
- **THEN** `experiment_context` has `"memory_injected": false`

#### Scenario: Context persisted on failure
- **WHEN** the pipeline fails after experiment context is set
- **THEN** the `experiment_context` is still persisted on the session for audit

### Requirement: Conditional memory injection
The pipeline adapter SHALL check `experiment_context.memory_injected` before injecting the memory snippet. When `memory_injected=false`, the memory snippet SHALL be cleared to empty string. The neutral cold-start continuity phrase SHALL still apply for Control variant users who have no memory.

#### Scenario: Control variant — memory suppressed
- **WHEN** the session has `experiment_context.variant="Control"` and a qualifying memory recall exists
- **THEN** the memory snippet is cleared to `""` and the motivation prompt receives no memory block

#### Scenario: ToneShift variant — memory injected normally
- **WHEN** the session has `experiment_context.variant="ToneShift"` and a qualifying memory recall exists
- **THEN** the memory snippet is injected into the motivation prompt as usual

#### Scenario: No experiment — default behavior
- **WHEN** `experiment_context` is `None` (no active experiment)
- **THEN** memory injection proceeds with default behavior (always inject when available)

### Requirement: Experiment assignment counts
The system SHALL provide a method to retrieve variant assignment counts for the active experiment, returning a dict of `{variant_name: count}`. This enables monitoring whether the hash-based split is balanced.

#### Scenario: Balanced assignment
- **WHEN** 100 users are assigned to a 2-variant experiment
- **THEN** each variant has approximately 50 users (within ±5 due to hash distribution)
