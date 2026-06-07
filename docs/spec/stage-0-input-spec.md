# Stage 0 — Input Spec Understanding

> Reverse-engineered from existing codebase. Not derived from user description.

---

## Problem Statement

Go Now (现在就出发) is an AI-powered emotional travel decision assistant that converts a user's free-text emotional expression into a structured, personalized place recommendation and a low-pressure motivation message.

The system answers one question: **"Based on how I feel right now, where should I go?"**

It does NOT answer: navigation, real-time location, or social planning. The product is a **decision-reduction engine**, not a map tool.

---

## Functional Scope (Inferred from Code)

| Capability | Implementation Status | Evidence |
|---|---|---|
| Accept free-text emotion input | Implemented | `POST /api/v1/sessions/analyze` → `AnalyzeRequest.text` (1-2000 chars) |
| AI emotion recognition | Implemented | `GeminiClient.analyze_emotion()` → structured emotion labels + valence/arousal/intensity |
| Rule-based scenario classification | Implemented | `build_scenario()` — time-of-day + emotion → scenario_type + strategy |
| AI place recommendation generation | Implemented | `GeminiClient.generate_recommendation()` → 2-3 place types with reasoning |
| AI motivation message generation | Implemented | `GeminiClient.generate_motivation_message()` → 15-30 char push message |
| Full pipeline orchestration | Implemented | `process_analyze_request()` — 8-step sequential pipeline |
| Structured AI output parsing | Implemented | `parser.py` — JSON extraction with key validation |
| AI output normalization | Implemented | `normalize.py` — clamping, defaulting, schema versioning |
| AI reasoning audit trail | Implemented | `record_trace()` → `AIReasoningTrace` per AI step |
| PostgreSQL persistence | Implemented | 11 ORM models, full relational schema |
| Async database sessions | Implemented | SQLAlchemy 2.0 async + asyncpg |
| Structured logging | Implemented | structlog with JSON output, trace_id propagation |
| Request tracing | Implemented | `X-Request-ID` middleware, `trace_id_var` context var |
| Retry with backoff | Implemented | tenacity `@retry` on `GeminiClient._generate()` |
| CORS support | Implemented | `CORSMiddleware` with configurable origins |
| Health check | Implemented | `GET /health` |
| Anonymous user (alpha) | Implemented | `get_default_user_id()` creates/returns first active user |
| Input validation | Implemented | Pydantic `AnalyzeRequest` + `MAX_TEXT_LENGTH` = 10000 |

---

## Constraints

### Technical Constraints
1. **AI Model**: Locked to `gemini-2.0-flash` via `GEMINI_MODEL` setting
2. **Database**: PostgreSQL 16 with asyncpg driver (required for JSONB, ENUM types)
3. **No Location Data**: No place database exists — recommendations are place *types*, not specific venues
4. **No Auth**: Alpha stage uses anonymous default user; no JWT/session/auth middleware
5. **No Frontend Integration**: Frontend still calls Gemini API directly (`geminiService.ts`); backend API is not yet wired into frontend
6. **Single Endpoint**: Only one API endpoint exists: `POST /api/v1/sessions/analyze`
7. **Synchronous Pipeline**: All 8 steps run sequentially within a single request; no async job queue
8. **No Caching**: No Redis or in-memory caching layer implemented
9. **No Rate Limiting**: No request rate limiting on the API

### Data Constraints
10. **Text-only input**: Only `InputMethod.TEXT` is actually used; voice/emoji are defined but unimplemented
11. **Chinese primary language**: Prompts are in Chinese; `language="zh-CN"` is hardcoded
12. **Schema version**: All AI outputs tagged with `_schema_version: "v1"`
13. **Score ranges**: intensity [0,1], valence [-1,1], arousal [0,1], confidence [0,1] — enforced by normalize layer

### Product Constraints
14. **No personalization**: No user history or preference learning (P3 scope)
15. **No feedback loop**: `FeedbackStatus.PENDING` is set but no feedback collection API exists
16. **No recommendation status tracking**: No API to mark recommendations as delivered/viewed/acted_on
17. **Temperature/time only**: Scenario uses UTC hour + day-of-week; no weather, location, or calendar

