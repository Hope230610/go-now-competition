## MODIFIED Requirements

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
