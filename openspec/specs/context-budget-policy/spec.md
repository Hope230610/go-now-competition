## ADDED Requirements

### Requirement: Context budget limits
The system SHALL enforce token budget limits for each category of behavioral context injected into prompts.

#### Scenario: Context within budget
- **WHEN** the total behavioral context for a prompt category is within its budget limit
- **THEN** the full context SHALL be included in the prompt

#### Scenario: Context exceeds budget
- **WHEN** the behavioral context for a category exceeds its token budget
- **THEN** the system SHALL compress the context to fit within budget, prioritizing high-signal fields (current_state, fatigue_level, last_emotion) over low-signal fields (recent_patterns details)

### Requirement: BehavioralContextCompiler
The system SHALL provide a BehavioralContextCompiler that transforms raw runtime state into prompt-ready context within budget constraints.

#### Scenario: Compilation with budget enforcement
- **WHEN** PipelineAdapter calls BehavioralContextCompiler with raw behavioral context
- **THEN** the output SHALL contain only budget-compliant context fields, with compressed or truncated low-priority fields

#### Scenario: Priority-based compression
- **WHEN** context exceeds budget and compression is needed
- **THEN** the compiler SHALL retain current_state, fatigue_level, last_emotion, and success_signal, and compress recent_patterns, place_type_success, and intervention_type_success

### Requirement: Prompt drift snapshot
The system SHALL record prompt drift snapshots by hashing the compiled prompt for each session and tracking input-output consistency.

#### Scenario: Drift detection
- **WHEN** two sessions have identical user_input and behavioral_context but different compiled prompts
- **THEN** the system SHALL flag a prompt_drift event

#### Scenario: Normal prompt variation
- **WHEN** sessions have different user_inputs or behavioral_contexts
- **THEN** different compiled prompts SHALL NOT be flagged as drift
