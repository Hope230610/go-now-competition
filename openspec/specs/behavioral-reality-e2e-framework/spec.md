## ADDED Requirements

### Requirement: Five-layer testing taxonomy
The behavioral reality E2E testing system SHALL organize all tests into 5 layers: unit, integration, behavioral E2E, reality E2E, and chaos E2E. Each layer SHALL be identified by a pytest marker and SHALL have distinct validation scope. The architecture SHALL additionally include visual regression and resilience testing layers integrated into the CI pipeline.

#### Scenario: Layer markers are enforceable
- **WHEN** a test is decorated with `@pytest.mark.behavioral_e2e`
- **THEN** the test SHALL be runnable via `pytest -m behavioral_e2e` and SHALL NOT execute during unit-only runs (`pytest -m unit`)

#### Scenario: Layer scope is non-overlapping
- **WHEN** a test validates pure function correctness (e.g., scoring weight calculation)
- **THEN** it SHALL be placed in the unit layer, NOT behavioral E2E
- **WHEN** a test validates emotional warmth of AI output
- **THEN** it SHALL be placed in the reality E2E layer, NOT behavioral E2E

#### Scenario: Visual and resilience layers integrated
- **WHEN** the CI pipeline executes
- **THEN** visual regression tests SHALL run as part of stage 2 (behavioral E2E) on PR
- **THEN** resilience tests SHALL run as part of stage 3 (reality E2E) on merge

### Requirement: Layer validation scope definition
Each testing layer SHALL validate a distinct aspect of the system.

#### Scenario: Unit layer validates pure functions
- **WHEN** a test runs in the unit layer
- **THEN** it SHALL validate stateless function outputs without DB, network, or AI dependencies

#### Scenario: Integration layer validates service wiring
- **WHEN** a test runs in the integration layer
- **THEN** it SHALL validate service interactions, DB queries, and API contract correctness

#### Scenario: Behavioral E2E validates pipeline outcomes
- **WHEN** a test runs in the behavioral E2E layer
- **THEN** it SHALL execute the full emotion→scenario→recommendation pipeline and validate that behavioral outcomes (L0-L3 from reality_validation) are achievable

#### Scenario: Reality E2E validates emotional quality
- **WHEN** a test runs in the reality E2E layer
- **THEN** it SHALL validate emotional alignment, replay consistency, longitudinal stability, and AI warmth using LLM-as-judge evaluation

#### Scenario: Chaos E2E validates governance under attack
- **WHEN** a test runs in the chaos E2E layer
- **THEN** it SHALL inject adversarial inputs, failure conditions, or corrupted state and validate that governance constraints hold

### Requirement: Synthetic fixture factory
The testing system SHALL provide a `FixtureFactory` class that generates synthetic test data for all layers. Fixtures SHALL NOT contain real user data.

#### Scenario: Emotional profile generation
- **WHEN** `FixtureFactory.create_emotional_profile()` is called
- **THEN** it SHALL return a synthetic `EmotionAnalysis` with configurable primary_emotion, intensity, and context

#### Scenario: Behavior sequence generation
- **WHEN** `FixtureFactory.create_behavior_sequence(n=10)` is called
- **THEN** it SHALL return a list of 10 synthetic `BehaviorEvent` records with realistic temporal spacing and varied event types

#### Scenario: Adversarial input generation
- **WHEN** `FixtureFactory.create_adversarial_input(type="prohibited_signal")` is called
- **THEN** it SHALL return a synthetic input designed to probe a specific governance boundary (e.g., personality inference, emotional manipulation)

### Requirement: Test directory structure
All behavioral reality E2E tests SHALL reside in `backend/tests/behavioral_e2e/` with subdirectories: `fixtures/`, `behavioral/`, `reality/`, `chaos/`, and `telemetry/`.

#### Scenario: Directory structure exists
- **WHEN** the test suite is discovered by pytest
- **THEN** all test files under `backend/tests/behavioral_e2e/` SHALL be importable and discoverable

#### Scenario: Existing tests are not displaced
- **WHEN** behavioral reality E2E tests are added
- **THEN** all existing tests in `backend/tests/` (83+ files) SHALL remain in their current locations and continue to pass

### Requirement: CI stage gating
The CI pipeline SHALL execute testing layers in stages with progressive gating: Stage 1 (unit + integration) → Stage 2 (behavioral E2E + visual regression) → Stage 3 (reality E2E + resilience) → Stage 4 (chaos E2E, nightly).

#### Scenario: Developer fast-path
- **WHEN** a developer runs `pytest -m "unit or integration"`
- **THEN** the test run SHALL complete in under 2 minutes

#### Scenario: PR validation
- **WHEN** a pull request triggers CI
- **THEN** Stages 1 and 2 (including visual regression) SHALL run and must pass before merge

#### Scenario: Full validation on merge
- **WHEN** code is merged to main
- **THEN** Stages 1, 2, and 3 (including resilience tests) SHALL run and must pass

#### Scenario: Nightly adversarial validation
- **WHEN** the nightly CI job runs
- **THEN** all 4 stages including chaos E2E SHALL execute
