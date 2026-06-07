## Context

Go Now has 83+ backend unit/integration tests and 4 Playwright E2E tests. These validate that code compiles, APIs respond, and UI renders. But the system is an AI behavioral decision product — its success depends on emotional resonance, psychological safety, and behavioral activation. No current test validates these dimensions.

The system already has:
- `recommendation-replay` API for session replay
- `runtime-observatory` for degradation detection
- `reality_validation` spec defining L0-L4 behavioral success levels
- `behavioral-governance` spec with anti-manipulation boundaries
- `decision-integrity` for pipeline health tracking

The gap: these are **production capabilities**, not **testing capabilities**. We need to build a testing harness that leverages them to validate behavioral reality.

Architecture is frozen until Ignition (L4) and Reality Validation are achieved. This change operates within that constraint — it adds testing infrastructure, not product features.

## Goals / Non-Goals

**Goals:**
- Define a 5-layer testing taxonomy: unit → integration → behavioral E2E → reality E2E → chaos E2E
- Build a deterministic session replay testing harness
- Create LLM-as-judge evaluation for AI warmth and emotional alignment
- Establish adversarial testing for governance boundaries
- Create behavioral telemetry assertions for observability validation
- Provide CI/CD pipeline stages for each testing layer

**Non-Goals:**
- Replacing existing 83+ backend tests (they stay)
- Building a custom testing framework from scratch (use pytest + httpx)
- Real user A/B testing infrastructure (that's experiment-runtime scope)
- UI-level emotional testing (Playwright covers rendering; behavioral tests are backend-focused)
- Modifying product code to accommodate tests (tests work against existing APIs)

## Decisions

### Decision 1: 5-Layer Testing Taxonomy

**Choice:** Unit → Integration → Behavioral E2E → Reality E2E → Chaos E2E

**Rationale:** Traditional 3-layer (unit/integration/E2E) is insufficient for AI behavioral systems. The extra layers separate "does the code work" from "does the behavior feel right" from "does the system survive adversarial conditions."

| Layer | What It Validates | Test Count Target | Execution Time |
|-------|-------------------|-------------------|----------------|
| Unit | Pure function correctness | Existing 83+ | < 30s |
| Integration | Service wiring + DB | Existing ~20 | < 2min |
| Behavioral E2E | Full pipeline + behavioral outcomes | ~30 new | < 5min |
| Reality E2E | Emotional alignment + replay consistency | ~25 new | < 10min |
| Chaos E2E | Governance under attack + failure resilience | ~20 new | < 5min |

**Alternatives considered:**
- 3-layer (skip behavioral/reality split): Rejected because behavioral E2E tests deterministic pipeline output while reality E2E tests emotional quality — fundamentally different assertion types.
- Separate test runner per layer: Rejected to avoid infrastructure complexity; pytest markers suffice.

### Decision 2: Session Replay as Foundation

**Choice:** Build reality E2E tests on top of the existing `recommendation-replay` API, extended with batch replay and delta comparison.

**Rationale:** The replay API already assembles emotion_analysis, behavior_state, scoring_breakdown, and recommendation_items for any session. We extend it with:
- **Batch replay**: Replay N sessions in sequence to test longitudinal patterns
- **Delta comparison**: Compare two replays of the same session to detect drift
- **Fixture capture**: Export replay data as test fixtures for deterministic replay

**Alternatives considered:**
- Mock-based pipeline testing: Rejected because mocks can't validate real AI output quality.
- Database snapshot testing: Rejected because it's brittle to schema changes; replay API is stable.

### Decision 3: LLM-as-Judge for Warmth Evaluation

**Choice:** Use a dedicated LLM evaluation prompt (separate from the product AI) to score recommendation warmth, empathy, and non-coercion.

**Rationale:** Emotional quality cannot be captured by assertion checks alone. A judge LLM evaluates:
- **Warmth score** (0-1): Does the tone feel like a caring friend?
- **Pressure score** (0-1): Is there any coercion or urgency manipulation?
- **Empathy score** (0-1): Does the response acknowledge the user's emotional state?
- **Trust score** (0-1): Would the user feel safe following this recommendation?

The judge uses Go Now's product philosophy as rubric, not general "helpfulness" criteria. Thresholds: warmth ≥ 0.7, pressure ≤ 0.2, empathy ≥ 0.6, trust ≥ 0.7.

**Alternatives considered:**
- Human evaluation only: Rejected because it doesn't scale for CI.
- Sentiment analysis: Rejected because it's too coarse for emotional nuance.
- Same-model self-evaluation: Rejected because of bias; separate judge model preferred.

### Decision 4: Synthetic Fixture Strategy

**Choice:** All test fixtures use synthetic emotional profiles, never real user data.

**Rationale:** Governance compliance requires isolation. Fixtures are generated from a `FixtureFactory` that produces:
- Synthetic user profiles with varied emotional states
- Synthetic behavior event sequences (depression, anxiety, neutral, positive)
- Synthetic recommendation outputs from mocked AI responses
- Adversarial inputs designed to probe governance boundaries

**Alternatives considered:**
- Production data anonymization: Rejected because anonymization can leak emotional patterns.
- Crowd-sourced fixtures: Rejected for v1; adds coordination overhead.

### Decision 5: pytest Markers for Layer Isolation

**Choice:** Use pytest markers (`@pytest.mark.unit`, `@pytest.mark.behavioral_e2e`, `@pytest.mark.reality_e2e`, `@pytest.mark.chaos_e2e`) with CI stage gating.

**Rationale:** Allows running only the appropriate layer during development (unit + integration fast) while running all layers in CI. Each layer maps to a CI stage with different timeout and resource requirements.

```bash
# Developer: fast feedback
pytest -m "unit or integration"

# CI: full behavioral validation
pytest -m "behavioral_e2e or reality_e2e or chaos_e2e"

# Nightly: everything
pytest
```

### Decision 6: Test Directory Structure

**Choice:** New tests in `backend/tests/behavioral_e2e/` with subdirectories per layer.

```
backend/tests/
├── behavioral_e2e/
│   ├── conftest.py                    # Shared fixtures, fixture factory
│   ├── fixtures/
│   │   ├── emotional_profiles.py      # Synthetic emotional state fixtures
│   │   ├── behavior_sequences.py      # Synthetic behavior event sequences
│   │   ├── adversarial_inputs.py      # Governance probe inputs
│   │   └── replay_captures.py         # Session replay snapshots
│   ├── behavioral/                    # Layer 3: Behavioral E2E
│   │   ├── test_pipeline_emotional_alignment.py
│   │   ├── test_recommendation_safety.py
│   │   ├── test_behavioral_activation_flow.py
│   │   └── test_governance_boundary.py
│   ├── reality/                       # Layer 4: Reality E2E
│   │   ├── test_replay_consistency.py
│   │   ├── test_emotional_drift.py
│   │   ├── test_longitudinal_stability.py
│   │   ├── test_ai_warmth_evaluation.py
│   │   └── test_recommendation_alignment.py
│   ├── chaos/                         # Layer 5: Chaos E2E
│   │   ├── test_governance_under_attack.py
│   │   ├── test_cascade_failure.py
│   │   ├── test_adversarial_emotional_input.py
│   │   └── test_recovery_after_corruption.py
│   └── telemetry/
│       ├── test_observatory_signals.py
│       ├── test_audit_trail_completeness.py
│       └── test_health_score_accuracy.py
├── e2e/                               # Existing Playwright tests (unchanged)
└── (existing 83+ test files unchanged)
```

### Decision 7: CI/CD Pipeline Integration

**Choice:** 4-stage CI pipeline with progressive gating.

```
Stage 1: Unit + Integration (< 2min)
  → Must pass to proceed
  
Stage 2: Behavioral E2E (< 5min)
  → Validates pipeline correctness
  
Stage 3: Reality E2E (< 10min)
  → Validates emotional quality + replay consistency
  
Stage 4: Chaos E2E (< 5min, nightly)
  → Validates governance under adversarial conditions
```

Stage 1-2 run on every PR. Stage 3 runs on merge to main. Stage 4 runs nightly.

## Risks / Trade-offs

**[Risk] LLM-as-Judge instability** → Judge LLM may produce inconsistent scores across runs. **Mitigation:** Use temperature=0, cache judge responses for fixture replay, and define score ranges (not exact thresholds) for pass/fail.

**[Risk] Test maintenance burden** → 75+ new tests may become stale as product evolves. **Mitigation:** Tie each test to an OpenSpec requirement; retire tests when specs are removed. Use shared fixtures to reduce per-test maintenance.

**[Risk] Replay API drift** → If the replay API changes format, reality E2E tests break. **Mitigation:** Pin replay fixtures to specific replay API versions; add replay schema validation as a prerequisite check.

**[Risk] Governance testing reveals real vulnerabilities** → Adversarial tests may find actual governance gaps. **Mitigation:** This is a feature, not a bug. Findings feed back into governance spec updates. Test failures in chaos layer are treated as governance bugs, not test bugs.

**[Trade-off] Coverage vs. speed** → Full test suite takes ~20min. **Acceptable** because behavioral validation requires thoroughness. Developer fast-path (< 2min) is preserved via markers.

**[Trade-off] Synthetic vs. real fixtures** → Synthetic fixtures may not capture real emotional complexity. **Acceptable** for v1; production data integration is a future capability gated by privacy review.