---

## Key Risks

| Risk | Severity | Evidence | Mitigation in Code |
|---|---|---|---|
| **LLM output hallucination** — Gemini returns malformed JSON or violates schema | High | `parser.py` raises `AISchemaError` on parse failure; `normalize.py` clamps values | Retry (3x), parse validation, normalization with defaults |
| **Single point of failure** — Gemini API down = entire system down | High | `GeminiClient._generate()` retries 3x with exponential backoff | No fallback strategy; `AIAnalysisError` returns 502 |
| **No input sanitization** — User input injected directly into prompts | Medium | `_load_prompt().replace("{{user_input}}", text)` in `client.py` | No escaping, no prompt injection defense |
| **No auth** — Anyone can call the API, consume Gemini quota | Medium | `get_default_user_id()` returns first active user for all requests | Alpha acceptable; production blocker |
| **No rate limiting** — Abuse potential for Gemini API costs | Medium | No rate limiter middleware | None implemented |
| **UTC-only time** — Scenario classification ignores user timezone | Low | `datetime.now(timezone.utc)` in `build_scenario()` | Acceptable for alpha; Chinese users get wrong time-of-day |
| **GeminiClient instantiated per request** — No connection reuse | Low | `GeminiClient()` created in each service function | No pooling; may cause latency overhead |
| **DB session auto-commit** — Early commit on success path | Low | `get_async_session()` commits after yield | Could commit partial state if exception occurs after flush |
| **No graceful degradation** — Motivation generation failure blocks entire pipeline | Medium | `generate_motivation_message` called sequentially; failure → full pipeline failure | No fallback to skip motivation step |
| **Large prompt injection surface** — Emotion analysis prompt includes raw user text | Medium | User text placed directly in prompt template | No input length check at prompt level (only at API level) |

---

## Domain Entities (Count: 11 ORM Models)

| Entity | Table | Lifecycle | Immutability |
|---|---|---|---|
| User | `users` | Mutable (soft delete) | Mutable |
| EmotionSession | `emotion_sessions` | State machine (6 states) | Mutable |
| EmotionSnapshot | `emotion_snapshots` | Write-once | Immutable |
| EmotionAnalysis | `emotion_analyses` | Write-once | Immutable |
| Scenario | `scenarios` | Write-once | Immutable |
| Recommendation | `recommendations` | State machine (6 states) | Mutable |
| RecommendationItem | `recommendation_items` | Write-once | Immutable |
| ExplainabilityRecord | `explainability_records` | Write-once | Immutable |
| MotivationMessage | `motivation_messages` | Write-once | Immutable |
| AIReasoningTrace | `ai_reasoning_traces` | Append-only | Immutable |
| InteractionLog | `interaction_logs` | Append-only | Immutable |

---

## AI Pipeline (Actual Flow)

```
User text (1-2000 chars)
  │
  ▼
[1] Create EmotionSession (status=created)
  │
  ▼
[2] Capture EmotionSnapshot (raw_input, input_method=text)
  │
  ▼
[3] Gemini: analyze_emotion(text)           ← AI CALL #1
  │   → parse_emotion_analysis()            ← JSON parse + key validation
  │   → normalize_emotion_analysis()        ← clamp + default + schema version
  │   → record_trace()                      ← audit trail
  │   → Persist EmotionAnalysis
  │
  ▼
[4] build_scenario(text, emotion_result)    ← RULE-BASED (no LLM)
  │   → time_of_day + primary_emotion → scenario_type + strategy
  │   → Persist Scenario
  │
  ▼
[5] Gemini: generate_recommendation(...)    ← AI CALL #2
  │   → parse_recommendation()
  │   → normalize_recommendation()
  │   → record_trace()
  │
  ▼
[6] Gemini: generate_motivation_message(...) ← AI CALL #3
  │   → parse_motivation_message()
  │   → normalize_motivation_message()
  │   → record_trace()
  │
  ▼
[7] Persist Recommendation + Items + MotivationMessage
  │
  ▼
[8] Status=completed → Return AnalyzeResponse
```

**Total LLM calls per request: 3** (emotion analysis, recommendation, motivation)
