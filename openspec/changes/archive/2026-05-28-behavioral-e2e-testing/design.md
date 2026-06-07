## Context

Go Now's behavioral runtime (emotion → scenario → recommendation → motivation) has unit/integration tests but no unified E2E validation architecture. Existing specs (`behavioral-reality-e2e-framework`, `emotional-integrity-testing`) define individual requirements but lack a cohesive testing philosophy and implementation plan. The system is in Product Validation + Ignition phase — architecture is frozen, so this change focuses purely on test infrastructure without modifying production code.

Current state:
- 83+ existing pytest tests in `backend/tests/`
- Playwright available for frontend E2E
- Pytest markers already defined: `unit`, `integration`, `behavioral_e2e`, `reality_e2e`, `chaos_e2e`
- Gemini API integration exists with prompt management
- Governance runtime with capability enforcement

## Goals / Non-Goals

**Goals:**
- Unified 5-layer testing taxonomy with clear scope boundaries
- Golden emotional scenario replay system for regression prevention
- AI contract assertions (forbidden wording, tone, arousal/valence)
- Governance boundary E2E validation
- EmotionSpacePortal visual regression
- Resilience/failure testing for degraded modes
- CI/CD stage gating with deterministic fixtures

**Non-Goals:**
- Modifying production code or architecture (frozen until Ignition)
- Load testing / performance benchmarking
- Multi-user concurrent testing
- Real user data in fixtures
- Cross-browser visual testing (Chromium only for now)

## Decisions

### D1: pytest markers as layer identifiers, not directory-based separation

**Decision**: Use pytest markers (`@pytest.mark.behavioral_e2e`, `@pytest.mark.reality_e2e`, `@pytest.mark.chaos_e2e`) rather than relying solely on directory placement to classify test layers.

**Rationale**: A test file can contain tests from multiple layers. Markers allow `pytest -m reality_e2e` to run exactly that layer regardless of file location. Directory structure still organizes files, but markers are the execution contract.

**Alternative considered**: Directory-only separation — simpler but forces rigid file organization and makes mixed-layer test files impossible.

### D2: Golden scenarios as JSON fixtures, not Python code

**Decision**: Store golden emotional scenarios as JSON files in `backend/tests/behavioral_e2e/fixtures/golden_scenarios/`. Each fixture contains: input emotional state, expected analysis output, expected recommendation constraints, and expected motivation constraints.

**Rationale**: JSON fixtures are version-controllable, diffable, and can be loaded by both pytest and Playwright tests. They can also serve as replay inputs for the Scenario Replay System.

**Alternative considered**: Python dataclasses — more type-safe but harder to edit, diff, and share across test frameworks.

### D3: LLM-as-judge with temperature=0 and response caching

**Decision**: Use a dedicated judge LLM (Gemini with temperature=0) for warmth/pressure/empathy/trust scoring. Cache judge responses keyed by (input_hash, prompt_version) to ensure deterministic replays.

**Rationale**: The `emotional-integrity-testing` spec already defines this pattern. Extending it to all reality E2E evaluations ensures consistency. Caching eliminates flakiness from LLM non-determinism.

**Alternative considered**: Rule-based scoring only — more deterministic but misses nuanced language issues (sarcasm, subtle coercion).

### D4: CI stage gating — behavioral E2E on PR, reality E2E on merge, chaos E2E nightly

**Decision**: 4-stage CI pipeline:
1. Unit + Integration (< 2 min, every PR)
2. Behavioral E2E (< 5 min, every PR)
3. Reality E2E (< 10 min, on merge to main)
4. Chaos E2E (< 15 min, nightly)

**Rationale**: PR feedback must be fast. Reality E2E uses LLM judge (slower, more expensive) so runs only on merge. Chaos E2E is destructive and slow, reserved for nightly.

**Alternative considered**: All stages on every PR — too slow, developer friction.

### D5: FixtureFactory as shared test infrastructure

**Decision**: A `FixtureFactory` class in `backend/tests/behavioral_e2e/fixtures/factory.py` that generates synthetic emotional profiles, behavior sequences, adversarial inputs, and governance test data.

**Rationale**: Centralizes fixture generation, ensures no real user data leaks into tests, and provides a single place to update when data models change.

### D6: Playwright for EmotionSpacePortal visual regression only

**Decision**: Use Playwright exclusively for EmotionSpacePortal visual snapshot testing. All other E2E tests use pytest with httpx/TestClient.

**Rationale**: The EmotionSpacePortal is the only component that requires browser rendering. Playwright adds significant CI overhead, so limit its use to visual validation.

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| LLM judge flakiness despite temperature=0 | Response caching + ±0.05 tolerance band |
| Golden scenarios become stale as AI evolves | Quarterly scenario review process, versioned fixtures |
| CI cost from LLM judge calls | Cache aggressively, limit reality E2E to merge-only |
| Playwright visual tests flaky across environments | Pin Chromium version, use `--update-snapshots` in dev only |
| Test suite growth slows development | Strict layer gating — PR tests must stay under 5 min |

## Migration Plan

1. **Phase 1** (Week 1-2): Directory structure, FixtureFactory, golden scenario JSON files, pytest markers
2. **Phase 2** (Week 3-4): AI contract assertions, governance E2E, resilience tests
3. **Phase 3** (Week 5-6): EmotionSpacePortal visual regression, CI stage gating, drift detection

**Rollback**: All changes are test-only. Removing `backend/tests/behavioral_e2e/` and CI workflow stages reverts completely.
