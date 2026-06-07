## Context

Go Now has built a comprehensive behavioral runtime: behavior aggregation, policy engine, intervention dial, scoring, preference extraction, outcome evaluation, and experiment infrastructure. However, no real users have been through enough sessions for any of this adaptive machinery to activate — the system requires 2+ feedbacks for state computation, 3+ events for preference signals, 10+ sessions for temporal profiles, and 10 data points per activity type for aggregation. The adaptive layer is over-built relative to actual usage. Meanwhile, the only feedback mechanism is a 3-button prompt that appears on the *next* session, creating a cold-start chicken-and-egg problem: the system needs repeated usage to learn but provides no retention incentive.

The immediate product need is not more learning sophistication — it is getting enough real usage to validate whether the product is useful at all.

## Goals / Non-Goals

**Goals:**
- Establish a same-session feedback loop so the system captures at least one reaction per session (eliminating the return-required dependency)
- Create a first-session experience that builds emotional trust without behavioral history
- Instrument a minimal retention funnel for visibility into where users drop off
- Design low-friction continuation hooks that prompt next-session return
- Validate whether users find the product emotionally useful within 2 weeks of real usage

**Non-Goals:**
- Building ML-driven personalization or autonomous optimization
- New governance layers or experiment dimensions
- Long-term memory or AI companion features
- Multi-day notification or push infrastructure (out of scope for MVP)
- Database schema changes (all new signals use existing tables)
- Changing the pipeline architecture or adding orchestration steps

## Decisions

### D1: Same-session reaction via existing RecommendationFeedback endpoint

**Decision**: Use the existing `POST /sessions/{id}/recommendations/{item_id}/feedback` endpoint (explicit feedback path) to capture in-card reactions (positive / neutral / negative). No new endpoint needed.

**Rationale**: The `RecommendationFeedbackService` already supports `like` (1.0), `dislike` (0.0), and `skip` (0.2). The frontend currently does not surface these buttons — only the `FeedbackPrompt` on next session exists. Adding reaction buttons to `Result.tsx` cards and calling the existing endpoint achieves same-session feedback with zero backend changes.

**Alternative considered**: Create a new dedicated "reaction" endpoint — rejected as unnecessary abstraction over an existing capability.

### D2: Cold-start policy as static override in PolicyRegistry

**Decision**: Add a `first_contact` policy to the `STATE_POLICY_RULES` registry that fires when `session_number <= 3` AND `behavior_state` is `None` (cold-start). This policy always selects `gentle_push` with empathy floor of 0.8 and 1 recommendation, regardless of probability.

**Rationale**: The policy engine already has a priority chain (experiment override > safety valve > rule-based > fallback). Cold-start detection is a new priority-0 override inserted before experiment override, using existing infrastructure. No new service or adaptive logic needed.

**Alternative considered**: Modify the `resistant` state behavior for cold-start users — rejected because it conflates two distinct states and makes trajectory computation confusing.

### D3: Continuation prompt as a schema extension to AnalyzeResponse

**Decision**: Add a `continuation_prompt: Optional[str]` field to `AnalyzeResponse`. The backend populates this based on emotional trajectory: if valence improved during the session, prompt with "明天再来告诉我你去了哪里"; if valence stayed low, prompt with "随时回来，我都在这里". For cold-start users, always show "这是你的第一步，随时回来".

**Rationale**: The frontend already renders fields from `AnalyzeResponse`. Adding one optional field is the lowest-friction way to introduce next-session hooks without any new API endpoints or WebSocket infrastructure.

**Alternative considered**: Push notifications — rejected as out of scope for MVP; requires infrastructure we don't have (APNs/FCM tokens, notification service).

### D4: Retention funnel via existing UserBehaviorEvent with new event types

**Decision**: Add three new event types to the `UserBehaviorEvent` whitelist: `session_started`, `feedback_tapped`, `return_session`. These map to existing `BehaviorEventService.record_event()` calls at strategic points in the session lifecycle. Funnel visibility is achieved via a read-only admin query endpoint that aggregates these events by user.

**Rationale**: The event infrastructure is already built and non-blocking. Adding event types is a one-line whitelist expansion. The funnel endpoint is a simple GROUP BY query, not a new service.

**Alternative considered**: Build a real-time funnel dashboard — rejected as over-engineering for validation phase; a query endpoint with manual review suffices.

### D5: Feedback on Result page, not as separate component

**Decision**: Place reaction buttons (heart / meh / dismiss) directly on each recommendation card in `Result.tsx`, below the existing "Go Now" button. One tap = one reaction. No modal, no confirmation, no navigation.

**Rationale**: The single most critical metric is feedback completion rate. Every extra tap or screen transition loses users. In-card buttons minimize friction to the theoretical minimum: one tap on a visible element. The existing `trackClicked()` pattern provides the event dispatch model.

**Alternative considered**: Post-session feedback modal — rejected because it adds a step and many users would dismiss.

## Risks / Trade-offs

- **[Risk] Reaction bias**: Users may tap "like" reflexively without genuine sentiment → **Mitigation**: Weight explicit reactions at 0.8x in aggregation (vs 1.0x for next-session feedback which requires more commitment); combine with dwell time for signal quality.

- **[Risk] Cold-start policy may be too empathetic**: Always selecting `gentle_push` for first 3 sessions could leave users with no actionable recommendations → **Mitigation**: `gentle_push` still delivers 1 recommendation; empathy floor is 0.8 not 1.0; policy degrades to normal after session 3.

- **[Risk] Continuation prompt may feel pushy**: If the prompt language is too aggressive, it could damage emotional trust → **Mitigation**: Prompt is generated server-side with the same "warm, restrained, non-preachy" tone requirements as motivation messages; A/B testing deferred to post-validation.

- **[Risk] Funnel events may over-count**: Users opening the app but not submitting input would fire `session_started` but not complete the loop → **Mitigation**: `session_started` fires only after successful pipeline completion (not app open); `feedback_tapped` is only on recommendation cards; `return_session` is a new device_id seen on a second session within 7 days.

- **[Trade-off] No push notifications**: Without push, the return loop depends entirely on user motivation. This is intentional — it validates organic retention before investing in re-engagement infrastructure.
