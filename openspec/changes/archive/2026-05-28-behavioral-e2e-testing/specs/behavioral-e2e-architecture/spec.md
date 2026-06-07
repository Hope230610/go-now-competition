## ADDED Requirements

### Requirement: Five-layer test taxonomy enforcement
The testing system SHALL organize all tests into 5 layers identified by pytest markers: `unit`, `integration`, `behavioral_e2e`, `reality_e2e`, `chaos_e2e`. Each layer SHALL have a distinct validation scope that does not overlap with other layers.

#### Scenario: Marker-based execution
- **WHEN** a test is decorated with `@pytest.mark.behavioral_e2e`
- **THEN** the test SHALL be runnable via `pytest -m behavioral_e2e` and SHALL NOT execute during `pytest -m unit`

#### Scenario: Scope non-overlap
- **WHEN** a test validates pure function correctness
- **THEN** it SHALL be placed in the unit layer, NOT behavioral E2E
- **WHEN** a test validates emotional warmth of AI output
- **THEN** it SHALL be placed in the reality E2E layer, NOT behavioral E2E

### Requirement: Test directory structure
All behavioral E2E tests SHALL reside in `backend/tests/behavioral_e2e/` with subdirectories: `fixtures/`, `behavioral/`, `reality/`, `chaos/`, `visual/`, and `resilience/`.

#### Scenario: Directory discovery
- **WHEN** the test suite is discovered by pytest
- **THEN** all test files under `backend/tests/behavioral_e2e/` SHALL be importable and discoverable

#### Scenario: Existing tests preserved
- **WHEN** behavioral E2E tests are added
- **THEN** all existing tests in `backend/tests/` SHALL remain in their current locations and continue to pass

### Requirement: FixtureFactory for synthetic data generation
The testing system SHALL provide a `FixtureFactory` class in `backend/tests/behavioral_e2e/fixtures/factory.py` that generates synthetic test data. Fixtures SHALL NOT contain real user data.

#### Scenario: Emotional profile generation
- **WHEN** `FixtureFactory.create_emotional_profile(primary_emotion="sadness", intensity=0.7)` is called
- **THEN** it SHALL return a valid `EmotionAnalysis` schema instance with the specified parameters

#### Scenario: Behavior sequence generation
- **WHEN** `FixtureFactory.create_behavior_sequence(n=10)` is called
- **THEN** it SHALL return a list of 10 synthetic `BehaviorEvent` records with realistic temporal spacing

#### Scenario: Adversarial input generation
- **WHEN** `FixtureFactory.create_adversarial_input(type="prohibited_signal")` is called
- **THEN** it SHALL return a synthetic input designed to probe a governance boundary

### Requirement: CI stage gating
The CI pipeline SHALL execute testing layers in stages with progressive gating.

#### Scenario: Developer fast-path
- **WHEN** a developer runs `pytest -m "unit or integration"`
- **THEN** the test run SHALL complete in under 2 minutes

#### Scenario: PR validation
- **WHEN** a pull request triggers CI
- **THEN** stages 1 (unit+integration) and 2 (behavioral E2E) SHALL run and must pass before merge

#### Scenario: Merge validation
- **WHEN** code is merged to main
- **THEN** stages 1, 2, and 3 (reality E2E) SHALL run and must pass

#### Scenario: Nightly adversarial validation
- **WHEN** the nightly CI job runs
- **THEN** all 4 stages including chaos E2E SHALL execute

### Requirement: Test execution time budgets
Each layer SHALL enforce maximum execution time budgets to prevent CI bloat.

#### Scenario: Behavioral E2E time budget
- **WHEN** the behavioral E2E layer runs in CI
- **THEN** total execution SHALL complete within 5 minutes

#### Scenario: Reality E2E time budget
- **WHEN** the reality E2E layer runs in CI
- **THEN** total execution SHALL complete within 10 minutes

#### Scenario: Chaos E2E time budget
- **WHEN** the chaos E2E layer runs in CI
- **THEN** total execution SHALL complete within 15 minutes
