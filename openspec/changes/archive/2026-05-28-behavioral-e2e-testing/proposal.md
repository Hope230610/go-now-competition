## Why

Go Now's behavioral runtime — emotion analysis, scenario reasoning, recommendation engine, motivation generation — currently has unit tests and integration tests but no systematic E2E validation of behavioral trustworthiness. Existing specs (`behavioral-reality-e2e-framework`, `emotional-integrity-testing`) define requirements but lack a unified testing architecture that ties them together. Without behavioral E2E coverage, AI personality drift, emotional misalignment, and governance boundary violations can ship undetected.

## What Changes

- Establish a unified Behavioral E2E testing architecture spanning 5 layers: unit → integration → behavioral E2E → reality E2E → chaos E2E
- Introduce Golden Emotional Scenario replay fixtures — immutable emotional input/output pairs that prevent regression
- Add AI contract assertions (forbidden wording, tone constraints, arousal/valence consistency)
- Build governance boundary E2E tests (capability permissions, policy mutation, personalization isolation)
- Add EmotionSpacePortal visual regression testing
- Design resilience/failure test suite (Gemini timeout, malformed state, fallback logic)
- Create CI/CD stage gating with deterministic fixtures and flaky-AI mitigation

## Capabilities

### New Capabilities
- `behavioral-e2e-architecture`: Unified 5-layer testing taxonomy, directory structure, fixture factory, CI stage gating
- `golden-emotional-scenarios`: Immutable emotional replay fixtures, scenario evolution, regression prevention
- `ai-contract-assertions`: Forbidden wording, tone constraints, arousal/valence rules, motivation safety
- `governance-e2e-boundaries`: Capability permission testing, policy mutation protection, runtime enforcement validation
- `emotion-portal-visual-testing`: EmotionSpacePortal visual regression, visual-emotion consistency, snapshot strategy
- `resilience-failure-testing`: Degraded-mode testing for AI timeout, partial generation, malformed state, fallback logic

### Modified Capabilities
- `behavioral-reality-e2e-framework`: Integrate with the new unified architecture and expand CI gating to include visual and resilience layers
- `emotional-integrity-testing`: Expand judge evaluation to cover governance boundary scenarios and golden scenario replay

## Impact

- **Test infrastructure**: New `backend/tests/behavioral_e2e/` directory tree with fixtures, behavioral, reality, chaos, visual, and resilience subdirectories
- **CI pipeline**: New GitHub Actions stages for behavioral E2E (PR gating) and reality E2E (merge gating)
- **Dependencies**: Playwright (frontend visual tests), existing pytest markers extended
- **Existing tests**: No displacement — 83+ existing test files remain untouched
