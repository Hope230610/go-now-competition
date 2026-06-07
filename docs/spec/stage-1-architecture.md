# Stage 1 — Architecture Design

> Reverse-engineered from actual codebase structure.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                         │
│  Frontend (React 19, NOT yet connected to backend API)      │
│  → Currently calls Gemini API directly via browser          │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP POST
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                        API LAYER                            │
│  FastAPI App (app/main.py)                                 │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Middleware                                          │    │
│  │  • Request ID injection (X-Request-ID)             │    │
│  │  • Structured logging (structlog JSON)             │    │
│  │  • Latency measurement                             │    │
│  │  • CORS (configurable origins)                     │    │
│  └─────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Exception Handlers                                 │    │
│  │  • GoNowException → structured JSON error          │    │
│  │  • Unhandled Exception → 500 generic error         │    │
│  └─────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Routes (app/api/v1/)                               │    │
│  │  • POST /api/v1/sessions/analyze                   │    │
│  │  • GET /health                                     │    │
│  └─────────────────────────────────────────────────────┘    │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                     SERVICE LAYER                           │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ session.py — Pipeline Orchestrator                  │    │
│  │  • Creates EmotionSession                           │    │
│  │  • Sequentially calls all services                  │    │
│  │  • Manages status transitions                       │    │
│  │  • Builds final AnalyzeResponse                     │    │
│  └─────────────────────────────────────────────────────┘    │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐      │
│  │ emotion  │  │ scenario │  │ recommendation       │      │
│  │ (AI)     │  │ (rule)   │  │ (AI)                 │      │
│  └────┬─────┘  └──────────┘  └──────┬───────────────┘      │
│       │                             │                       │
└───────┼─────────────────────────────┼───────────────────────┘
        │                             │
        ▼                             ▼
┌─────────────────────────────────────────────────────────────┐
│                       AI LAYER                             │
│  ┌──────────────┐  ┌──────────┐  ┌────────────────────┐    │
│  │ client.py    │  │ parser.py│  │ normalize.py       │    │
│  │ GeminiClient │  │ JSON     │  │ clamp + default +  │    │
│  │ + retry      │  │ extract  │  │ schema version     │    │
│  │ + prompt     │  │ + key    │  │                    │    │
│  │   loading    │  │ validate │  │                    │    │
│  └──────────────┘  └──────────┘  └────────────────────┘    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ trace.py — record_trace() → AIReasoningTrace        │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ prompts/ — 3 template files (emotion, rec, motivate)│   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    REPOSITORY LAYER                         │
│  EmotionSessionRepository                                  │
│    • create(), get_by_id(), get_by_public_id()            │
│    • update_status() — lifecycle state transitions         │
│  RecommendationRepository                                  │
│    • create(), get_by_id(), get_by_session_id()           │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    DATA LAYER                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ SQLAlchemy 2.0 Async ORM                            │   │
│  │  • 11 entity models (5 mixins)                      │   │
│  │  • PostgreSQL ENUM types                            │   │
│  │  • JSONB columns for flexible data                  │   │
│  │  • Partial indexes, naming conventions              │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ PostgreSQL 16 (asyncpg driver)                      │   │
│  │  • Connection pool: 5 base + 10 overflow            │   │
│  │  • Pool recycle: 1800s, pre-ping enabled            │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Alembic migrations                                  │   │
│  │  • 001_initial_schema.py (single migration)         │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## Module Breakdown

### 1. Core Infrastructure (`app/core/`)

| Module | Responsibility | Key Classes/Functions |
|---|---|---|
| `config.py` | Application settings via env vars | `Settings(BaseSettings)`, `get_settings()` |
| `exceptions.py` | Domain-specific exception hierarchy | `GoNowException` → 5 subtypes |
| `context.py` | Request-scoped context propagation | `trace_id_var`, `session_id_var` (ContextVar) |
| `logging.py` | Structured logging configuration | `setup_logging()` — structlog JSON pipeline |

### 2. API Layer (`app/api/v1/`)

| Module | Responsibility | Endpoints |
|---|---|---|
| `__init__.py` | Router registration | Mounts `sessions_router` under `/sessions` |
| `sessions.py` | Request validation + delegation | `POST /analyze` → validates, calls `process_analyze_request()` |

### 3. Service Layer (`app/services/`)

| Module | Responsibility | Dependencies |
|---|---|---|
| `session.py` | Pipeline orchestrator — 8-step sequential flow | All other services, repositories, models |
| `emotion.py` | AI emotion analysis | `GeminiClient`, `record_trace` |
| `scenario.py` | Rule-based scenario classification | None (pure function) |
| `recommendation.py` | AI recommendation + motivation generation | `GeminiClient`, `record_trace` |

