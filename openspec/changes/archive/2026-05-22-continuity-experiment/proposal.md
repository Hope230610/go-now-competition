## Why

After implementing Continuity Injection MVP, we have no way to measure whether memory-driven tone shifts actually change user behavior. The system now injects a gentle recall snippet into the motivation prompt, but we lack empirical evidence that "feeling remembered" translates to measurable outcomes. We need a controlled experiment to validate the hypothesis that "users who feel remembered show higher action rates, engagement, and retention." Without this data, we cannot justify expanding the memory system or investing further in personalization.

## What Changes

- Add `ExperimentConfig` DB model: defines experiment name, variants, traffic allocation percentage, and active status
- Add `UserAssignment` DB model: records which variant a user is assigned to, with deterministic hash-based assignment (`hash(user_id) % 100`) for consistency across sessions
- Add `SessionExperimentCtx` JSONB column on `EmotionSession`: stores the active experiment variant for that session without a separate join table
- New experiment service: handles variant assignment, session context creation, and experiment config lookup
- Pipeline adapter modification: conditionally skips memory injection based on variant assignment (Control variant sees no memory, ToneShift variant gets the full recall)
- New InteractionLog event types: `result_page_viewed`, `scroll_back_detected`, `text_selection_detected` for frontend behavioral tracking
- Frontend instrumentation: scroll-back detection (user returns to previous recommendation cards), text selection tracking (user highlights text in recommendation output), result page timing (time spent on recommendation view)
- Alembic migration for `experiment_config`, `user_assignment` tables and `emotion_session.experiment_context` JSONB column

## Key Design Decisions

- **D1: Deterministic hash-based assignment** — `hash(user_id) % 100` ensures a user always lands in the same variant across sessions. No randomness at session time, no DB lookup needed for re-assignment. Traffic split is configurable per experiment via `ExperimentConfig.traffic_percentage`.
- **D2: Two variants only** — Control (no memory injection, system behaves exactly as pre-Continuity-Injection) and ToneShift (memory injected as implemented). Discovery Feed AmbientMemory is left unchanged and is not part of this experiment. Keep scope tight to isolate the single variable.
- **D3: Experiment context on EmotionSession via JSONB** — Stored as a new JSONB column rather than a separate join table. Rationale: experiment context is session-scoped, never queried independently, and the overhead of a join is not justified for data that is read once per session and written once at assignment time.
- **D4: Frontend behavioral proxies for "perceived memory"** — Scroll-back detection (user returns to earlier cards after seeing the motivation message), text selection (user highlights text in the recommendation, indicating engagement), and result page dwell time are used as indirect measures of whether the user felt the message was personally relevant. No intrusive surveys or explicit "did you feel remembered?" prompts — that would break the product's low-pressure philosophy.
- **D5: InteractionLog extended with experiment event types** — New event types are added to the existing InteractionLog system rather than creating a parallel tracking table. This keeps the event pipeline unified and avoids schema fragmentation.

## Capabilities

### New Capabilities
- `experiment-manager`: Core experiment infrastructure — config management, deterministic user assignment, session context propagation. Supports pause/resume and traffic adjustment without code changes.
- `behavioral-proxy-tracking`: Frontend instrumentation layer for scroll-back, text selection, and page dwell time events. Sends structured events to InteractionLog for downstream analysis.

### Modified Capabilities
- `continuity-recall`: The memory recall function now checks experiment context before injection. If the user's session variant is "control," recall is skipped entirely. No change to the recall logic itself — only a gate check at the pipeline adapter level.
- `interaction-logging`: Extended with three new event types for experiment behavioral signals. Schema and transport unchanged; only event type enum and payload structure are new.

## Impact

- **Code**: New files in `app/services/experiment/`, `app/models/experiment.py`, `app/schemas/experiment.py`; `pipeline_adapter.py` (conditional recall gate); `emotion.py` model (new JSONB column); frontend instrumentation hooks in result view components
- **APIs**: No new user-facing endpoints. Internal admin endpoints for experiment config management (P2 — not in initial scope).
- **Database**: 2 new tables (`experiment_config`, `user_assignment`), 1 new column (`emotion_session.experiment_context`). One Alembic migration.
- **Dependencies**: None — no new external packages
- **Prompt templates**: No changes — memory injection is gated before prompt rendering, not after
- **Governance**: New experiment governance doc needed for experiment lifecycle and ethics guidelines (no dark patterns, no indefinite experiments, mandatory sunset date)
- **Tests**: Unit tests for hash-based assignment consistency, variant gate logic in pipeline adapter, behavioral event schema validation. Integration tests for end-to-end experiment flow (assign -> session -> inject/skip -> log events).
