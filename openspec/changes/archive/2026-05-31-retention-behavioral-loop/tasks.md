## 1. Cold-Start Backend Infrastructure

- [x] 1.1 Add `first_session` state to `BehaviorState` enum in `behavior.py` schema and update `BehaviorAggregator.compute_state()` to return `first_session` when session_count=1 and no behavioral history. **Governance impact:** None — state enum is internal; no governance-gated capabilities affected.
- [x] 1.2 Add `first_contact` policy entry to `policy_registry.py` STATE_POLICY_RULES mapping: `first_session + any p_go -> first_contact`. Wire into PolicyEngine priority chain at priority-0 (before experiment override). **Governance impact:** None — policy registry is a static data table; no governance boundaries crossed.
- [x] 1.3 Add `first_contact` InterventionProfile calibration in `intervention_dial.py`: empathy=0.8, action=0.2, recommendation_count=1. Add cold-start pressure ceiling of 0.3. **Governance impact:** None — InterventionDial is a pure function; no governance-gated writes.
- [x] 1.4 Add `cold_start_note` field to recommendation item response in `schemas/session.py` AnalyzeResponse. Populate in `PipelineAdapter` when `is_cold_start=True` on PipelineContext. **Governance impact:** None — schema extension on existing response; no new capabilities.
- [x] 1.5 Update `ProbabilityEstimator` to use cold-start default `p_go=0.5` when `first_session` state is present (currently only triggers on `None` state). Verify cold-start signal quality remains `cold_start`. **Governance impact:** None — estimator is a pure function with no governance side effects.

## 2. Continuation Prompt Backend

- [x] 2.1 Add `continuation_prompt: Optional[str] = None` field to `AnalyzeResponse` schema in `schemas/session.py`. **Governance impact:** None — optional field addition to existing response schema.
- [x] 2.2 Implement continuation prompt generation logic in `PipelineAdapter._build_response()`: compute valence_delta from emotion_analysis input vs output, select appropriate prompt string. Add cold-start prompt for session_count <= 1. **Governance impact:** None — response construction is post-pipeline; no governance-gated behavior affected.

## 3. Retention Funnel Events Backend

- [x] 3.1 Expand `BehaviorEventService` event type whitelist to include `session_started`, `feedback_tapped`, `return_session`. No schema migration needed — event types are stored in existing `event_type` string column. **Governance impact:** None — event type whitelist is internal validation; no governance boundaries.
- [x] 3.2 Add `session_started` event recording in `PipelineAdapter` after successful pipeline completion (non-blocking, fire-and-forget). Include `session_id` and `policy_applied` in event_data. **Governance impact:** None — fire-and-forget event; does not affect pipeline output or governance state.
- [x] 3.3 Add `return_session` event recording in `SessionService.process_analyze_request()` when a new session is created for a user who had a `session_started` event within 7 days. Query last `session_started` event timestamp for the user. **Governance impact:** None — event recording is observational; no governance-gated writes.
- [x] 3.4 Create `GET /api/v1/admin/funnel` endpoint in new `api/v1/funnel.py` router. Implement aggregated query for `session_started`, `feedback_tapped`, `return_session` counts over configurable day window. Return conversion rates. **Governance impact:** Low — new read-only admin endpoint; requires admin role check. No writes to governance-gated tables.

## 4. Frontend In-Card Reactions

- [x] 4.1 Add `ReactionBar` component to `go_now_frontend/src/components/ReactionBar.tsx`: three icon buttons (heart / neutral / dismiss), single-tap interaction, visual state change on tap. No confirmation or modal. **Governance impact:** None — UI component; no backend governance interaction.
- [x] 4.2 Integrate `ReactionBar` into `Result.tsx` recommendation cards, positioned below the existing "Go Now" button. Wire tap handlers to call existing `POST /sessions/{id}/recommendations/{item_id}/feedback` endpoint and `POST /sessions/{id}/behaviors` with `event_type: "feedback_tapped"`. Both calls fire-and-forget. **Governance impact:** None — uses existing endpoints; no new backend capabilities.
- [x] 4.3 Add `reaction_sent` local state tracking per card in Result.tsx to prevent duplicate taps on same recommendation item within the session. Visual state persists across card scroll. **Governance impact:** None — frontend-only state management.

## 5. Frontend Continuation Prompt & Cold-Start UX

- [x] 5.1 Add `continuation_prompt` field to `AnalyzeResponse` TypeScript interface in `apiService.ts`. **Governance impact:** None — frontend type definition.
- [x] 5.2 Render `continuation_prompt` text on Result page as a subtle footer line below the recommendation cards, styled as ambient text (not a button or CTA). Dismiss on scroll. **Governance impact:** None — frontend display of existing response field.
- [x] 5.3 Add `cold_start_note` field to recommendation item TypeScript interface. Render as a small contextual tag on recommendation cards when present. **Governance impact:** None — frontend display of existing response field.

## 6. Admin Funnel Dashboard

- [x] 6.1 Create minimal `FunnelDashboard.tsx` page in `go_now_frontend/src/pages/` showing funnel metrics (sessions → reactions → returns) as a simple table or stat cards. Data from `GET /api/v1/admin/funnel`. **Governance impact:** None — read-only admin page; no backend writes.

## 7. Integration & Verification

- [x] 7.1 Write integration test for cold-start flow: verify first session gets `first_contact` policy, `first_session` state, `cold_start_note` on recommendation, and `continuation_prompt` set. Verify fourth session reverts to normal policy. **Governance impact:** None — test only.
- [x] 7.2 Write integration test for retention funnel: verify `session_started` event on pipeline completion, `return_session` event on second session within 7 days, and `feedback_tapped` event on reaction tap. Verify funnel endpoint returns correct aggregation. **Governance impact:** None — test only.
- [x] 7.3 Write integration test for continuation prompt: verify prompt selection based on valence_delta (positive, neutral, cold-start, empathy-only). **Governance impact:** None — test only.
- [ ] 7.4 Manual E2E test: complete a full user flow (first session -> reaction -> second session -> return_session event -> funnel query). Verify all events fire and funnel data is accurate. **Governance impact:** None — manual verification.