### 4. AI Layer (`app/ai/`)

| Module | Responsibility | Key Design |
|---|---|---|
| `client.py` | Gemini API wrapper with retry | `GeminiClient` — 3 retries, exponential backoff, prompt template loading |
| `parser.py` | JSON extraction from LLM text | Regex `json` code block stripping → `json.loads` → key validation |
| `normalize.py` | Schema normalization + clamping | Float clamping, string coercion, `_schema_version` tagging |
| `trace.py` | Audit trail recording | Creates `AIReasoningTrace` records per AI step |

### 5. Prompts (`app/prompts/`)

| File | Purpose | Template Variables |
|---|---|---|
| `emotion_analysis.txt` | Emotion recognition prompt | `{{user_input}}` |
| `recommendation_generation.txt` | Place recommendation prompt | `{{emotion_analysis}}`, `{{scenario}}` |
| `motivation_message.txt` | Motivation push message prompt | `{{emotion_analysis}}`, `{{scenario}}`, `{{recommendations}}` |

### 6. Data Layer (`app/models/`, `app/repositories/`)

| Module | Responsibility |
|---|---|
| `models/base.py` | SQLAlchemy `DeclarativeBase` with naming conventions |
| `models/mixins/` | 5 reusable mixins: ID, Timestamp, Immutable, SoftDelete, Trace |
| `models/user/` | User entity (anchor for all data) |
| `models/emotion/` | EmotionSession, EmotionSnapshot, EmotionAnalysis, Scenario |
| `models/recommendation/` | Recommendation, RecommendationItem, ExplainabilityRecord, MotivationMessage |
| `models/ai/` | AIReasoningTrace (append-only audit) |
| `models/infra/` | InteractionLog (system event log) |
| `repositories/emotion_session.py` | `EmotionSessionRepository` — CRUD + status transitions |
| `repositories/recommendation.py` | `RecommendationRepository` — CRUD |

### 7. Supporting Types (`app/enums/`, `app/types/`)

| Module | Responsibility |
|---|---|
| `enums/` | 4 enums: SessionStatus, InputMethod, RecommendationStatus, FeedbackStatus |
| `types/` | 6 TypedDict files defining JSONB column schemas |

---

## Responsibility Split

```
API Layer:          Request validation → delegate → format response
                    NOT: business logic, AI calls, DB queries

Service Layer:      Orchestration, state management, cross-cutting
                    NOT: raw AI calls, raw DB queries, prompt templates

AI Layer:           LLM communication, parsing, normalization
                    NOT: business decisions, DB persistence

Repository Layer:   Data access patterns
                    NOT: business logic, status transitions (partially violated)

Prompts:            AI behavior specification
                    NOT: logic, data transformation
```

---

## Data Flow (Single Request)

```
Request (text)
  → AnalyzeRequest.text (Pydantic validation: 1-2000 chars)
  → process_analyze_request(user_id, text, request_id)
    → EmotionSessionRepository.create()         [DB write]
    → EmotionSnapshot(raw_input={"text":...})   [DB write]
    → analyze_emotion(text)
      → GeminiClient.analyze_emotion(text)      [LLM call #1]
      → parse_emotion_analysis(raw_text)         [JSON parse]
      → normalize_emotion_analysis(data)         [clamping]
      → record_trace(...)                        [DB write]
    → EmotionAnalysis(...)                       [DB write]
    → build_scenario(text, emotion_result)       [CPU only]
    → Scenario(...)                              [DB write]
    → generate_recommendation(...)
      → GeminiClient.generate_recommendation(...) [LLM call #2]
      → parse_recommendation(raw_text)            [JSON parse]
      → normalize_recommendation(data)            [clamping]
      → record_trace(...)                         [DB write]
    → generate_motivation_message(...)
      → GeminiClient.generate_motivation_message(...) [LLM call #3]
      → parse_motivation_message(raw_text)              [JSON parse]
      → normalize_motivation_message(data)              [clamping]
      → record_trace(...)                               [DB write]
    → RecommendationRepository.create()          [DB write]
    → RecommendationItem(...) × N               [DB write × N]
    → MotivationMessage(...)                    [DB write]
    → EmotionSessionRepository.update_status(COMPLETED) [DB write]
  → AnalyzeResponse (JSON)
```

**Total DB writes per request: ~8 + N items** (flushed in batches)
**Total LLM calls per request: 3**
