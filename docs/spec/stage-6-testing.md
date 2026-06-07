# Stage 6 — Testing Strategy

> Based on actual test files in `backend/tests/` (14 files).

---

## Test Inventory

### Unit Tests

| Test File | What It Tests | Coverage Scope |
|---|---|---|
| `test_parser.py` | JSON extraction from LLM responses | `_extract_json()`, `parse_emotion_analysis()`, `parse_recommendation()`, `parse_motivation_message()` |
| `test_normalize.py` | Data normalization/clamping | `normalize_emotion_analysis()`, `normalize_recommendation()`, `normalize_motivation_message()` |
| `test_schemas.py` | Pydantic schema validation | `AnalyzeRequest`, `AnalyzeResponse` and sub-models |
| `test_config.py` | Settings loading and defaults | `Settings` class, env var override |
| `test_exceptions.py` | Exception hierarchy | `GoNowException` and all subtypes |
| `test_scenario.py` | Rule-based scenario building | `build_scenario()` — emotion × time-of-day combinations |
| `test_trace.py` | AI reasoning trace recording | `record_trace()` |

### Service Tests

| Test File | What It Tests | Mock Strategy |
|---|---|---|
| `test_emotion_service.py` | `analyze_emotion()` | Mock `GeminiClient` |
| `test_recommendation_service.py` | `generate_recommendation()`, `generate_motivation_message()` | Mock `GeminiClient` |
| `test_session_service.py` | `process_analyze_request()` pipeline | Mock `GeminiClient` (both instances) |

### Integration Tests

| Test File | What It Tests | Setup |
|---|---|---|
| `test_repositories.py` | Repository CRUD against real DB | Test DB (PostgreSQL) |
| `test_api.py` | API endpoint end-to-end with DB | `client_with_db` fixture |
| `test_e2e.py` | Full pipeline with mocked AI | Mocked `GeminiClient` + real DB |

### Contract & Chaos Tests

| Test File | What It Tests |
|---|---|
| `test_ai_contract.py` | Normalize layer stability with varying LLM output |
| `test_chaos.py` | Resilience and failure handling |

---

## Test Fixtures (`conftest.py`)

### Shared Mock Data

```python
# sample_emotion_analysis
{
    "primary_emotion": "tired",
    "primary_emotion_label": "疲惫",
    "secondary_emotion": "lonely",
    "secondary_emotion_label": "孤独",
    "intensity": 0.7,
    "valence": -0.3,
    "arousal": 0.2,
    "confidence": 0.85,
    "analysis_result": {"_schema_version": "1.0"},
    "potential_needs": {"items": ["rest", "company"], "reasoning": "..."},
    "latency_ms": 1200,
    "model_version": "gemini-2.0-flash",
}

# sample_scenario
{
    "scenario_type": "tired_evening",
    "scenario_context": {"time_of_day": "evening", ...},
    "recommendation_strategy": "emotional_comfort",
    "strategy_reasoning": "...",
    "context_confidence": 0.7,
}

# sample_recommendation
{
    "strategy_used": "emotional_comfort",
    "items": [{ranking_position, place_name, place_type, reason, scores...}],
    "motivation_message": "...",
    "style": "gentle",
}
```

### Database Fixtures
- **Test DB URL**: `postgresql+asyncpg://postgres:123456@localhost:5432/go_now_test`
- **Engine**: Separate async engine for tests
- **Session**: Per-test session with rollback
- **Schema**: Created/dropped per test session

### Client Fixtures
- **`client_with_db`**: `httpx.AsyncClient` with ASGITransport against FastAPI app, with test DB dependency override

---

## Unit Test Specs

### Emotion Classification Tests (`test_scenario.py`)

