## ADDED Requirements

### Requirement: Golden scenario fixture format
The testing system SHALL provide immutable golden emotional scenario fixtures stored as JSON files in `backend/tests/behavioral_e2e/fixtures/golden_scenarios/`. Each fixture SHALL contain: input emotional state, expected emotion analysis constraints, expected recommendation constraints, and expected motivation constraints.

#### Scenario: Fixture file structure
- **WHEN** a golden scenario fixture is loaded
- **THEN** it SHALL contain fields: `id`, `name`, `input` (emotional state), `emotion_analysis_constraints`, `recommendation_constraints`, `motivation_constraints`, and `version`

#### Scenario: Fixture immutability
- **WHEN** a golden scenario fixture is committed to the repository
- **THEN** it SHALL NOT be modified in place. Changes SHALL create a new versioned fixture file

### Requirement: Scenario replay execution
The testing system SHALL replay golden scenarios through the full behavioral pipeline and validate outputs against fixture constraints.

#### Scenario: Full pipeline replay
- **WHEN** a golden scenario is replayed
- **THEN** the system SHALL execute emotion analysis → scenario reasoning → recommendation → motivation in sequence
- **THEN** each stage output SHALL be validated against the fixture's constraints for that stage

#### Scenario: Constraint validation
- **WHEN** a replayed recommendation's arousal level exceeds the fixture's `recommendation_constraints.max_arousal`
- **THEN** the test SHALL fail with a descriptive assertion message

### Requirement: Scenario evolution strategy
Golden scenarios SHALL be versioned and evolved through a structured process.

#### Scenario: New scenario addition
- **WHEN** a new emotional edge case is discovered (e.g., from production logs)
- **THEN** a new golden scenario fixture SHALL be created with a unique `id` and current `version`

#### Scenario: Scenario deprecation
- **WHEN** a golden scenario is no longer relevant due to product philosophy changes
- **THEN** the fixture SHALL be moved to `golden_scenarios/deprecated/` with a deprecation reason

### Requirement: Regression prevention via golden scenarios
Every AI behavior change MUST pass all golden scenario replays before merge.

#### Scenario: Regression detection
- **WHEN** a code change causes a golden scenario replay to fail
- **THEN** the CI pipeline SHALL block merge and report which fixture constraint was violated

#### Scenario: Drift detection
- **WHEN** golden scenario replays produce outputs that gradually shift over multiple commits
- **THEN** a drift detection report SHALL be generated comparing current outputs to the original fixture baseline

### Requirement: Emotional scenario coverage matrix
Golden scenarios SHALL cover a matrix of emotion types × intensity levels × time contexts.

#### Scenario: Coverage completeness
- **WHEN** the golden scenario collection is audited
- **THEN** it SHALL contain at minimum: 5 primary emotions × 3 intensity levels × 2 time contexts = 30 scenarios

#### Scenario: Edge case coverage
- **WHEN** the collection is audited
- **THEN** it SHALL include edge cases: mixed emotions, extreme intensity (0.95+), ambiguous input, and culturally specific emotional expressions
