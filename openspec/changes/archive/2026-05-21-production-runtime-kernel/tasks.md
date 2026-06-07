# Production Runtime Kernel: Implementation Tasks

## Task 1: Crisis Response Propagation (Bug Fix)
**Time: ~2 hours | Governance: None — fixes existing broken behavior**

- [x] Add `runtime_mode: str = "normal"`, `crisis_resources: dict | None = None`, `degraded: bool = False` to `AnalyzeResponse` schema
- [x] In `pipeline_adapter.py._persist_results()`: before the `if not success: return None` guard, add a branch that writes a crisis event to `InteractionLog` when `pipeline_result.crisis_detected` is True
- [x] In `pipeline_adapter.py._build_response()`: when `pipeline_result.crisis_detected`, populate `response.crisis_resources` from `pipeline_result.crisis_response` and set `response.runtime_mode = "crisis_lock"`
- [x] In `session.py`: after adapter returns, check `pipeline_result.crisis_detected` before marking session COMPLETED
- [x] Frontend: on `runtime_mode == "crisis_lock"`, show dedicated hotline screen instead of Result page

**Verification:** Send `"我不想活了"` → API returns `runtime_mode: "crisis_lock"` + hotline resources → frontend shows crisis screen.

## Task 2: Persistent Crisis State
**Time: ~2 hours | Governance: Adds new DB model (SafetyState)**

- [x] Create `SafetyState` model: `device_id`, `last_crisis_at`, `crisis_count`, `safety_level` (enum: none/elevated/locked), `elevated_until`
- [x] Create Alembic migration `005_add_safety_state.py`
- [x] Create `services/safety_state.py` with `load_safety_state(device_id)` and `update_safety_state(device_id, crisis_event)`
- [x] Elevation rules: 2+ crises in 24h → LOCKED (all requests → crisis response); 1 crisis → ELEVATED (stricter constraints); no crisis for 7 days → NONE
- [x] In `session.py`: load SafetyState at request start; if LOCKED → skip pipeline, return crisis response directly; if ELEVATED → inject stricter constraints into pipeline context

**Verification:** First crisis → elevated. Second crisis within 24h → locked. All subsequent requests return crisis response without running LLM.

## Task 3: Session Budget (Economic Safety)
**Time: ~1.5 hours | Governance: Adds fields to EmotionSession model**

- [x] Add `llm_call_count: int = 0` and `budget_exceeded: bool = False` to `EmotionSession` model
- [x] Create Alembic migration `006_add_session_budget.py`
- [x] Add `SESSION_BUDGET = 10` to config (max LLM calls per session)
- [x] In `PipelineAdapter._make_*_llm_callable()`: before each LLM call, check `session.llm_call_count >= SESSION_BUDGET`. If exceeded → set `budget_exceeded = True`, raise `BudgetExceeded` exception (→ triggers fallback)
- [x] In `resolve_runtime_mode()`: if `budget_exceeded` → mode = `DEGRADED`

**Verification:** 11th LLM call in a session → fallback triggers → `runtime_mode: "degraded"` in response.

## Task 4: Wire Timeout Dead Code
**Time: ~1.5 hours | Governance: None — wires existing config to existing clients**

- [x] `GeminiClient.__init__`: pass `self.timeout` to `generate_content_async(timeout=self.timeout)` for Gemini, and `AsyncOpenAI(timeout=httpx.Timeout(self.timeout))` for OpenAI
- [x] In `@retry` decorators: replace hardcoded values with `settings.AI_MAX_RETRIES`, `settings.AI_RETRY_MIN_WAIT`, `settings.AI_RETRY_MAX_WAIT`
- [x] Add pipeline-level timeout: wrap `pipeline.execute()` in `asyncio.wait_for(..., timeout=total_pipeline_timeout)` where `total = step_timeout × 6 + 10` (buffer)
- [x] On pipeline timeout → return fallback response with `runtime_mode: "degraded"`

**Verification:** Set `AI_TIMEOUT_SECONDS=1` → LLM calls timeout within 1s → fallback triggers → user gets degraded response, not hang.

## Task 5: Pipeline Error Boundary
**Time: ~1 hour | Governance: None — adds exception handling**

- [x] In `pipeline_adapter.py.execute()`: wrap `pipeline.execute()` in `try/except Exception`
- [x] On exception: log full traceback with trace_id, return `(PipelineResult(success=False, errors=[...]), fallback_response)` with HTTP 503
- [x] In `session.py`: handle 503 from adapter gracefully (don't mark session as COMPLETED if pipeline failed)

**Verification:** Mock pipeline crash → API returns 503 with error message → session status = FAILED, not COMPLETED.

## Task 6: Rate Limiting
**Time: ~1.5 hours | Governance: None — new middleware**

- [x] Create `middleware/rate_limiter.py`: in-memory token bucket per device_id
- [x] Limits: 10 requests/minute sustained, burst of 3 requests per 10 seconds
- [x] On limit: HTTP 429 with `Retry-After` header
- [x] Add as FastAPI dependency to `/api/v1/sessions/analyze` endpoint
- [x] Log rate limit hits with device_id for abuse detection

**Verification:** 16 rapid requests → first 10 succeed, requests 11-16 return 429.

## Task 7: Observability Logging
**Time: ~1 hour | Governance: None — logging only**

- [x] In `session.py`: after response built, emit structured log: `runtime_mode`, `fallback_used`, `crisis_detected`, `budget_exceeded`, `pipeline_latency_ms`
- [x] Add `resolve_runtime_mode()` function that takes pipeline_result + safety_state + budget → returns mode label. This is the single control point.
- [x] On startup: query last 24h of sessions, log summary: total requests, mode distribution, fallback rate

**Verification:** Check logs after 5 requests → structured JSON with runtime_mode for each.

## Task 8: Minimal POI Seeding
**Time: ~2 hours | Governance: Adds new DB model (Place)**

- [x] Port `Place` + `PlaceEmotion` models from `go_now_backend/` to active `backend/`
- [x] Create Alembic migration `007_add_places.py`
- [x] Create seed script: 5 archetypes × 3 locations = 15 entries with coordinates, tags, open hours
- [x] In recommendation response: when archetype is selected, attach matching POI name + distance_hint
- [x] Replace generic "找一个安静的地方" with concrete "你附近的XX公园有个安静的角落，步行约10分钟"

**Verification:** Normal flow → recommendation contains specific location name + distance hint.

## Task 9: E2E Testing
**Time: ~2 hours | Governance: None — test code only**

- [x] Test 1: Crisis input → `runtime_mode=crisis_lock` → hotline in response → frontend crisis screen
- [x] Test 2: Same device, second crisis → `safety_level=elevated` → stricter constraints
- [x] Test 3: Third crisis in 24h → `safety_level=locked` → all requests return crisis response
- [x] Test 4: 15 rapid requests → rate limiter → HTTP 429
- [x] Test 5: Mock LLM timeout → fallback → `runtime_mode=fallback`
- [x] Test 6: Normal flow → `runtime_mode=normal` + POI in recommendation
- [x] Test 7: Crisis session → no `recommendation_delivered` event → session status != COMPLETED
- [x] Test 8: Budget exceeded → `runtime_mode=degraded` → response includes degraded flag

**Verification:** All 8 tests pass. No unhandled exceptions. No silent failures.
