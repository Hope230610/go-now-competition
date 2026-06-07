## Context

Go Now is a Spec-driven AI emotion recommendation system (FastAPI + PostgreSQL + Gemini). The pipeline (emotion → cognitive resolution → space matching → scenario → constraint gate → archetype selection → LLM expression → motivation) is complete and functional. However, the system has zero behavioral observability: `InteractionLog` model exists but receives no frontend events, `RecommendationItem` scores are hardcoded to `0.0`, and the frontend discards `session_id` from API responses. This blocks all product validation beyond technical functionality (Ignition L4).

P2 introduces behavioral instrumentation as an additive layer on top of the frozen Spec pipeline.

## Goals / Non-Goals

**Goals:**
- System can record when recommendations are delivered, viewed, and clicked
- System can collect user outcome feedback (went out / satisfaction)
- RecommendationItem scores become computed values instead of hardcoded zeros
- Emotion → scenario success rates are computable from feedback data
- Full behavioral loop: emotion → recommendation → action → feedback → improved next session

**Non-Goals:**
- ML/RL learning systems, bandit algorithms, embedding models
- User profiling, behavior clustering, time-series modeling
- Scoring weight learning or adaptive weight systems
- Expanding event taxonomy beyond 3 event types
- Increasing session state or recommendation lifecycle complexity
- UI redesign beyond feedback touchpoints

## Decisions

### D1: Event Ingestion via Existing InteractionLog

**Decision:** Use the existing `InteractionLog` model (append-only, `event_type` string + `event_data` JSONB) rather than creating a new events table.

**Rationale:** `InteractionLog` already has `session_id`, `user_id`, `trace_id`, `event_type`, `event_data`, `severity` fields and monthly partitioning support. The model is designed for high write volume. Creating a new table would duplicate infrastructure.

**Alternatives considered:**
- New `BehavioralEvent` table: Rejected — adds migration complexity with no benefit over existing model
- Redis/queue-based event streaming: Rejected — overkill for MVP; direct DB writes sufficient at current scale

### D2: Fire-and-Forget Event Emission

**Decision:** Frontend event calls use `try/catch` with silent failure. No retries, no queue, no local buffering.

**Rationale:** Events are observational, not transactional. A failed event write should never block or degrade the user experience. The `InteractionLog` is append-only — if a write fails, the user still got their recommendation.

**Alternatives considered:**
- Local event queue with batched flush: Rejected — adds complexity; single-event-per-call is sufficient at MVP scale
- Service worker background sync: Rejected — requires PWA infrastructure not yet in place

### D3: Feedback at Next Session, Not Inline

**Decision:** Feedback prompt appears at the start of the user's NEXT session, not immediately after the current one.

**Rationale:** Asking "did you go?" immediately after showing a recommendation is premature — the user hasn't acted yet. Delaying to the next session gives the user time to actually go out. This also avoids interrupting the current emotional flow.

**Alternatives considered:**
- Inline feedback on result page: Rejected — user hasn't had time to act; results in high "unknown" rate
- Push notification reminder: Rejected — requires notification infrastructure and permissions
- Timed in-app prompt: Rejected — requires background process; next-session is simpler and more reliable

### D4: Deterministic Scoring, Not Learned Weights

**Decision:** Scoring function uses fixed weights (`emotion_match: 0.30, scenario_fit: 0.25, history_boost: 0.00-0.10, novelty: 0.10, context: 0.15, diversity: 0.20`) with no weight learning.

**Rationale:** At MVP scale (<1000 sessions), any learned weights would be statistically meaningless and could degrade recommendations. Fixed weights from domain knowledge (Spec rules) are more reliable. The `history_boost` component is the only adaptive element — it starts at 0 and ramps to max 0.10 after 50+ feedbacks.

**Alternatives considered:**
- Bayesian weight updating: Rejected — premature optimization; insufficient data for meaningful updates
- Multi-armed bandit: Rejected — requires exploration that could harm user experience
- Per-user scoring: Rejected — cold start problem makes per-user signals unreliable

### D5: Single Success Metric

**Decision:** Success = `went_out == true AND satisfaction >= 4`. No composite scoring, no multi-tier success.

**Rationale:** A single binary success metric is easy to reason about, easy to aggregate, and sufficient for the scoring boost. Complexity in success definition adds cognitive overhead without proportional insight at MVP scale.

**Alternatives considered:**
- Weighted composite (went_out + satisfaction + mood_after): Rejected — too many degrees of freedom for small dataset
- Tiered success (partial/full/super): Rejected — adds complexity without actionable difference

### D6: Session Status Extension (Additive)

**Decision:** Add `ACTIVE`, `FEEDBACK_PENDING`, `CLOSED` to `SessionStatus` enum. Existing code only checks `COMPLETED`/`FAILED`, so new values don't break existing logic.

**Rationale:** The feedback loop needs lifecycle states beyond `COMPLETED`. Adding new enum values is additive — no existing code paths are affected.

**Alternatives considered:**
- Separate feedback lifecycle track: Rejected — adds complexity; embedding in session status is simpler
- No status extension: Rejected — can't track whether feedback was collected

## Risks / Trade-offs

**[R1] Cold start — no feedback data for scoring**
→ Mitigation: `history_boost` defaults to 0.0. Scoring falls back to existing pipeline behavior (emotion_match + scenario_fit only). System is never worse than Gen 1.

**[R2] Low feedback collection rate**
→ Mitigation: Non-intrusive one-tap at next session. Three options (很好/一般/没去). No free-text required. Target 15%+ collection rate.

**[R3] Event emission failure on frontend**
→ Mitigation: Silent fail pattern. Events are observational, not transactional. Backend `InteractionLog` is designed for high write volume and partial data is acceptable.

**[R4] Scoring regression — reranking worse than original**
→ Mitigation: Cold start means scoring = existing pipeline (backward compatible). Reranking only adds influence after 50+ feedbacks. Kill switch: remove scoring step from pipeline to revert.

**[R5] Session status transition breakage**
→ Mitigation: New statuses (`ACTIVE`, `FEEDBACK_PENDING`, `CLOSED`) are only set by new code paths (EventService). Existing code only checks `COMPLETED`/`FAILED`. No breakage.

**[R6] Pydantic schema backward compatibility**
→ Mitigation: All response schema changes are additive (new optional fields). Existing frontend ignores new fields. No breaking changes.

**[Trade-off] Fire-and-forget loses some events**
→ Accepted: At MVP scale, losing occasional events is acceptable. Data completeness is not critical for initial product validation.

**[Trade-off] Fixed scoring weights vs adaptive**
→ Accepted: Fixed weights are less optimal but more predictable. Adaptive weights become viable after 200+ feedbacks (P3 territory).
