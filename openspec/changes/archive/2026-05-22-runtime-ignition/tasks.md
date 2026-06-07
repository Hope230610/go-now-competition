# Runtime Ignition: Implementation Tasks

## Task 1: Environment Configuration
- [x] Populate `.env` with GEMINI_API_KEY, DATABASE_URL, and required settings
- [x] Verify `app/core/config.py` reads all required env vars
- [x] Verify `.env` is in `.gitignore`

## Task 2: Docker Compose Verification
- [x] Run `docker-compose up` — API and DB start without error
- [x] API `/health` endpoint returns `{"status": "ok"}`
- [x] PostgreSQL passes healthcheck
- [x] **L0 achieved**

## Task 3: Database Migration
- [x] Run `alembic upgrade head` inside container
- [x] Verify all tables created (check with `\dt` in psql)
- [x] Verify no migration errors or warnings
- [x] **L1 achieved**

## Task 4: API Smoke Test
- [x] Send `POST /api/v1/sessions/analyze` with `{"text": "test"}`
- [x] Response is HTTP 200 with valid JSON
- [x] Response contains all required fields (emotion_analysis, scenario_reasoning, recommendations, motivation_message)
- [x] **L2 achieved**

## Task 5: Gemini Integration
- [x] Verify GeminiClient connects with real API key
- [x] Emotion analysis step returns real output (not fallback)
- [x] Recommendation step returns real items (not fallback)
- [x] Motivation step returns real message (not fallback)
- [x] DB records created for all pipeline outputs
- [x] **L3 achieved**

## Task 6: Frontend E2E
- [x] Frontend dev server starts (`npm run dev`)
- [x] Home page renders with input form
- [x] Submit text — Analysis page shows loading state
- [x] Result page renders real recommendation from backend
- [x] No console errors
- [x] **L4 achieved**

## Task 7: Stability Verification
- [x] Run 5 consecutive requests with different inputs
- [x] All 5 succeed without crash
- [x] Check backend logs for any warnings
- [x] Check DB for correct record creation
- [x] **Pass criteria met**

## Task 8: Known Issue Documentation
- [x] Document any prompts that feel wrong (tone, language, style)
- [x] Document any emotion mappings that seem off
- [x] Document any fallback paths that were triggered
- [x] This becomes input for Prompt Calibration Sprint
