## Why

Go Now has 83+ backend tests and 4 Playwright E2E tests, but they validate **engineering correctness** — not **behavioral reality**. The system now needs to answer questions no unit test can:

- Does the AI actually understand the user emotionally?
- Do recommendations stay psychologically safe under pressure?
- Does the governance system catch manipulation before it happens?
- Does long-term learning drift away from user truth?
- Does the AI remain warm, low-pressure, and trustworthy over time?

Existing tests verify code works. We need tests that verify **the system behaves like a trustworthy emotional companion**. This is Behavioral Reality Validation — a new testing paradigm for AI behavioral systems.

## What Changes

- Add a **behavioral reality E2E testing framework** with 5 test taxonomy layers (unit → integration → behavioral E2E → reality E2E → chaos E2E)
- Add **emotional integrity assertions** that validate AI output warmth, empathy, and non-coercion
- Add **anti-manipulation testing** that adversarially probes governance boundaries
- Add **runtime replay testing** that deterministically replays sessions and validates consistency
- Add **behavioral telemetry assertions** that verify observability signals are emitted and correct
- Add **AI warmth evaluation** using LLM-as-judge with Go Now's product philosophy as rubric
- Add **chaos & resilience testing** for governance under failure conditions

## Capabilities

### New Capabilities

- `behavioral-reality-e2e-framework`: Core testing taxonomy, directory structure, test layer definitions, fixture strategy, and CI/CD integration. Defines the 5-layer testing pyramid and assertion delegation rules.
- `emotional-integrity-testing`: Assertions that AI recommendations are emotionally aligned, warm, low-pressure, and non-coercive. Includes LLM-as-judge evaluation rubric.
- `governance-adversarial-testing`: Adversarial tests probing anti-manipulation boundaries, prohibited signal rejection, cross-user isolation, and reward validation under attack scenarios.
- `runtime-replay-validation`: Deterministic session replay system that re-executes pipelines against captured state and validates output consistency, scoring breakdowns, and decision traceability.
- `behavioral-telemetry-testing`: Validates that observability signals (health scores, degradation detection, remediation directives, audit logs) are correctly emitted and actionable.

### Modified Capabilities

- `recommendation-replay`: Extend replay API to support batch replay for regression testing and delta comparison between replays.
- `runtime-observatory`: Add test harness hooks for injecting degradation scenarios and validating remediation directive correctness.
- `reality_validation`: Add automated measurement protocol — the L0-L4 success levels need machine-readable assertion contracts, not just human testing guidelines.

## Impact

- **New test infrastructure**: `backend/tests/behavioral_e2e/` directory with 5 test layers, fixture generators, replay harness, and telemetry validators
- **Test dependencies**: `pytest-asyncio`, `httpx` (already present), new LLM-as-judge prompt templates
- **OpenSpec change**: 5 new specs, 3 modified specs, ~80 new test cases
- **CI pipeline**: New testing stages for behavioral E2E, governance adversarial, and runtime replay
- **Governance impact**: This change introduces adversarial testing of governance boundaries — the test framework itself must comply with governance constraints (no real user data, synthetic fixtures only). All test fixtures SHALL use synthetic emotional profiles, not real user inputs.
