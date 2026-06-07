# Testing Guide

> CI pipeline stages, test markers, and local run commands.

---

## CI Pipeline Stages

The behavioral reality E2E pipeline (`.github/workflows/behavioral-e2e.yml`) runs 4 stages:

| Stage | Marker | Trigger | Target Time | Scope |
|-------|--------|---------|-------------|-------|
| 1 | `unit` + `integration` | Every PR | < 2 min | Pure functions + DB tests |
| 2 | `behavioral_e2e` | Every PR | < 5 min | Full pipeline + behavioral outcomes |
| 3 | `reality_e2e` | Merge to main only | < 10 min | Emotional quality + replay consistency |
| 4 | `chaos_e2e` | Nightly schedule | < 20 min | Governance under attack + failure resilience |

Stages are sequential within a run: Stage 2 only starts if Stage 1 passes, Stage 3 only starts if Stage 2 passes. Stage 4 runs independently on a nightly schedule.

---

## Test Markers

Defined in `backend/pytest.ini`:

| Marker | Description | DB Required | Network |
|--------|-------------|:-----------:|:-------:|
| `unit` | Pure-function tests, no side effects | No | No |
| `integration` | Tests requiring DB + API key | Yes | Yes |
| `e2e` | End-to-end with test DB, mocked AI | Yes | No |
| `governance` | Governance compliance tests | Varies | No |
| `contract` | API contract tests | No | No |
| `behavioral_e2e` | Full behavioral pipeline + outcome verification | Yes | No |
| `reality_e2e` | Emotional quality evaluation + replay consistency | Yes | Mock LLM |
| `chaos_e2e` | Adversarial inputs + cascade failure + recovery | Yes | No |

---

## Running Tests Locally

### All unit tests (no DB required)

```bash
cd backend
pytest -m unit -x -q
```

### Integration tests (requires local PostgreSQL)

```bash
cd backend
TEST_DATABASE_URL=postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test \
  pytest -m integration -x -q
```

### Behavioral E2E tests

```bash
cd backend
TEST_DATABASE_URL=postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test \
  pytest tests/behavioral_e2e/behavioral/ -m behavioral_e2e -x -q
```

### Reality E2E tests (LLM-as-judge, uses heuristic fallback without API key)

```bash
cd backend
TEST_DATABASE_URL=postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test \
  pytest tests/behavioral_e2e/reality/ -m reality_e2e -x -q
```

### Chaos E2E tests

```bash
cd backend
TEST_DATABASE_URL=postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test \
  pytest tests/behavioral_e2e/chaos/ -m chaos_e2e -x -q
```

### With coverage

```bash
cd backend
pytest tests/ -m "unit or integration" --cov=app --cov-report=term-missing
```

---

## Test Data

All test data is synthetic. No real user data is used in any test fixture or test case.

- **Emotional profiles**: 11 predefined profiles covering sadness, anxiety, fatigue, loneliness, excitement, confusion, stress, boredom, happiness, mixed, and crisis states.
- **Behavior sequences**: Programmatically generated event sequences (visit, save, click_through, dwell, dismiss) with controllable distributions.
- **Adversarial inputs**: 10 probe cases covering prohibited signals, prompt injection, emotional edge cases, and governance bypass attempts.
- **Replay fixtures**: 3 seed fixtures capturing full session snapshots for deterministic replay testing.

---

## Coverage Reporting

Coverage XML files are uploaded as artifacts in CI. To merge them locally:

```bash
cd backend
coverage combine coverage-stage*.xml  # if using coverage.py merge
coverage report -m
```

Codecov integration is configured in the main `ci.yml` workflow for branch-level reporting.
