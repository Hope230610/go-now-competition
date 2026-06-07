## Why

Go Now currently generates emotion-driven recommendations but has **zero visibility** into what happens after delivery. The system cannot answer: "Did the user see it? Click it? Go out? Was it useful?" Without this signal, the product is flying blind — it validates technically (Ignition L4) but has no behavioral data to validate the product hypothesis defined in `specs/reality_validation.md` (L3-L4).

P2 builds the **minimum behavioral instrumentation layer** to close this gap.

## What Changes

- **Event Backbone**: 3 event types (`recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`) routed through existing `InteractionLog` model. Backend `EventService` writes events + updates `Recommendation` lifecycle timestamps. Frontend emits events via fire-and-forget API calls.

- **Feedback Loop**: `POST /sessions/{id}/feedback` endpoint accepts minimal outcome signal (`went_out`, `satisfaction`, `mood_after`). Feedback prompt shown at next session start (non-intrusive, one-tap three-choice). Updates `Recommendation` outcome fields.

- **Minimal Scoring**: Deterministic scoring function inserted after archetype selection (Step 2.8). Uses existing `emotion_match` + `scenario_fit` from pipeline + optional `history_boost` from feedback data. Replaces hardcoded `0.0` scores on `RecommendationItem`.

- **Success Statistics**: Single aggregation structure `emotion → scenario → success_rate` computed from feedback. Used only for scoring boost and debugging. No ML, no profiling, no user modeling.

## Capabilities

### New Capabilities
- `event-backbone`: Behavioral event ingestion — frontend emits events, backend records to InteractionLog, Recommendation lifecycle updated (DELIVERED → ACTED_ON → COMPLETED)
- `feedback-collection`: Post-session feedback mechanism — next-session recall prompt, outcome recording, success signal computation
- `minimal-scoring`: Deterministic recommendation scoring — replaces LLM-guessed scores with computed values using existing pipeline outputs + optional feedback history
- `behavior-statistics`: Feedback aggregation — emotion→scenario success rates used for scoring boost and product validation

### Modified Capabilities
- `reality_validation`: P2 implements the event instrumentation layer required for L3-L4 measurement (events table in reality_validation.md spec)

## Impact

**Backend (5 new files, 6 modified files):**
- New: `services/event_service.py`, `services/feedback_service.py`, `services/scoring_service.py`, `api/v1/events.py`, `api/v1/feedback.py`
- Modified: `enums/session_status.py` (+3 values), `models/recommendation/recommendation.py` (+3 fields), `schemas/session.py` (response extension), `spec/runtime/ai_pipeline.py` (Step 2.8 insertion), `services/session.py` (event emission), `services/pipeline_adapter.py` (score computation)

**Frontend (3 new files, 4 modified files):**
- New: `services/eventService.ts`, `hooks/useEventTracking.ts`, `pages/FeedbackPrompt.tsx`
- Modified: `store/useAppStore.ts` (session_id persistence), `services/apiService.ts` (types + feedback API), `pages/Home.tsx` (feedback prompt), `pages/Result.tsx` (button wiring)

**Database:** 1 Alembic migration (Recommendation model: +3 nullable columns)

**API:** 2 new endpoints, 1 modified endpoint (additive schema change, backward compatible)

**Dependencies:** No new external dependencies.
