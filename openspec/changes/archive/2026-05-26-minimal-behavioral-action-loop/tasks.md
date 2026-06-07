## 1. Data Model — ActionSession

- [x] 1.1 Create Alembic migration for `action_sessions` table with fields: id, emotion_session_id, user_id, place_id, place_name, latitude, longitude, action_state (enum), navigation_opened_at, departure_confirmed_at, arrival_confirmed_at, abandoned_at, reflected_at, metadata_ (JSONB), created_at, updated_at. Governance impact: new model within existing ORM patterns, no governance boundary change.
- [x] 1.2 Create `ActionSession` SQLAlchemy model in `backend/app/models/behavior/` with relationship to EmotionSession. Governance impact: none — model layer only.
- [x] 1.3 Create Pydantic schemas for ActionSession: `ActionSessionCreate`, `ActionSessionResponse`, `ActionSessionUpdate`. Governance impact: none — schema layer only.

## 2. Backend Action API

- [x] 2.1 Create `POST /api/v1/sessions/{session_id}/action` endpoint: validates session exists, creates ActionSession with place context, returns action_session_id. Handles idempotency (duplicate taps). Governance impact: new endpoint — must be registered in API router; no governance enforcement change needed.
- [x] 2.2 Create `PATCH /api/v1/action/{action_session_id}` endpoint: updates action_state transitions (NAVIGATING→DEPARTED→ARRIVED/ABANDONED→REFLECTED). Validates state machine transitions. Governance impact: state transitions are internal, no governance boundary.
- [x] 2.3 Create `POST /api/v1/action/{action_session_id}/reflection` endpoint: accepts optional reflection text, stores in metadata_, transitions to REFLECTED state. Governance impact: none.

## 3. Event System Extension

- [x] 3.1 Add 6 new event types to the event taxonomy enum: `navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection`. Update validation in behavior_event_service.py. Governance impact: event taxonomy is a closed set managed by behavior_event_service; no governance rule change.
- [x] 3.2 Implement action event emission logic in frontend eventService.ts: `trackNavigationOpened()`, `trackDepartureStarted()`, `trackArrivalConfirmed()`, `trackActionAbandoned()`, `trackReturnAfterAction()`, `trackDelayedReflection()`. Governance impact: none — frontend event emission.
- [x] 3.3 Extend recommendation lifecycle state machine to support action-phase states: NAVIGATING, DEPARTED, ARRIVED, ACTION_ABANDONED. Update Recommendation.status transitions in event backbone. Governance impact: lifecycle extension within existing recommendation model; governance pre-reward validation unaffected.

## 4. Frontend — Map Deeplink & Action Flow

- [x] 4.1 Create `openMapNavigation(destination)` utility: platform detection (iOS/Android/desktop), Apple Maps deeplink, Google Maps deeplink, web fallback. Governance impact: none — pure frontend utility.
- [x] 4.2 Wire primary CTA "出发 →" in Result.tsx: create ActionSession via API, call openMapNavigation(), emit navigation_opened event. Governance impact: none — UI interaction.
- [x] 4.3 Add action state to Zustand store (useAppStore): actionSessionId, actionState, actionTimestamps. Governance impact: none — frontend state.
- [x] 4.4 Implement soft departure confirmation UI: non-blocking prompt "已经出发了吗？" shown when user returns to app after navigation. Dismissible. Calls PATCH to update action_state to DEPARTED. Governance impact: none — UI component.

## 5. Result Page Redesign

- [x] 5.1 Restructure Result page CTA hierarchy: primary "出发 →" (action), secondary "收藏" (save), tertiary "换个推荐" (retry). Governance impact: none — UI layout.
- [x] 5.2 Move emotion analysis to collapsible summary above the fold. Move recommendation reasoning to expandable "为什么推荐这里" section below action buttons. Governance impact: none — UI reorganization.
- [x] 5.3 Add destination card with place name, activity type, estimated duration above CTA. Governance impact: none — UI component.

## 6. Behavioral Runtime Integration

- [x] 6.1 Extend behavior_event_service.py `record_event()` to handle action event types and dispatch to orchestrator via existing `dispatch_event_circulation()`. Governance impact: event routing within existing orchestrator; no new governance rules.
- [x] 6.2 Add action confidence weighting to signal_extraction stage: explicit=1.0, inferred=0.5, low=0.2. Store in user's behavioral profile as action_activation signal. Governance impact: new signal key — must be registered in preference-signal-runtime signal catalog.
- [x] 6.3 Extend outcome_evaluation stage to detect action completion: arrival_confirmed and delayed_reflection contribute to positive outcome scoring. Governance impact: outcome evaluation extends existing reward computation scope.

## 7. Intervention Timing

- [x] 7.1 Implement intervention trigger rules in the existing intervention_dial or policy engine: departure_hesitation (10min after nav), abandonment_recovery (2h after abandon), arrival_reflection (30min after arrival), next_day_continuation (next morning). Governance impact: intervention rules checked against existing pressure ceiling — no new governance architecture.
- [x] 7.2 Add action intervention cooldown (30min between any two action interventions) to the existing cooldown tracking system. Governance impact: extends existing cooldown rules.
- [x] 7.3 Implement silence conditions: suppress interventions during first 5min, after arrival confirmed, after user dismissal, when state is frozen/overload, when session >24h old. Governance impact: extends existing safety constraints.

## 8. Auto-Abandonment & Cleanup

- [x] 8.1 Implement ActionSession auto-abandonment: background task or cron that transitions sessions to ABANDONED after 4h without state change. No user notification. Governance impact: background job — must not interfere with existing circulation jobs.

## 9. Metrics & Observability

- [x] 9.1 Define and implement action activation metrics: action_start_rate (CTA taps / sessions), navigation_open_rate (nav opened / CTA taps), completion_rate (arrival / nav opened), return_after_action_rate, reflection_rate. Governance impact: observability extension within existing runtime-observatory.
- [x] 9.2 Add action-phase metrics to the observability stage in the orchestrator. Governance impact: observability stage is observation-only, does not block circulation.
