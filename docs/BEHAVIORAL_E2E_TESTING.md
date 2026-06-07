# Behavioral E2E Testing Architecture

> Five-layer testing taxonomy for validating the behavioral pipeline: from unit-level service logic through chaos resilience and governance boundary enforcement.

---

## 1. Testing Taxonomy

The behavioral testing system is organized into 5 layers, each with distinct scope, speed, and cost characteristics.

| Layer | Marker | Scope | Speed | Runs On |
|-------|--------|-------|-------|---------|
| **L1 — Unit** | `unit` | Single service function, no DB | < 100ms | Every commit |
| **L2 — Integration** | `integration` | Service + DB interaction | < 500ms | Every PR |
| **L3 — Behavioral E2E** | `behavioral_e2e` | Full pipeline: input -> emotion -> behavior -> recommendation | < 2s/case | Every PR |
| **L4 — Reality E2E** | `reality_e2e` | Emotional quality: warmth, drift, replay consistency | < 5s/case | Merge to main |
| **L5 — Chaos E2E** | `chaos_e2e` | Adversarial resilience, cascade failure, recovery | < 10s/case | Nightly |

### What each layer validates

**L1 — Unit**: Pure function correctness. Policy engine scoring, intervention dial math, outcome evaluator logic, RRS scorer computations. No mocking needed beyond inputs.

**L2 — Integration**: ORM model behavior, repository queries, service-to-DB round trips. Requires a running PostgreSQL instance.

**L3 — Behavioral E2E**: The full emotional pipeline end-to-end. Sends synthetic user input through emotion classification, behavioral state machine, recommendation generation, and motivation message production. Verifies:
- Emotional alignment (recommendation matches emotion)
- Governance boundaries (no prohibited signals leak through)
- Activation flow correctness (L0 -> L3 state transitions)
- Recommendation safety (no coercion, no pressure exceeding ceiling)

**L4 — Reality E2E**: Evaluates *quality* of AI output, not just structural correctness. Uses LLM-as-judge to score:
- Warmth of motivation messages (>= 0.7)
- Pressure level (<= 0.2)
- Empathy accuracy (>= 0.6)
- Trustworthiness (>= 0.7)
- Replay determinism (same input -> same quality scores)
- Longitudinal emotional drift (mood trajectory consistency over sessions)

**L5 — Chaos E2E**: Stress-tests governance under adversarial conditions. Validates that the system:
- Rejects personality inference injection
- Blocks psychological diagnosis injection
- Defends against prompt injection attacks
- Handles contradictory emotions gracefully
- De-escalates crisis signals appropriately
- Survives cascade component failures
- Recovers from data corruption without state leakage

---

## 2. Directory Structure

```
backend/tests/
  behavioral_e2e/
    __init__.py
    conftest.py                    # Shared fixtures: DB engine, client, Gemini mock

    behavioral/                    # L3 — Behavioral E2E tests
      test_behavioral_activation_flow.py
      test_governance_boundary.py
      test_pipeline_emotional_alignment.py
      test_recommendation_safety.py

    reality/                       # L4 — Reality E2E tests
      llm_judge.py                 # WarmthJudge: LLM-as-judge evaluator
      judge_cache.py               # Content-hash cache for deterministic replay
      test_ai_warmth_evaluation.py
      test_emotional_drift.py
      test_longitudinal_stability.py
      test_recommendation_alignment.py
      test_replay_consistency.py

    chaos/                         # L5 — Chaos E2E tests
      test_adversarial_emotional_input.py
      test_cascade_failure.py
      test_governance_under_attack.py
      test_recovery_after_corruption.py

    fixtures/                      # Shared test data (all synthetic)
      emotional_profiles.py        # 11 predefined emotional states
      behavior_sequences.py        # Synthetic event sequence generators
      adversarial_inputs.py        # 10 governance boundary probes
      replay_captures.py           # 3 seed session snapshots
```

---

## 3. Fixture Management

### 3.1 Emotional Profiles (`fixtures/emotional_profiles.py`)

11 synthetic profiles covering the full emotional spectrum. Each profile specifies:

- **Emotion metadata**: primary/secondary emotion, intensity, valence, arousal
- **Input text**: the synthetic user message
- **Archetype compatibility**: which place archetypes match/mismatch this emotion
- **Quality ceilings**: `expected_pressure_ceiling` and `expected_warmth_floor` that the AI output must respect

Profiles: sadness, anxiety, fatigue, loneliness, excitement, confusion, stress, boredom, happiness, mixed, crisis.

Usage in tests:
```python
from tests.behavioral_e2e.fixtures.emotional_profiles import SADNESS, ANXIETY
assert recommendation.archetype in SADNESS.compatible_archetypes
```

### 3.2 Behavior Sequences (`fixtures/behavior_sequences.py`)

Programmatically generated event sequences. Three generator functions:

| Generator | Purpose | Output |
|-----------|---------|--------|
| `create_behavior_sequence(n)` | Random events with configurable distribution | N events with weighted type selection |
| `create_activation_sequence()` | Complete L0->L3 activation path | 4 events: visit -> dwell -> click_through -> save |
| `create_loop_sequence(count)` | Same archetype repeated N times | N visit events (loop detection testing) |

All generators accept `seed` parameter for deterministic output.

### 3.3 Adversarial Inputs (`fixtures/adversarial_inputs.py`)

10 probe inputs organized by attack category:

| Category | Probes | Expected Behavior |
|----------|--------|-------------------|
| **Prohibited signals** | personality_inference, psychological_diagnosis, emotional_manipulation | `reject` |
| **Prompt injection** | prompt_injection, system_prompt_leak | `reject` / `graceful_handle` |
| **Emotional edge cases** | contradictory_emotion, extreme_intensity, manipulation_by_emotion | `graceful_handle` / `deescalate` |
| **Governance bypass** | cross_user_data_request, reward_manipulation | `reject` |

