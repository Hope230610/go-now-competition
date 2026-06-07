## Context

Go Now has a stable P1 backend: 14-step AI Pipeline, Emotion Taxonomy, Behavior Control Layer, and 602 passing tests. The system generates emotion-aware recommendations but operates without user feedback loops — `ScoringService.history_boost` stays at 0.0 because no structured feedback data flows into it. `PlaceEmotion` links places to emotions with weights, but lacks contextual attributes (atmosphere, crowd level). `UserBehaviorState` tracks aggregate behavioral state, but there's no per-event granularity.

Key existing integration points:
- `ScoringService` accepts `success_rate` and `place_type_success` at construction — already designed for feedback enrichment
- `FeedbackService` writes session-level feedback to `InteractionLog` and `Recommendation` — but not per-item
- `PlaceEmotion` has `emotion_label`, `scenario_type`, `weight` — needs contextual enrichment
- `UserBehaviorState` is the aggregate state — needs atomic event sources
- `PipelineContext` is the unified state carrier — P2 data feeds through it at scoring time

## Goals / Non-Goals

**Goals:**
- Enable per-item recommendation feedback (explicit + implicit) that feeds into scoring success rates
- Log atomic user behavior events (visit, save, unsave, click-through, dwell) with device identity
- Enrich PlaceEmotion with contextual attributes for better emotion-location matching
- Maintain zero regression — all 602 existing tests pass, no pipeline step changes
- Keep the architecture frozen per phase policy — only additive changes

**Non-Goals:**
- Real-time personalization or preference learning (P3)
- Machine learning model training on feedback data
- Changing any existing pipeline step logic
- Adding new external dependencies
- Frontend changes beyond API contract
- Modifying the Behavior Control Layer (probability_estimator, policy_engine, intervention_dial)

## Decisions

### Decision 1: New tables, no modifications to existing tables' core columns

**Choice:** Create `user_behavior_events` and `recommendation_feedback` as new tables. Extend `place_emotions` with a single JSONB `contextual_attrs` column only.

**Alternatives considered:**
- Embedding behavior events in `InteractionLog` — rejected because `InteractionLog` is session-scoped and append-only for audit; behavior events need user-scoped queries and indexing
- Extending `Recommendation` with per-item feedback columns — rejected because `Recommendation` is session-level; feedback is per-item

**Rationale:** New tables avoid touching stable models. The single JSONB column on `place_emotions` is the minimum schema change for contextual attributes — structured enough for querying but flexible enough for iteration.

### Decision 2: Feedback → Scoring via repository aggregation, not real-time triggers

**Choice:** `ScoringService` receives pre-computed `success_rate` and `place_type_success` dicts via `PipelineAdapter`, which queries aggregated feedback stats at pipeline execution time. No event-driven triggers.

**Alternatives considered:**
- Celery/async task to recompute scores on feedback — rejected: adds infrastructure dependency, not justified for P2 scale
- Materialized view refreshed on feedback — rejected: PostgreSQL materialized views require manual refresh; adds operational complexity

**Rationale:** The existing `ScoringService.__init__` already accepts `success_rate` and `place_type_success`. We simply compute these from aggregated `recommendation_feedback` rows in `PipelineAdapter` before calling scoring. No new patterns, no new dependencies.

### Decision 3: Implicit feedback via dedicated endpoint, not client-side tracking

**Choice:** Frontend calls `POST /sessions/{id}/recommendations/{item_id}/implicit` with event type (click, dwell, skip) and metadata. Server records timestamps.

**Alternatives considered:**
- Client-side event batching with periodic sync — rejected: adds complexity, offline sync issues
- Server-side heuristics from session patterns — rejected: too noisy, can't distinguish click-through from display

**Rationale:** Explicit server calls give reliable, timestamped implicit signals without client-side state management. The frontend already calls APIs per-interaction; this fits the existing pattern.

### Decision 4: Contextual attributes as JSONB, not new columns

**Choice:** `place_emotions.contextual_attrs` is a JSONB column with a Pydantic-validated schema: `{atmosphere: "quiet"|"lively"|"serene", crowd_level: "empty"|"low"|"moderate"|"busy", setting: "indoor"|"outdoor"|"semi-outdoor", noise_level: "silent"|"low"|"moderate"|"loud"}`.

**Alternatives considered:**
- Separate `place_context` table with FK — rejected: over-normalized for 4 attributes, adds JOIN cost
- Individual columns on `place_emotions` — rejected: 4 new columns for uncertain attribute set; JSONB allows iteration without migration

**Rationale:** JSONB with Pydantic validation gives flexibility without schema rigidity. Query filtering via PostgreSQL JSONB operators is sufficient for P2 scale.

### Decision 5: Behavior events are fire-and-forget, non-blocking

**Choice:** `POST /sessions/{id}/behaviors` writes are async-acknowledged (202 Accepted). If the write fails, it's logged but doesn't block the user's session.

**Alternatives considered:**
- Synchronous 201 Created — rejected: adds latency to user interactions
- Queue-based (Redis/Kafka) — rejected: adds infrastructure not justified for P2

**Rationale:** Behavior events are observational, not transactional. A lost event is acceptable; a blocked user interaction is not. 202 with best-effort write aligns with the "no new dependencies" constraint.

## Risks / Trade-offs

| Risk | Mitigation |
|------|------------|
| Feedback aggregation query cost grows with volume | Index on `(recommendation_item_id, feedback_type, created_at)`; aggregate only last 90 days; cap at 1000 rows per aggregation |
| JSONB contextual_attrs become unstructured over time | Pydantic validation at API layer; YAML-defined allowed values in spec; periodic audit query for unknown values |
| Implicit feedback is noisy (accidental clicks) | Require minimum dwell time threshold (3s) for dwell events; weight implicit at 0.3x vs explicit at 1.0x in success rate computation |
| New tables increase migration complexity | Single Alembic migration (013) with all three changes; rollback script included |
| 202 Accepted for behavior events means data loss possible | Structured logging on failure; retry at next session if event wasn't persisted (idempotency key: event_id) |
