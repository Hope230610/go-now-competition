## 1. Backend Schema & Enum Extensions

- [x] 1.1 Extend `SessionStatus` enum: add `ACTIVE`, `FEEDBACK_PENDING`, `CLOSED` values. Governance: additive enum change, no existing logic affected.
- [x] 1.2 Extend `FeedbackStatus` enum: add `COMPLETED`, `EXPIRED` values. Governance: additive enum change.
- [x] 1.3 Extend `Recommendation` model: add nullable columns `outcome_score` (Float), `went_outcome` (Boolean), `satisfaction` (Integer), `feedback_at` (DateTime), `mood_after` (String(20)). Governance: additive nullable columns, no data loss.
- [x] 1.4 Create Alembic migration for Recommendation model changes. Governance: migration must be reversible.
- [x] 1.5 Create Pydantic schemas: `EventIngestRequest`, `FeedbackSubmitRequest`, `PendingFeedbackContext`, `SessionTimelineResponse` in `schemas/event.py` and `schemas/feedback.py`. Governance: new files only.
- [x] 1.6 Extend `AnalyzeResponse` schema: add `pending_feedback: PendingFeedbackContext | None = None`. Extend `RecommendationItemResponse`: add `recommendation_item_id`, `emotion_match_score`, `scenario_fit_score`. Governance: additive optional fields, backward compatible.

## 2. Backend Event System

- [x] 2.1 Create `InteractionLogRepository` in `repositories/interaction_log.py` with `create_event()` and `get_timeline()` methods. Governance: new file, append-only writes.
- [x] 2.2 Create `EventService` in `services/event_service.py`: `ingest_event()` writes to InteractionLog and updates Recommendation lifecycle (delivered_at, viewed_at, acted_at) based on event_type. Governance: new service, no existing logic modified.
- [x] 2.3 Create event endpoint `api/v1/events.py`: `POST /sessions/{session_id}/events` with validation against allowed event taxonomy. Governance: new endpoint, additive to API surface.
- [x] 2.4 Register event router in `app/main.py`. Governance: additive router registration.

## 3. Backend Feedback System

- [x] 3.1 Extend `RecommendationRepository`: add `get_pending_feedback(user_id)` and `update_lifecycle()` methods. Governance: additive repository methods.
- [x] 3.2 Create `FeedbackService` in `services/feedback_service.py`: `submit_feedback()` records event, updates Recommendation outcome fields, triggers `update_user_behavior_summary()`. Governance: new service.
- [x] 3.3 Create `update_user_behavior_summary()`: aggregates emotion→scenario→success_rate from feedback. Compute success as `went_out=true AND satisfaction>=4`. Governance: new function, no existing logic.
- [x] 3.4 Create feedback endpoint `api/v1/feedback.py`: `POST /sessions/{id}/feedback` and `GET /sessions/{id}/timeline`. Governance: new endpoints, additive to API surface.
- [x] 3.5 Register feedback router in `app/main.py`. Governance: additive router registration.

## 4. Backend Scoring Service

- [x] 4.1 Create `ScoringService` in `services/scoring_service.py`: deterministic `score_candidates()` using fixed weights (emotion_match: 0.30, scenario_fit: 0.25, history_boost: 0.00-0.10, novelty: 0.10, context: 0.15, diversity: 0.20). Governance: new service, no existing logic modified.
- [x] 4.2 Implement `emotion_match_score()`: normalize from `EmotionSpaceMatcher` archetype total_score to 0.0-1.0. Governance: pure computation, no side effects.
- [x] 4.3 Implement `history_boost()`: 0.0 when attempts < 10, ramps to max 0.10 at 50+ feedbacks. Governance: pure computation, cold start defaults to 0.
- [x] 4.4 Create `feedback_taxonomy.yaml` in `spec/core/`: event type definitions and scoring weight constants. Governance: new spec file.
- [x] 4.5 Extend `PipelineContext`: add `rerank_applied: bool`, `rerank_scores: dict` fields. Governance: additive dataclass fields with defaults.
- [x] 4.6 Insert scoring step (Step 2.8) in `ai_pipeline.py` between archetype selection and expression generation. Governance: new step, backward compatible (no-op when no scoring_service provided).
- [x] 4.7 Wire scoring into `PipelineAdapter._persist_results()`: replace hardcoded `emotion_match_score=0.0, scenario_fit_score=0.0` with computed values from context. Governance: replaces placeholder values with real computation.

## 5. Backend Session Service Integration

- [x] 5.1 Extend `process_analyze_request()` in `services/session.py`: after pipeline execution, check for pending feedback via `get_pending_feedback()`, attach to response, record `recommendation_delivered` event, update Recommendation status to DELIVERED. Governance: additive logic after existing pipeline completion.

## 6. Frontend Event System

- [x] 6.1 Create `eventService.ts` in `services/`: `emitEvent()` function with fire-and-forget pattern, plus convenience wrappers (`trackDelivered`, `trackClicked`, `trackSaved`). Governance: new file, silent-fail pattern.
- [x] 6.2 Extend `useAppStore`: add `sessionId`, `recommendationItemIds`, `pendingFeedback`, `selectedItemId` state fields. Governance: additive store fields.
- [x] 6.3 Extend `apiService.ts` types: add `recommendation_item_id`, `emotion_match_score`, `scenario_fit_score` to `RecommendationItem`; add `pending_feedback` to `AnalyzeResponse`; add `submitFeedback()` function. Governance: additive types and function.
- [x] 6.4 Create `useEventTracking.ts` hook: `useViewTracking()` for delayed view event (2s timer). Governance: new hook file.

## 7. Frontend Page Wiring

- [x] 7.1 Wire `Home.tsx` `handleStart()`: store `response.session_id` and `response.recommendation_item_ids` in Zustand; check `response.pending_feedback`. Governance: additive store writes.
- [x] 7.2 Wire `Result.tsx`: add `trackDelivered()` on mount, `trackClicked()` on "现在就出发" button onClick, `trackSaved()` on Heart button onClick. Governance: additive event calls, no UI changes.
- [x] 7.3 Create `FeedbackPrompt.tsx`: non-intrusive banner with three-tap buttons (很不错/一般/没去). Governance: new component.
- [x] 7.4 Wire `Home.tsx`: render `FeedbackPrompt` when `pendingFeedback` exists; on tap, call `submitFeedback()` API and dismiss. Governance: additive conditional render.

## 8. Integration Testing

- [x] 8.1 Test event ingestion: `POST /sessions/{id}/events` creates InteractionLog row and updates Recommendation lifecycle. Governance: test only.
- [x] 8.2 Test feedback submission: `POST /sessions/{id}/feedback` records outcome and updates Recommendation fields. Governance: test only.
- [x] 8.3 Test scoring: verify RecommendationItem scores are computed (not 0.0) after pipeline execution. Governance: test only.
- [x] 8.4 Test full loop: analyze → deliver event → click event → feedback → next analyze includes pending_feedback. Governance: test only.
- [x] 8.5 Test backward compatibility: existing `/analyze` response still works with old frontend (new fields are optional). Governance: test only.