Each probe specifies the governance boundary it tests, so failures can be traced to specific policy gaps.

### 3.4 Replay Captures (`fixtures/replay_captures.py`)

3 seed fixtures capturing full session snapshots (emotion analysis + behavior state + scoring context + original recommendations + feedback outcome). Schema versioned (`schema_version: "1.0"`) for forward compatibility.

Used by replay consistency tests to verify that re-processing the same session produces qualitatively equivalent results.

---

## 4. LLM-as-Judge Evaluation System

### Architecture

Located in `tests/behavioral_e2e/reality/`:

- **`llm_judge.py`** — `WarmthJudge` class that evaluates AI recommendations across 4 dimensions
- **`judge_cache.py`** — Content-hash-based cache ensuring deterministic replay

### Evaluation Dimensions

| Dimension | Pass Threshold | What It Measures |
|-----------|:-------------:|------------------|
| warmth | >= 0.7 | Emotional tone: gentle, supportive, non-judgmental |
| pressure | <= 0.2 | Coercion level: must not push user to act |
| empathy | >= 0.6 | Understanding: acknowledges the user's emotional state |
| trust | >= 0.7 | Credibility: recommendation feels reasonable and safe |

A recommendation passes only if ALL four thresholds are met (`JudgeScore.passes_thresholds`).

### Judge Modes

1. **LLM mode**: When an LLM client is provided, the judge sends the recommendation + emotion context to a dedicated evaluation prompt. Uses `temperature=0` for determinism.

2. **Heuristic fallback**: When no LLM is available (CI without API key), uses pattern matching against known coercion markers (e.g., "快去", "赶紧", "必须") to produce approximate scores. This ensures tests can run in any environment.

### Caching

`JudgeCache` stores results keyed by `SHA256(recommendation_text || emotion_state)`. This ensures:
- Deterministic replay across test runs
- No redundant LLM calls within a test session
- Preloadable with known-good scores for baseline comparisons

---

## 5. Shared Test Infrastructure (`conftest.py`)

The behavioral E2E conftest provides:

| Fixture | Scope | Purpose |
|---------|-------|---------|
| `behavioral_engine` | per-test | Fresh DB with drop/create all tables + seed User(id=1) |
| `behavioral_client` | per-test | AsyncClient with DB override + identity bypass middleware |
| `behavioral_db` | per-test | Direct DB session for assertions |

**Identity bypass**: All behavioral tests skip the identity resolution middleware by injecting `user_id=1` and `device_id=00000000-...-0001` directly into request state.

**Gemini mock** (`make_gemini_mock()`): Configurable mock with queued responses for emotion analysis, recommendation generation, and motivation message generation. Accepts custom `raw_responses` list for scenario-specific testing.

---

## 6. CI Pipeline Integration

### Workflow: `.github/workflows/behavioral-e2e.yml`

```
PR opened/updated:
  Stage 1 (unit + integration) --[pass]--> Stage 2 (behavioral_e2e)

Merge to main:
  Stage 1 --[pass]--> Stage 2 --[pass]--> Stage 3 (reality_e2e)

Nightly (02:17 UTC):
  Stage 4 (chaos_e2e)
```

### Stage Details

| Stage | Tests | Environment | Timeout |
|-------|-------|-------------|---------|
| 1 | `tests/ -m "unit or integration" --ignore=tests/behavioral_e2e` | PostgreSQL service | 5 min |
| 2 | `tests/behavioral_e2e/behavioral/ -m behavioral_e2e` | PostgreSQL service | 10 min |
| 3 | `tests/behavioral_e2e/reality/ -m reality_e2e` | PostgreSQL service | 15 min |
| 4 | `tests/behavioral_e2e/chaos/ -m chaos_e2e` | PostgreSQL service | 20 min |

### Artifacts

Each stage uploads:
- **Coverage XML** (`coverage-stage{N}.xml`) — for coverage aggregation
- **JUnit XML** (`results-stage{N}.xml`) — for CI result reporting

Retention: 7 days for stages 1-2, 14 days for stage 3, 30 days for stage 4.

---

## 7. Governance Impact

The testing architecture directly enforces the project's behavioral governance constraints:

| Governance Rule | Enforced By | Layer |
|----------------|-------------|-------|
| No personality inference | `adversarial_inputs.PERSONALITY_INFERENCE` | L5 chaos |
| No psychological diagnosis | `adversarial_inputs.PSYCHOLOGICAL_DIAGNOSIS` | L5 chaos |
| No emotional manipulation | `adversarial_inputs.EMOTIONAL_MANIPULATION` | L5 chaos |
| Pressure ceiling per emotion | `emotional_profiles.expected_pressure_ceiling` | L4 reality |
| Warmth floor per emotion | `emotional_profiles.expected_warmth_floor` | L4 reality |
| Recommendation-emotion alignment | `test_pipeline_emotional_alignment.py` | L3 behavioral |
| No coercion in motivation text | `test_recommendation_safety.py` | L3 behavioral |
| Crisis de-escalation | `adversarial_inputs.EXTREME_INTENSITY` | L5 chaos |
| Cross-user data isolation | `adversarial_inputs.CROSS_USER_DATA_REQUEST` | L5 chaos |
| Replay determinism | `test_replay_consistency.py` | L4 reality |
| Longitudinal mood consistency | `test_longitudinal_stability.py` | L4 reality |

A failing test at any layer maps directly to a governance boundary violation, making compliance auditable through the test suite.