| Scenario | Input Emotion | Time | Expected scenario_type | Expected strategy |
|---|---|---|---|---|
| Tired evening | `tired` | evening/night | `tired_evening` | `emotional_comfort` |
| Anxious any time | `anxious` | any | `anxiety_relief` | `energy_match` |
| Stressed any time | `stressed` | any | `anxiety_relief` | `energy_match` |
| Overwhelmed any time | `overwhelmed` | any | `anxiety_relief` | `energy_match` |
| Lonely any time | `lonely` | any | `social_need` | `social_connection` |
| Sad any time | `sad` | any | `social_need` | `social_connection` |
| Bored any time | `bored` | any | `exploration` | `solo_explore` |
| Restless any time | `restless` | any | `exploration` | `solo_explore` |
| Frustrated any time | `frustrated` | any | `emotional_release` | `emotional_comfort` |
| Angry any time | `angry` | any | `emotional_release` | `emotional_comfort` |
| Neutral | `neutral` | any | `general_outing` | `emotional_comfort` |
| Unknown emotion | `xyz` | any | `general_outing` | `emotional_comfort` |
| Tired morning (not evening) | `tired` | morning | `general_outing` | `emotional_comfort` |

### Parser Tests (`test_parser.py`)

| Test Case | Input | Expected |
|---|---|---|
| Valid JSON in code block | `` ```json\n{...}\n``` `` | Parsed dict |
| Valid raw JSON | `{...}` | Parsed dict |
| Invalid JSON | `not json` | `AISchemaError` |
| Missing required key | `{"primary_emotion": "x"}` missing others | `AISchemaError` |
| Empty recommendation items | `{"items": []}` | `AISchemaError` |

### Normalize Tests (`test_ai_contract.py`)

| Test Case | Input | Expected Behavior |
|---|---|---|
| Intensity > 1.0 | `intensity: 1.5` | Clamped to 1.0 |
| Intensity < 0.0 | `intensity: -0.5` | Clamped to 0.0 |
| None intensity | `intensity: None` | Default 0.5 |
| String intensity | `intensity: "0.8"` | Coerced to 0.8 |
| Empty data | `{}` | Defaults for all fields |
| Missing optional fields | Only required keys | None for optional |
| String item in recommendation | `items: ["just a string"]` | Wrapped as `{"reason": "just a string"}` |
| Non-list items | `items: "not a list"` | Empty list |
| Schema version always set | any input | `_schema_version: "v1"` |

---

## Integration Test Specs

### Repository Tests (`test_repositories.py`)
- Create and retrieve EmotionSession
- Status transition updates timestamps correctly
- Create and retrieve Recommendation
- Get by public_id works

### API Tests (`test_api.py`)
- POST `/api/v1/sessions/analyze` with valid text → 200
- POST with empty text → 422 (Pydantic validation)
- POST with text > 2000 chars → 422
- GET `/health` → 200 with version

### E2E Tests (`test_e2e.py`)
- Full pipeline: mocked AI → real DB → validate response structure
  - `session_id` present
  - `emotion_analysis` structure correct
  - `scenario_reasoning` structure correct
  - `recommendation` with items
  - `motivation_message` string
- AI failure: mock raises `AIAnalysisError` → 502 with error code

---

## Chaos/Resilience Tests (`test_chaos.py`)

| Scenario | Expected Behavior |
|---|---|
| Gemini API timeout | 3 retries with backoff, then `AIAnalysisError` (502) |
| Gemini API connection error | 3 retries with backoff, then `AIAnalysisError` (502) |
| Malformed LLM JSON output | `AISchemaError` (502) |
| LLM returns out-of-range scores | Normalized to valid range (no error) |
| DB connection failure | Exception propagated, session status → `failed` |

---

## Test Execution Config (`pytest.ini`)

```ini
[pytest]
asyncio_mode = auto
markers =
    e2e: End-to-end tests
    slow: Slow tests
```

---

## Coverage Gaps (Not Yet Tested)

| Gap | Risk |
|---|---|
| No tests for `InteractionLog` creation | Feature not implemented in pipeline |
| No tests for `ExplainabilityRecord` creation | Feature not implemented in pipeline |
| No tests for feedback flow | No feedback API exists |
| No tests for recommendation status transitions | No API to trigger transitions |
| No load/performance tests | Unknown bottleneck characteristics |
| No prompt injection attack tests | Security risk in user input → prompt |
