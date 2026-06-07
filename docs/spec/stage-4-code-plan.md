# Stage 4 — Code Generation Plan (Existing File Inventory)

> Lists all existing files with actual responsibilities, interfaces, and contracts.

---

## File Inventory

### Core Infrastructure (`backend/app/core/`)

| File | Responsibility | Key Interface |
|---|---|---|
| `config.py` | App settings via Pydantic BaseSettings; env-driven | `Settings` class, `get_settings() -> Settings` (cached) |
| `exceptions.py` | Exception hierarchy with HTTP status codes | `GoNowException(message, code, status_code)` → 5 subtypes |
| `context.py` | ContextVar for request-scoped trace propagation | `trace_id_var: ContextVar[str\|None]`, `session_id_var: ContextVar[str\|None]` |
| `logging.py` | structlog configuration (JSON for prod, console for debug) | `setup_logging(*, debug: bool)` |

### Database (`backend/app/db/`)

| File | Responsibility | Key Interface |
|---|---|---|
| `session.py` | Async engine + session factory + DI dependency | `engine`, `AsyncSessionLocal`, `get_async_session() -> AsyncSession` |
| `__init__.py` | Package exports | Re-exports `engine`, `get_async_session` |

### ORM Models (`backend/app/models/`)

| File | Responsibility | Key Interface |
|---|---|---|
| `base.py` | DeclarativeBase with naming conventions | `Base` class |
| `mixins/id_mixin.py` | Auto `id` (BigInteger PK) + `public_id` (UUID, unique) | `IDMixin` |
| `mixins/timestamp_mixin.py` | Auto `created_at`, `updated_at` | `TimestampMixin` |
| `mixins/immutable_mixin.py` | Auto `id` + `public_id` + `created_at` only | `ImmutableMixin` |
| `mixins/soft_delete_mixin.py` | `deleted_at` column + partial indexes | `SoftDeleteMixin` |
| `mixins/trace_mixin.py` | `trace_id`, `correlation_id`, `request_id` | `TraceMixin` |
| `user/user.py` | User entity — anchor for all data | `User` model |
| `emotion/emotion_session.py` | Core transaction — state machine | `EmotionSession` model |
| `emotion/emotion_snapshot.py` | Immutable raw input capture | `EmotionSnapshot` model |
| `emotion/emotion_analysis.py` | Immutable AI analysis result | `EmotionAnalysis` model |
| `emotion/scenario.py` | Immutable scenario context | `Scenario` model |
| `recommendation/recommendation.py` | Mutable recommendation container | `Recommendation` model |
| `recommendation/recommendation_item.py` | Immutable single place rec | `RecommendationItem` model |
| `recommendation/explainability_record.py` | Immutable reasoning basis (unpopulated) | `ExplainabilityRecord` model |
| `recommendation/motivation_message.py` | Immutable push message | `MotivationMessage` model |
| `ai/ai_reasoning_trace.py` | Append-only audit trail | `AIReasoningTrace` model |
| `infra/interaction_log.py` | Append-only event log (unpopulated) | `InteractionLog` model |

### Enums (`backend/app/enums/`)

| File | Values |
|---|---|
| `session_status.py` | `created`, `analyzing`, `reasoning`, `generating`, `completed`, `failed` |
| `input_method.py` | `text`, `voice`, `emoji` |
| `recommendation_status.py` | `generated`, `delivered`, `viewed`, `acted_on`, `expired`, `failed` |
| `feedback_status.py` | `pending`, `submitted`, `expired` |

### TypedDicts (`backend/app/types/`)

| File | TypedDicts |
|---|---|
| `emotion_snapshot.py` | `EmotionRawInput` |
| `emotion_analysis.py` | `StressIndicator`, `EmotionAnalysisResult`, `PotentialNeeds` |
| `scenario.py` | `ScenarioContext`, `ScenarioMatchedRules` |
| `recommendation_item.py` | `RecommendationMetadata` |
| `ai_reasoning_trace.py` | `ReasoningInputPayload`, `ReasoningOutputPayload` |
| `interaction_log.py` | `InteractionEventData` |

### Pydantic Schemas (`backend/app/schemas/`)

| File | Schemas |
|---|---|
| `session.py` | `AnalyzeRequest`, `EmotionAnalysisResponse`, `ScenarioResponse`, `RecommendationItemResponse`, `RecommendationResponse`, `AnalyzeResponse` |

### Repositories (`backend/app/repositories/`)

