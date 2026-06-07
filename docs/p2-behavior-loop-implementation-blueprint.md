# Go Now P2 Implementation Blueprint

## Behavior Loop System — Exact Architecture Diff

> Exploration Date: 2026-05-20
> Phase: P2 — Behavior Loop Implementation
> Status: Implementation Blueprint (Ready for Change Proposal)

---

## Table of Contents

1. [Current State Assessment](#1-current-state-assessment)
2. [Backend Architecture Diff](#2-backend-architecture-diff)
3. [Frontend Architecture Diff](#3-frontend-architecture-diff)
4. [API Contract Summary](#4-api-contract-summary)
5. [Data Flow Diagrams](#5-data-flow-diagrams)
6. [Cold Start Strategy](#6-cold-start-strategy)
7. [Minimal Frontend Wiring Plan](#7-minimal-frontend-wiring-plan)
8. [Risk Mitigation](#8-risk-mitigation)
9. [Implementation Order](#9-implementation-order)

---

## 1. Current State Assessment

### 1.1 What Exists (Verified from Source)

**Backend (17 core files):**

| File | Key Structure | Line Reference |
|------|--------------|----------------|
| `sessions.py` | POST /analyze (sole endpoint) | Line 32-56 |
| `session.py` | `process_analyze_request()` (sole service function) | Line 21-77 |
| `pipeline_adapter.py` | `PipelineAdapter` class (bridges spec to DB) | Line 60 |
| `ai_pipeline.py` | `SpecBoundAIPipeline.execute()` (13-step pipeline) | Line 349-829 |
| `context.py` | `PipelineContext` (sole state carrier) | Line 68-134 |
| `recommendation.py` | `Recommendation` model (status lifecycle + timestamps) | Line 13 |
| `recommendation_item.py` | Has `emotion_match_score`, `scenario_fit_score` fields (hardcoded to 0.0) | Line 11 |
| `interaction_log.py` | Has `event_type` + `event_data` JSONB (ready to use) | Line 11 |
| `session_status.py` | CREATED / ANALYZING / REASONING / GENERATING / COMPLETED / FAILED | Line 6 |
| `recommendation_status.py` | GENERATED / DELIVERED / VIEWED / ACTED_ON / EXPIRED / FAILED | Line 6 |
| `pipeline_adapter.py` | `place_id=0`, `scores=0.0` (placeholders) | Line 255-259 |

**Frontend (11 source files):**

| File | Key Structure | Line Reference |
|------|--------------|----------------|
| `apiService.ts` | 1 function: `analyzeEmotion()` | Line 42-55 |
| `useAppStore.ts` | Flat store, no session_id, no history | Line 4-38 |
| `Home.tsx` | `handleStart()` discards session_id | Line 12-27 |
| `Result.tsx` | "现在就出发" button = decorative (no onClick) | Line 126-130 |
| `Result.tsx` | Heart / Share = decorative | Line 78-83 |
| `Layout.tsx` | Footer tabs = decorative | Line 30-38 |

### 1.2 What's Broken

```
- session_id discarded at Home.tsx:22 (never stored)
- Score fields hardcoded at pipeline_adapter.py:258-259
- No event emission from frontend
- No feedback ingestion endpoint
- No scoring computation
- Analysis page dead-ends on API error (Analysis.tsx:19-24)
```

---

## 2. Backend Architecture Diff

### 2.1 New Files to Create

```
backend/app/
├── services/
│   ├── event_service.py              (NEW — event ingestion logic)
│   ├── feedback_service.py           (NEW — feedback processing + aggregation)
│   └── scoring_service.py            (NEW — deterministic scoring function)
├── api/v1/
│   ├── events.py                     (NEW — POST /sessions/{id}/events)
│   └── feedback.py                   (NEW — POST /sessions/{id}/feedback, GET .../timeline)
├── models/
│   └── user/
│       └── user_behavior_summary.py  (NEW — behavior aggregation model)
├── repositories/
│   ├── interaction_log.py            (NEW — InteractionLog query methods)
│   └── user_behavior_summary.py      (NEW — behavior summary queries)
├── schemas/
│   ├── event.py                      (NEW — event ingestion schemas)
│   └── feedback.py                   (NEW — feedback submission schemas)
└── spec/core/
    └── feedback_taxonomy.yaml        (NEW — event type definitions + scoring weights)
```

### 2.2 Files to Modify

```
backend/app/
├── api/v1/
│   └── sessions.py                   (MODIFY — register new routers)
├── enums/
│   ├── session_status.py             (MODIFY — add ACTIVE, FEEDBACK_PENDING, CLOSED)
│   └── feedback_status.py            (MODIFY — add COMPLETED, EXPIRED)
├── models/
│   ├── recommendation/
│   │   └── recommendation.py         (MODIFY — add went_outcome, outcome_score, feedback_at)
│   └── emotion/
│       └── emotion_session.py        (MODIFY — add feedback_deadline_at)
├── repositories/
│   ├── emotion_session.py            (MODIFY — add list_pending_feedback query)
│   └── recommendation.py             (MODIFY — add update_lifecycle, query methods)
├── services/
│   └── session.py                    (MODIFY — wire event recording)
├── schemas/
│   └── session.py                    (MODIFY — add recommendation_item_id to response)
├── spec/runtime/
│   ├── ai_pipeline.py                (MODIFY — insert scoring step after archetype selection)
│   └── context.py                    (MODIFY — add scoring fields to PipelineContext)
└── services/
    └── pipeline_adapter.py           (MODIFY — compute real scores, wire scoring service)
```

### 2.3 Detailed Changes Per File

#### NEW: `app/api/v1/events.py`

```
Router: APIRouter(prefix="/sessions/{session_id}/events", tags=["events"])

POST / — event ingestion
  Request: EventIngestRequest
    event_type: str (required, validated against taxonomy)
    recommendation_item_id: str | None
    event_data: dict = {}

  Logic:
    1. Resolve session_id (str → int via public_id lookup)
    2. Validate event_type against feedback_taxonomy.yaml
    3. Call EventService.ingest_event(db, session_id, event_type, event_data)
    4. Return 202 Accepted { "acknowledged": true }

  Side effects (EventService handles):
    - recommendation_delivered → update Recommendation.delivered_at
    - recommendation_viewed   → update Recommendation.viewed_at + status=VIEWED
    - recommendation_tapped   → update Recommendation.acted_at + status=ACTED_ON
    - card_selected           → log to InteractionLog only
```

#### NEW: `app/api/v1/feedback.py`

```
Router: APIRouter(prefix="/sessions/{session_id}/feedback", tags=["feedback"])

POST / — feedback submission
  Request: FeedbackSubmitRequest
    recommendation_item_id: str
    went_out: bool
    satisfaction: int | None (1-5, required if went_out=True)
    what_actually_happened: str | None (max 500 chars)
    mood_after: str | None ("worse"|"same"|"better"|"much_better")
    duration_minutes: int | None

  Logic:
    1. Resolve session + recommendation
    2. Call FeedbackService.submit_feedback(db, ...)
    3. Return 201 Created

GET /timeline — event timeline for session
  Response: SessionTimelineResponse
    session_id: str
    events: list[EventRecord]
      type, at, data for each event
```

#### NEW: `app/services/event_service.py`

```
Class: EventService

Methods:
  ingest_event(db, session_id, user_id, event_type, event_data) → None
    1. Create InteractionLog entry (append-only)
    2. Switch on event_type for side effects:
       "recommendation_delivered" →
         rec = repo.get_by_session_id(session_id)
         rec.status = DELIVERED
         rec.delivered_at = now()

       "recommendation_viewed" →
         rec.status = VIEWED (if not already ACTED_ON)
         rec.viewed_at = now()

       "recommendation_tapped" →
         rec.status = ACTED_ON
         rec.acted_at = now()

       "card_selected" →
         log event_data only (which card, time since view)

       "feedback_submitted" →
         rec.feedback_status = COMPLETED
         rec.feedback_at = now()

    3. If session status is COMPLETED and first behavioral event:
       → session.status stays COMPLETED (not changed)
       → but event creates the behavioral trail

    4. Use existing structlog with trace_id binding

  get_timeline(db, session_id) → list[dict]
    Query InteractionLog WHERE session_id = X
    ORDER BY created_at ASC
    Return list of {type, at, data}
```

#### NEW: `app/services/feedback_service.py`

```
Class: FeedbackService

Methods:
  submit_feedback(db, session_id, user_id, recommendation_item_id,
                  went_out, satisfaction, mood_after, ...) → None
    1. Validate session exists, belongs to user
    2. Validate recommendation_item belongs to session's recommendation
    3. Create InteractionLog event (feedback_submitted)
    4. Update Recommendation.feedback_status = COMPLETED
    5. Update RecommendationItem:
       - went_outcome = went_out (new field)
       - outcome_score = compute_outcome_score(went_out, satisfaction)
       - satisfaction = satisfaction (new field)
    6. Update Recommendation.outcome_score (aggregate of item scores)
    7. Trigger async: update_user_behavior_summary(db, user_id, session_id)

  compute_outcome_score(went_out: bool, satisfaction: int | None) → float
    if not went_out: return 0.0
    if satisfaction is None: return 0.5 (went but unknown quality)
    return satisfaction / 5.0 (normalize 1-5 to 0.0-1.0)

  update_user_behavior_summary(db, user_id, session_id) → None
    1. Load session's emotion_analysis (primary_emotion, intensity)
    2. Load session's scenario (scenario_type)
    3. Load recommendation item's outcome
    4. Query/update UserBehaviorSummary:
       - Increment total_sessions, total_actions (if went_out), total_feedback
       - Update emotion_action_matrix:
         matrix[emotion][scenario].attempts += 1
         if went_out:
           matrix[emotion][scenario].successes += 1
         if satisfaction:
           matrix[emotion][scenario].avg_satisfaction = running_avg
       - Update preferred_times from session's time context
    5. If UserBehaviorSummary doesn't exist: create with defaults
```

#### NEW: `app/services/scoring_service.py`

```
Class: ScoringService

__init__(self, registry: SpecRegistry, behavior_summary: UserBehaviorSummary | None)
  - Stores spec registry for archetype data
  - Stores user's behavior summary (None for cold start)

Methods:
  score_candidates(candidates: list[dict], context: PipelineContext) → list[ScoredCandidate]

    For each candidate archetype:
      score = (
        w1 * emotion_match_score(cognitive_resolution, archetype)
      + w2 * scenario_fit_score(scenario_result, archetype, time_context)
      + w3 * historical_success_score(behavior_summary, emotion, scenario_type)
      + w4 * novelty_score(behavior_summary, archetype)
      + w5 * context_relevance_score(scenario_result)
      )

    Return sorted list with scores attached.

  emotion_match_score(cognitive, archetype) → float
    Reuse: map archetype.total_score (from space matching) → 0.0-1.0
    Existing: archetype.total_score is already computed in space matching
    Normalization: total_score / max_possible_score

  scenario_fit_score(scenario, archetype, time_context) → float
    Base: scenario.context_confidence (already computed)
    Boost: +0.1 if archetype tags match scenario_type
    Penalty: -0.1 if time_context is incompatible

  historical_success_score(summary, emotion, scenario) → float
    if summary is None or confidence < 0.1: return 0.0 (cold start)
    Look up emotion_action_matrix[emotion][scenario]
    if attempts < MIN_DATA_POINTS (10): return 0.0
    return successes / attempts * confidence_factor

  novelty_score(summary, archetype) → float
    if summary is None: return 0.5 (neutral)
    Check if archetype_id appears in recent history
    return 0.7 if unseen, 0.3 if recently seen

  context_relevance_score(scenario) → float
    Use scenario.scenario_context (time_of_day, weather)
    Return scenario.context_confidence

Constants (from feedback_taxonomy.yaml):
  WEIGHTS = {
    "emotion_match": 0.30,
    "scenario_fit": 0.25,
    "historical_success": 0.00,  # starts at 0, ramps up
    "novelty": 0.10,
    "context_relevance": 0.15,
    "diversity": 0.20,
  }
  MIN_DATA_POINTS = 10
  LEARNING_RAMP_START = 50   # feedbacks before historical_success > 0
  LEARNING_RAMP_FULL = 200   # feedbacks before historical_success at full weight
```

#### MODIFY: `app/spec/runtime/context.py`

```
Add to PipelineContext (after line 134):

  # P2: Scoring
  scored_candidates: list[dict] = field(default_factory=list)
  scoring_metadata: dict = field(default_factory=dict)
  rerank_applied: bool = False
  rerank_scores: dict = field(default_factory=dict)

Note: scored_candidates already exists in context.py line 130!
  It's currently used by ConstraintGate. We repurpose/extend it:
  - After constraint gate: contains filtered candidates
  - After scoring rerank: contains scored + reranked candidates
```

#### MODIFY: `app/spec/runtime/ai_pipeline.py`

```
Insert between Step 2.8 (Build Selection Trace, line 679-689)
and Step 3 (Expression Generation, line 691):

NEW Step 2.9: Scoring Rerank (Deterministic)

  After archetype selection produces top candidates:
  1. If scoring_service is provided:
     scored = scoring_service.score_candidates(
       candidates=context.space_matching.ranked_archetypes,
       context=context
     )
     context.scored_candidates = scored
     context.rerank_applied = True
     context.rerank_scores = {c.id: c.score for c in scored}
     # Re-select top-1 from reranked list
     top = scored[0] if scored else context.selected_candidates[0]
     context.selected_candidates = [top.id]
     context.selected_archetype_name = top.name
  2. Else: no-op (backward compatible)

Execute method signature add:
  scoring_service: ScoringService | None = None

  (at line 349, add parameter)
```

#### MODIFY: `app/services/pipeline_adapter.py`

```
In _persist_results (line 244-263):

  BEFORE (hardcoded):
    emotion_match_score=0.0,
    scenario_fit_score=0.0,
    confidence=0.0,

  AFTER (computed):
    # Get scores from pipeline context if available
    rerank_scores = context.rerank_scores or {}
    archetype_id = pipeline_result.selected_archetype_id or ""

    emotion_match_score=rerank_scores.get("emotion_match", 0.0),
    scenario_fit_score=rerank_scores.get("scenario_fit", 0.0),
    confidence=rerank_scores.get("total", 0.0),
    metadata_=rerank_scores,  # store full scoring breakdown

  Also: pass scoring_service to pipeline.execute()
```

#### MODIFY: `app/enums/session_status.py`

```
Add after FAILED (line 21):

  ACTIVE = "active"                    # recommendations delivered, awaiting action
  FEEDBACK_PENDING = "feedback_pending" # feedback window open (24h)
  CLOSED = "closed"                    # feedback received or expired

  Updated lifecycle:
  created → analyzing → reasoning → generating → completed
    → active → feedback_pending → closed
    → failed
```

#### MODIFY: `app/models/recommendation/recommendation.py`

```
Add fields (after line 82):

  outcome_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 0.0-1.0, computed from feedback

  went_outcome: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # True=went, False=didn't, None=unknown

  satisfaction: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 1-5 user-reported satisfaction

  feedback_at: Mapped[datetime | None] = mapped_column(
    DateTime(timezone=True), nullable=True)
    # when feedback was submitted

  mood_after: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # "worse"|"same"|"better"|"much_better"
```

#### MODIFY: `app/enums/feedback_status.py`

```
Add after GIVEN:
  COMPLETED = "completed"   # feedback fully processed
  EXPIRED = "expired"       # 24h window passed, no feedback
```

#### MODIFY: `app/repositories/recommendation.py`

```
Add methods:

  async def get_pending_feedback(self, user_id: int) -> list[Recommendation]:
    """Get recommendations awaiting feedback for user's next session."""
    SELECT * FROM recommendations
    WHERE user_id = ? AND feedback_status = 'pending'
    AND completed_at > now() - interval '24 hours'
    ORDER BY completed_at DESC
    LIMIT 1

  async def update_lifecycle(self, rec: Recommendation, **fields) -> Recommendation:
    """Update status/timestamps atomically."""
```

#### MODIFY: `app/repositories/emotion_session.py`

```
Add method:

  async def get_with_latest_recommendation(self, session_id: int) -> EmotionSession:
    """Load session with recommendation + items for feedback context."""
    (eager load recommendation + items + motivation_message)
```

#### MODIFY: `app/schemas/session.py`

```
Add to RecommendationItemResponse (line 30):
  recommendation_item_id: str = Field(description="Item public_id for feedback")
  emotion_match_score: float = Field(ge=0.0, le=1.0)
  scenario_fit_score: float = Field(ge=0.0, le=1.0)

Add to AnalyzeResponse (line 42):
  pending_feedback: PendingFeedbackContext | None = None

New schema:
  class PendingFeedbackContext(BaseModel):
    session_id: str
    recommendation_item_id: str
    title: str
    location_name: str
    completed_at: datetime
    hours_since: float
```

#### MODIFY: `app/services/session.py`

```
In process_analyze_request (line 21-77):

  After pipeline execution (line 66), before status=COMPLETED:
    1. Check if user has pending feedback from previous session
    2. If yes: attach to response as pending_feedback
    3. Record interaction_log event: recommendation_delivered
    4. Update Recommendation.status = DELIVERED, delivered_at = now()

  New logic:
    # Before returning response, check for pending feedback
    pending = await rec_repo.get_pending_feedback(user_id)
    if pending:
      latest = pending[0]
      response.pending_feedback = PendingFeedbackContext(...)

    # Record delivery event
    event_service.ingest_event(db, session.id, user_id,
      "recommendation_delivered", {"item_count": len(response.recommendations)})

    # Update recommendation lifecycle
    rec.status = RecommendationStatus.DELIVERED
    rec.delivered_at = datetime.now(UTC)
```

#### MODIFY: `app/main.py`

```
Register new routers:
  from app.api.v1 import events, feedback
  router.include_router(events.router)
  router.include_router(feedback.router)
```

---

## 3. Frontend Architecture Diff

### 3.1 New Files to Create

```
go_now_frontend/src/
├── services/
│   └── eventService.ts           (NEW — event emission functions)
├── hooks/
│   └── useEventEmitter.ts        (NEW — React hook for event tracking)
└── pages/
    └── FeedbackPrompt.tsx         (NEW — inline feedback at next session start)
```

### 3.2 Files to Modify

```
go_now_frontend/src/
├── services/
│   └── apiService.ts             (MODIFY — add feedback API functions)
├── store/
│   └── useAppStore.ts            (MODIFY — store session_id, recommendation_ids)
├── pages/
│   ├── Home.tsx                   (MODIFY — store session_id, check pending feedback)
│   └── Result.tsx                 (MODIFY — wire buttons, emit events)
└── App.tsx                        (MODIFY — no route changes needed)
```

### 3.3 Detailed Changes Per File

#### NEW: `src/services/eventService.ts`

```typescript
// Event emission service — fire-and-forget pattern
// Events are best-effort: failure should never block user flow

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

export async function emitEvent(
  sessionId: string,
  eventType: string,
  eventData: Record<string, unknown> = {},
  recommendationItemId?: string
): Promise<void> {
  try {
    await fetch(`${API_BASE}/sessions/${sessionId}/events`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        event_type: eventType,
        recommendation_item_id: recommendationItemId,
        event_data: eventData,
      }),
    });
  } catch {
    // Silent fail — events are observational, never blocking
  }
}

// Convenience wrappers:
export const trackDelivered = (sid: string) =>
  emitEvent(sid, 'recommendation_delivered');

export const trackViewed = (sid: string) =>
  emitEvent(sid, 'recommendation_viewed');

export const trackCardSelected = (sid: string, index: number, itemId: string) =>
  emitEvent(sid, 'card_selected', { card_index: index }, itemId);

export const trackTapped = (sid: string, itemId: string) =>
  emitEvent(sid, 'recommendation_tapped', {}, itemId);

export const trackSaved = (sid: string, itemId: string) =>
  emitEvent(sid, 'recommendation_saved', {}, itemId);
```

#### MODIFY: `src/store/useAppStore.ts`

```
Add to AppStore interface (line 4-19):

  // P2: Session identity (critical — currently missing)
  sessionId: string | null;
  setSessionId: (id: string) => void;

  // P2: Recommendation item IDs (for event tracking)
  recommendationItemIds: string[];
  setRecommendationItemIds: (ids: string[]) => void;

  // P2: Pending feedback from previous session
  pendingFeedback: PendingFeedbackContext | null;
  setPendingFeedback: (ctx: PendingFeedbackContext | null) => void;

  // P2: Current selected item (for event tracking)
  selectedItemId: string | null;
  setSelectedItemId: (id: string | null) => void;

New interface:
  interface PendingFeedbackContext {
    session_id: string;
    recommendation_item_id: string;
    title: string;
    location_name: string;
    completed_at: string;
    hours_since: number;
  }
```

#### MODIFY: `src/services/apiService.ts`

```
Add to AnalyzeResponse (line 34-40):
  pending_feedback?: PendingFeedbackContext;

Add to RecommendationItem (line 24-32):
  recommendation_item_id: string;
  emotion_match_score: number;
  scenario_fit_score: number;

Add new function:
  export async function submitFeedback(
    sessionId: string,
    payload: {
      recommendation_item_id: string;
      went_out: boolean;
      satisfaction?: number;
      mood_after?: string;
    }
  ): Promise<void>

  POST ${API_BASE}/sessions/${sessionId}/feedback
```

#### MODIFY: `src/pages/Home.tsx`

```
In handleStart (line 12-27):

  BEFORE:
    const response = await analyzeEmotion(userInput);
    setEmotionAnalysis(response.emotion_analysis);
    setRecommendations(response.recommendations);

  AFTER:
    const response = await analyzeEmotion(userInput);
    setSessionId(response.session_id);           // NEW: store session_id
    setEmotionAnalysis(response.emotion_analysis);
    setRecommendations(response.recommendations);
    setRecommendationItemIds(                     // NEW: store item IDs
      response.recommendations.map(r => r.recommendation_item_id)
    );

    // NEW: Check for pending feedback from previous session
    if (response.pending_feedback) {
      setPendingFeedback(response.pending_feedback);
    }
```

#### MODIFY: `src/pages/Result.tsx`

```
1. Wire "现在就出发" button (line 126-130):

  BEFORE:
    <button className="...">
      <Navigation /> 现在就出发 <ArrowRight />
    </button>

  AFTER:
    <button
      className="..."
      onClick={() => {
        const itemId = recommendationItemIds[selectedIndex];
        trackTapped(sessionId, itemId);
        // Show commitment confirmation (modal or inline)
      }}
    >
      <Navigation /> 现在就出发 <ArrowRight />
    </button>

2. Wire Heart button (line 78-80):
    onClick={() => {
      const itemId = recommendationItemIds[selectedIndex];
      trackSaved(sessionId, itemId);
    }}

3. Add view tracking on mount + card selection:
    useEffect(() => {
      trackViewed(sessionId);
    }, [sessionId]);

    // On card selection change:
    const handleSelect = (index: number) => {
      setSelectedIndex(index);
      setSelectedItemId(recommendationItemIds[index]);
      trackCardSelected(sessionId, index, recommendationItemIds[index]);
    };

4. Add delivery tracking on mount:
    useEffect(() => {
      if (sessionId) trackDelivered(sessionId);
    }, [sessionId]);
```

#### NEW: `src/hooks/useEventEmitter.ts`

```typescript
// Custom hook for lifecycle event tracking
// Attaches to component mount/unmount for passive events

import { useEffect, useRef } from 'react';
import { trackViewed } from '../services/eventService';

export function useViewTracking(sessionId: string | null) {
  const hasTracked = useRef(false);

  useEffect(() => {
    if (sessionId && !hasTracked.current) {
      // Delay view event by 2s to confirm user actually saw the result
      const timer = setTimeout(() => {
        trackViewed(sessionId);
        hasTracked.current = true;
      }, 2000);
      return () => clearTimeout(timer);
    }
  }, [sessionId]);
}
```

#### NEW: `src/pages/FeedbackPrompt.tsx`

```
Component shown at top of Home page when pendingFeedback exists.

Props: { feedback: PendingFeedbackContext, onSubmit: (went_out, satisfaction) => void }

Layout:
┌────────────────────────────────────────────┐
│  上次你去了{location_name}，感觉怎么样？     │
│                                            │
│  [😊 很不错]  [😐 一般]  [😒 没去]          │
│                                            │
└────────────────────────────────────────────┘

Behavior:
  "很不错" → onSubmit(true, 5)
  "一般"   → onSubmit(true, 3)
  "没去"   → onSubmit(false, undefined)

  After submission: dismiss banner, call submitFeedback API
```

---

## 4. API Contract Summary

### 4.1 New Endpoints

#### POST /api/v1/sessions/{session_id}/events

```
Request:
  event_type: str (required)
  recommendation_item_id: str (optional)
  event_data: dict (optional, default {})

Response: 202 Accepted
  { "acknowledged": true }

Side effects:
  - InteractionLog row created
  - Recommendation lifecycle updated (delivered_at, viewed_at, acted_at)
```

#### POST /api/v1/sessions/{session_id}/feedback

```
Request:
  recommendation_item_id: str (required)
  went_out: bool (required)
  satisfaction: int (optional, 1-5, required if went_out=true)
  what_actually_happened: str (optional, max 500)
  mood_after: str (optional, "worse"|"same"|"better"|"much_better")
  duration_minutes: int (optional)

Response: 201 Created
  { "feedback_id": str }
```

#### GET /api/v1/sessions/{session_id}/timeline

```
Response:
  session_id: str
  events: [
    { "type": str, "at": str (ISO8601), "data": dict }
  ]
```

### 4.2 Modified Endpoint

#### POST /api/v1/sessions/analyze (existing)

```
Response gains (backward compatible — new fields are additive):

  recommendations[].recommendation_item_id: str
  recommendations[].emotion_match_score: float
  recommendations[].scenario_fit_score: float
  pending_feedback: PendingFeedbackContext | null
```

---

## 5. Data Flow Diagrams

### 5.1 Happy Path — Full Loop

```
User                  Frontend              Backend                DB
 │                      │                    │                     │
 │ "好累啊"             │                    │                     │
 ├─────────────────────▶│ POST /analyze      │                     │
 │                      ├───────────────────▶│ EmotionSession      │
 │                      │                    │ created             │
 │                      │                    │ Pipeline            │
 │                      │                    │ execute (7 steps)   │
 │                      │                    │ + scoring rerank    │
 │                      │                    │ persist results     │
 │                      │                    │ InteractionLog:     │
 │                      │                    │ recommendation_     │
 │                      │                    │ delivered           │
 │                      │                    │ Rec.status=DELIVERED│
 │                      │◀───────────────────│                     │
 │                      │ session_id +       │                     │
 │                      │ item_ids stored    │                     │
 │                      │ pending_feedback   │                     │
 │  [Result page]       │                    │                     │
 │◀─────────────────────│                    │                     │
 │                      │                    │                     │
 │ (views for 3s)       │ POST /events       │                     │
 │                      │ recommendation_    │                     │
 │                      │ viewed             │                     │
 │                      ├───────────────────▶│ InteractionLog      │
 │                      │                    │ Rec.viewed_at set   │
 │                      │                    │                     │
 │ (taps heart)         │ POST /events       │                     │
 │                      │ recommendation_    │                     │
 │                      │ saved              │                     │
 │                      ├───────────────────▶│ InteractionLog      │
 │                      │                    │                     │
 │ (taps "出发")        │ POST /events       │                     │
 │                      │ recommendation_    │                     │
 │                      │ tapped             │                     │
 │                      ├───────────────────▶│ InteractionLog      │
 │                      │                    │ Rec.acted_at set    │
 │                      │                    │ Rec.status=ACTED_ON │
 │                      │                    │                     │
 │ ── days pass ──      │                    │                     │
 │                      │                    │                     │
 │ "想散心"             │ POST /analyze      │                     │
 │                      ├───────────────────▶│ New EmotionSession  │
 │                      │                    │ + pending_feedback  │
 │                      │                    │ from previous       │
 │                      │◀───────────────────│                     │
 │  [Home page shows    │                    │                     │
 │   feedback prompt]   │                    │                     │
 │                      │                    │                     │
 │ "还不错😊"           │ POST /feedback     │                     │
 │                      ├───────────────────▶│ InteractionLog      │
 │                      │                    │ Rec.feedback_status │
 │                      │                    │ =COMPLETED          │
 │                      │                    │ Rec.went_outcome=T  │
 │                      │                    │ Rec.satisfaction=5  │
 │                      │                    │ UserBehaviorSummary │
 │                      │                    │ updated             │
 │                      │                    │ emotion→action      │
 │                      │                    │ matrix updated      │
 │  [New recommendations│                    │                     │
 │   influenced by      │                    │                     │
 │   feedback history]  │                    │                     │
```

### 5.2 Scoring Pipeline Integration

```
Current Pipeline (ai_pipeline.py lines 349-829):

  Step 2.5  Constraint Gate     → filtered candidates
  Step 2.7  Top-1 Archetype     → selected_candidates[0]
  Step 2.8  Build Trace         → selection_trace
  Step 3    Expression (LLM)    → recommendation items

P2 Pipeline (insert Step 2.9):

  Step 2.5  Constraint Gate     → filtered candidates
  Step 2.7  Top-1 Archetype     → selected_candidates[0]
  Step 2.8  Build Trace         → selection_trace
  Step 2.9  Scoring Rerank ★NEW → reranked candidates (scored)
  Step 3    Expression (LLM)    → recommendation items for top-3

Step 2.9 Detail:
┌─────────────────────────────────────────────────────────┐
│  Input:                                                  │
│    context.space_matching.ranked_archetypes               │
│    context.cognitive_resolution                           │
│    context.scenario_result                                │
│    user_behavior_summary (if available)                   │
│                                                          │
│  Scoring:                                                │
│    for each archetype in ranked_archetypes:               │
│      score = weighted_sum(                               │
│        emotion_match,    # from space matching            │
│        scenario_fit,     # from scenario                  │
│        historical,       # from feedback                  │
│        novelty,          # from history                   │
│        context           # from time/weather              │
│      )                                                   │
│                                                          │
│  Output:                                                 │
│    context.scored_candidates = sorted                     │
│    context.selected_candidates[0] = top                   │
│    context.rerank_scores = {breakdown}                    │
│                                                          │
│  Backward compatible:                                    │
│    if no scoring_service → no-op                          │
│    if cold start → weights = [0.3,0.25,0,0.1,0.15,0.2]  │
│    (historical=0, system behaves identically to Gen 1)   │
└─────────────────────────────────────────────────────────┘
```

---

## 6. Cold Start Strategy

### Phase 1: Zero Data (Weeks 1-4)

```
scoring_service.historical_success = 0.0 (always)
scoring_service.novelty = 0.5 (always neutral)
scoring_service.emotion_match = from existing space matching
scoring_service.scenario_fit = from existing scenario confidence

Result: scoring is a thin reranking layer on top of existing Spec output.
        Identical behavior to current system (backward compatible).
```

### Phase 2: Bootstrap (Weeks 5-8, ~50-100 feedbacks)

```
historical_success > 0 for high-volume emotion x scenario pairs
Novelty boosts unseen recommendations

Result: system begins differentiating recommendations.
        "fatigue→rest" may score higher than "fatigue→nature"
        if data shows rest has 75% vs nature 67% success rate.
```

### Phase 3: Adaptive (Week 9+, ~200+ feedbacks)

```
Full weight distribution active
Per-user patterns visible in UserBehaviorSummary
Temporal patterns: weekday vs weekend, morning vs evening

Result: recommendations measurably improve for returning users.
```

---

## 7. Minimal Frontend Wiring Plan

### Week 1 — Store Session Identity (~30 min)

```
Files: useAppStore.ts, Home.tsx, apiService.ts

Changes:
1. Add sessionId, recommendationItemIds to store
2. In Home.tsx handleStart: store response.session_id
3. In apiService.ts: add recommendation_item_id to RecommendationItem type

Verify: session_id appears in browser DevTools (store state)
```

### Week 1 — Wire "现在就出发" Button (~1 hr)

```
Files: Result.tsx, eventService.ts (new)

Changes:
1. Create eventService.ts with emitEvent + convenience wrappers
2. Wire onClick on "现在就出发" → trackTapped()
3. Wire onClick on Heart → trackSaved()
4. Add useEffect for trackDelivered() on mount
5. Add trackViewed() after 2s delay

Verify: InteractionLog rows appear in DB when interacting with Result page
```

### Week 2 — Wire Feedback Prompt (~2 hr)

```
Files: FeedbackPrompt.tsx (new), Home.tsx, useAppStore.ts

Changes:
1. Add pendingFeedback to store
2. In Home.tsx: check response.pending_feedback, render FeedbackPrompt
3. FeedbackPrompt: three-button tap → submitFeedback() API call
4. On submit: dismiss, continue to normal flow

Verify: Second session shows feedback prompt from first session
```

### Week 2 — Backend Event + Feedback APIs (~4 hr)

```
Files: events.py, feedback.py (new), event_service.py,
       feedback_service.py (new), main.py, recommendation model

Changes:
1. Create event endpoints
2. Create feedback endpoints
3. Extend Recommendation model (outcome fields)
4. Register routers in main.py
5. Add repository query methods

Verify: Full loop testable via curl/Postman
```

---

## 8. Risk Mitigation

### Breaking Existing /analyze Endpoint

```
MITIGATION: All changes are additive to response schema.
            New fields have defaults. Existing fields unchanged.
            Frontend ignores new fields it doesn't use yet.
```

### Scoring Step Slows Pipeline

```
MITIGATION: Scoring is pure Python math (no I/O, no LLM call).
            Expected latency: <5ms. Pipeline already does 4+ rule-based
            steps in <1ms each.
```

### Frontend Event Spam

```
MITIGATION: eventService.ts has silent-fail pattern.
            No retries. No queue. Fire-and-forget.
            Backend InteractionLog is append-only (designed for high write volume).
```

### Session Status Transitions Break

```
MITIGATION: New statuses (ACTIVE, FEEDBACK_PENDING, CLOSED) are additive.
            Existing code only checks COMPLETED/FAILED.
            New statuses only set by EventService (new code path).
```

---

## 9. Implementation Order

### Phase A: Backend Foundation (no frontend changes needed)

```
A1. Extend enums (session_status, feedback_status) + Alembic migration
A2. Extend Recommendation model + Alembic migration
A3. Create event schemas (schemas/event.py, schemas/feedback.py)
A4. Create EventService (services/event_service.py)
A5. Create event endpoint (api/v1/events.py)
A6. Register router in main.py
A7. Test: curl POST /sessions/{id}/events works
```

### Phase B: Feedback Collection

```
B1. Create FeedbackService (services/feedback_service.py)
B2. Create feedback endpoint (api/v1/feedback.py)
B3. Create UserBehaviorSummary model + Alembic migration
B4. Create interaction_log repository
B5. Create user_behavior_summary repository
B6. Test: curl POST /sessions/{id}/feedback works
```

### Phase C: Scoring Service

```
C1. Create ScoringService (services/scoring_service.py)
C2. Create feedback_taxonomy.yaml
C3. Extend PipelineContext with scoring fields
C4. Insert scoring step in ai_pipeline.py (Step 2.9)
C5. Wire scoring into PipelineAdapter._persist_results
C6. Test: scoring values appear in RecommendationItem instead of 0.0
```

### Phase D: Frontend Wiring

```
D1. Extend useAppStore (session_id, item_ids, pending_feedback)
D2. Extend apiService types (item_id, scores, pending_feedback)
D3. Create eventService.ts
D4. Wire Home.tsx handleStart to store session_id
D5. Wire Result.tsx buttons (出发, heart, view tracking)
D6. Create FeedbackPrompt.tsx
D7. Wire Home.tsx to show FeedbackPrompt on pending_feedback
D8. Test: full loop works in browser
```

### Phase E: Feedback to Learning Integration

```
E1. Wire FeedbackService.update_user_behavior_summary
E2. Wire ScoringService to load UserBehaviorSummary
E3. Test: second session's scoring reflects first session's feedback
```

---

> This document is an implementation blueprint derived from a thorough codebase analysis.
> Every change is pinned to an exact file, line number, and integration point.
> Ready for conversion into an OpenSpec change proposal when implementation begins.
