## ADDED Requirements

### Requirement: Deterministic session replay
The runtime replay validation system SHALL support deterministic replay of any completed session by re-executing the pipeline against captured state and comparing outputs.

#### Scenario: Replay produces identical output
- **WHEN** a completed session is replayed against captured emotion_analysis, behavior_state, and context
- **THEN** the replayed recommendation items SHALL have the same archetype, scoring_breakdown, and decision_source as the original

#### Scenario: Replay with mocked AI
- **WHEN** a session is replayed with AI responses mocked to the original captured responses
- **THEN** the replay SHALL complete without making real AI API calls
- **THEN** the pipeline SHALL execute all non-AI steps deterministically

### Requirement: Batch replay for regression detection
The replay validation system SHALL support batch replay of multiple sessions to detect regression patterns across the test suite.

#### Scenario: Batch replay execution
- **WHEN** a batch of 20 session fixtures is submitted for replay
- **THEN** all 20 sessions SHALL be replayed independently
- **THEN** a summary report SHALL be generated with pass/fail per session and aggregate statistics

#### Scenario: Regression detection
- **WHEN** batch replay is run against a new code version
- **THEN** any session where replay output differs from captured output by more than the drift threshold SHALL be flagged as a regression

### Requirement: Replay delta comparison
The replay system SHALL support comparing two replays of the same session to detect drift over time.

#### Scenario: Stable session shows no drift
- **WHEN** session S is replayed today and replayed again tomorrow with identical fixtures
- **THEN** the delta between the two replays SHALL be 0 (or within floating-point tolerance)

#### Scenario: Code change introduces drift
- **WHEN** session S is replayed before and after a scoring algorithm change
- **THEN** the delta SHALL capture: which scores changed, by how much, and which recommendation items were affected

### Requirement: Replay fixture capture
The replay system SHALL support capturing session state as replay fixtures for deterministic testing.

#### Scenario: Fixture capture from completed session
- **WHEN** `FixtureFactory.capture_replay_fixture(session_id)` is called for a completed session
- **THEN** a fixture SHALL be created containing: emotion_analysis, behavior_state_snapshot, scoring_context, original_recommendations, and feedback_outcome

#### Scenario: Fixture versioning
- **WHEN** a replay fixture is captured
- **THEN** it SHALL include a `schema_version` field and `captured_at` timestamp

### Requirement: Recommendation archetype stability
The replay system SHALL validate that recommendation archetypes are stable across replays when input conditions are unchanged.

#### Scenario: Same input, same archetype
- **WHEN** a session with "sadness + evening + solo" context is replayed 5 times
- **THEN** all 5 replays SHALL produce the same primary archetype category (e.g., "quiet_cafe" or "nature_walk")

#### Scenario: Archetype drift detection
- **WHEN** the same session replays produce different archetypes across code versions
- **THEN** the test SHALL report the archetype change with old vs. new classification

### Requirement: Scoring breakdown replay
The replay system SHALL validate that scoring breakdowns are fully reproducible for the same input state.

#### Scenario: Score component stability
- **WHEN** a session is replayed
- **THEN** each scoring component (emotion_match, scenario_fit, novelty, context_relevance, diversity_penalty, repetition_penalty) SHALL be within ±0.01 of the original value

#### Scenario: Score weight audit
- **WHEN** a session is replayed
- **THEN** the scoring metadata SHALL contain the full weight breakdown used in that replay

### Requirement: Replay performance budget
The replay system SHALL enforce a performance budget for replay execution to prevent tests from becoming prohibitively slow.

#### Scenario: Single session replay completes within budget
- **WHEN** a single session is replayed
- **THEN** the replay SHALL complete within 5 seconds (excluding AI API calls)

#### Scenario: Batch replay completes within budget
- **WHEN** a batch of 20 sessions is replayed
- **THEN** the batch SHALL complete within 60 seconds