| File | Interface |
|---|---|
| `emotion_session.py` | `EmotionSessionRepository(db)` — `create()`, `get_by_id()`, `get_by_public_id()`, `update_status()` |
| `recommendation.py` | `RecommendationRepository(db)` — `create()`, `get_by_id()`, `get_by_session_id()` |

### Services (`backend/app/services/`)

| File | Interface |
|---|---|
| `session.py` | `process_analyze_request(db, *, user_id, text, request_id) -> AnalyzeResponse` |
| `emotion.py` | `analyze_emotion(db, *, session_id, trace_id, text) -> dict` |
| `scenario.py` | `build_scenario(text, emotion_analysis) -> dict` |
| `recommendation.py` | `generate_recommendation(db, *, session_id, trace_id, emotion_analysis, scenario) -> dict` |
| | `generate_motivation_message(db, *, session_id, trace_id, emotion_analysis, scenario, recommendations) -> dict` |

### AI Layer (`backend/app/ai/`)

| File | Interface |
|---|---|
| `client.py` | `GeminiClient()` — `analyze_emotion(text)`, `generate_recommendation(emotion, scenario)`, `generate_motivation_message(emotion, scenario, recs)` |
| `parser.py` | `parse_emotion_analysis(raw_text)`, `parse_recommendation(raw_text)`, `parse_motivation_message(raw_text)` |
| `normalize.py` | `normalize_emotion_analysis(data)`, `normalize_recommendation(data)`, `normalize_motivation_message(data)` |
| `trace.py` | `record_trace(db, *, session_id, trace_id, step_type, input_payload, output_payload, latency_ms, ...)` |

### Prompts (`backend/app/prompts/`)

| File | Template Variables |
|---|---|
| `emotion_analysis.txt` | `{{user_input}}` |
| `recommendation_generation.txt` | `{{emotion_analysis}}`, `{{scenario}}` |
| `motivation_message.txt` | `{{emotion_analysis}}`, `{{scenario}}`, `{{recommendations}}` |

### API Routes (`backend/app/api/v1/`)

| File | Endpoints |
|---|---|
| `__init__.py` | Mounts `sessions_router` at prefix `/sessions` |
| `sessions.py` | `POST /analyze` → `AnalyzeRequest` → `process_analyze_request()` → `AnalyzeResponse` |

### Application Entry (`backend/app/`)

| File | Responsibility |
|---|---|
| `main.py` | FastAPI app factory, middleware, exception handlers, health check, router mount |

---

## API Contract

### `POST /api/v1/sessions/analyze`

**Request:**
```json
{
  "text": "string (1-2000 chars, required)"
}
```

**Success Response (200):**
```json
{
  "session_id": "uuid-string",
  "emotion_analysis": {
    "primary_emotion": "tired",
    "primary_emotion_label": "疲惫",
    "secondary_emotion": "lonely|null",
    "secondary_emotion_label": "孤独|null",
    "intensity": 0.7,
    "valence": -0.3,
    "arousal": 0.2,
    "confidence": 0.85,
    "potential_needs": {"items": ["rest"], "reasoning": "..."}
  },
  "scenario_reasoning": {
    "scenario_type": "tired_evening",
    "scenario_context": {
      "time_of_day": "evening",
      "day_of_week": "thursday",
      "is_weekend": false,
      "primary_emotion": "tired",
      "emotion_intensity": 0.7
    },
    "recommendation_strategy": "emotional_comfort",
    "strategy_reasoning": "用户在晚间表达疲惫...",
    "context_confidence": 0.7
  },
  "recommendation": {
    "strategy_used": "emotional_comfort",
    "total_items": 2,
    "items": [
      {
        "ranking_position": 1,
        "reason": "累了就找个舒服的地方坐坐",
        "emotion_match_score": 0.85,
        "scenario_fit_score": 0.8,
        "confidence": 0.8
      }
    ]
  },
  "motivation_message": "累了就别回家了，找个地方坐坐。"
}
```

**Error Response (4xx/5xx):**
```json
{
  "error": {
    "code": "AI_ANALYSIS_ERROR",
    "message": "AI emotion analysis failed",
    "trace_id": "uuid-string"
  }
}
```

### `GET /health`

**Response (200):**
```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

---

## Infrastructure Files

| File | Purpose |
|---|---|
| `alembic.ini` | Alembic migration config |
| `alembic/env.py` | Async migration environment |
| `alembic/versions/001_initial_schema.py` | Initial schema migration |
| `docker-compose.yml` | API + PostgreSQL 16 services |
| `requirements/base.txt` | 14 Python dependencies |
| `pytest.ini` | Test config (asyncio mode, markers) |
