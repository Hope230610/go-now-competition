## Context

Go Now's Continuity Injection MVP is fully implemented. The system injects a memory snippet into the motivation prompt based on the user's last successful outing, shifting the AI's tone to feel like "an old friend." However, we have zero empirical evidence that this actually changes user behavior. The entire feature was built on the assumption that "being remembered" increases trust and action — now we need to validate that assumption with data.

Current state:
- Memory injection works via `pipeline_adapter.py` → `state_loader.py` → prompt compiler
- `InteractionLog` captures events but has no experiment-awareness
- No A/B testing infrastructure exists
- Frontend tracks 3 event types: delivered, clicked, saved
- The Discovery Feed's `AmbientMemory` is a separate surface (rule-generated narrative) and is NOT part of this experiment

## Goals / Non-Goals

**Goals:**
- Validate whether tone-shifted motivation messages increase action rate, engagement score, and continuity response rate
- Build a minimal, reusable experiment infrastructure (config → assignment → gating → logging)
- Instrument frontend for behavioral proxy signals (scroll-back, text selection, dwell time) without breaking the low-pressure product philosophy
- Generate data to decide: expand memory system (Place Affinity, long-term memory) or iterate on the prompt

**Non-Goals:**
- Multi-variant experiments (only Control vs ToneShift in v1)
- Discovery Feed AmbientMemory is NOT gated — it stays visible for all users
- No user-facing experiment admin UI
- No statistical significance calculator in the app — analysis happens offline
- No feature flag system beyond this single experiment
- No personalization or adaptive allocation

## Decisions

### D1: Deterministic Hash-Based Assignment

**Decision:** `hash(user_id) % 100` → split evenly across variants.

**Why:** A user must see consistent behavior across sessions. Random assignment at session time would cause the same user to see memory sometimes and not other times — breaking the "feeling remembered" hypothesis entirely. Deterministic hashing means one DB lookup at first encounter, then O(1) for all subsequent sessions.

**Alternatives considered:**
- Random per-session: rejected — inconsistent experience breaks the hypothesis
- Redis-based assignment: rejected — overkill for MVP, adds infrastructure dependency
- File-based config: rejected — can't track per-user assignments

### D2: Two Variants, Single Variable

**Decision:** Control (no memory) and ToneShift (full memory injection). Discovery Feed AmbientMemory is unchanged.

**Why:** Scientific rigor. If we test memory injection AND visible reminders simultaneously, we can't attribute effects to either one. The Discovery Feed's `AmbientMemory` is a separate feature with its own behavior — gating it would conflate two mechanisms. Keep the experiment focused on the single variable: tone shift in the motivation message.

**Alternatives considered:**
- 4-group design (Control, SilentMemory, VisibleReminder, FullMemory): rejected for v1 — requires 4x sample size, and we don't have enough users yet. Can revisit in v2.

### D3: Experiment Context as JSONB on EmotionSession

**Decision:** Add `experiment_context` JSONB column to `emotion_sessions` rather than a separate join table.

**Why:** Experiment context is session-scoped, written once, read once. A join table would add query complexity for zero benefit. JSONB gives us flexibility to add fields later (e.g., `memory_surface`, `prompt_version`) without migrations.

**Alternatives considered:**
- Separate `session_experiment_ctx` table: rejected — unnecessary join for write-once-read-once data
- Store only in InteractionLog: rejected — need fast read at pipeline time, not log scan

### D4: Behavioral Proxies for "Perceived Memory"

**Decision:** Measure scroll-back, text selection, and page dwell time as indirect signals. No surveys.

**Why:** Go Now's product philosophy is "low pressure." Asking "did you feel remembered?" would break immersion and introduce demand characteristics. Behavioral proxies are zero-intrusion and capture organic engagement signals.

**Signals:**
- **Scroll-back**: User scrolls up after seeing the motivation card → suggests re-reading
- **Text selection**: User highlights text in recommendation → suggests deep engagement
- **Page dwell time**: Time from result page mount to first click → suggests processing time

**Alternatives considered:**
- Post-session survey: rejected — intrusive, low response rate, demand characteristics
- LLM analysis of follow-up input: considered for v2 — expensive, needs multiple sessions of data
- Eye tracking: not feasible on mobile web

### D5: Extend InteractionLog, Not New Table

**Decision:** Add 3 new event types to the existing `InteractionLog` system.

**Why:** The event pipeline is already established. Creating a parallel tracking table would fragment the data model and require separate query infrastructure. InteractionLog's JSONB `event_data` field already supports flexible payloads.

**New event types:**
- `result_page_viewed` — page mount with timestamp
- `scroll_back_detected` — user scrolled up past motivation card
- `text_selection_detected` — user selected text in recommendation

### D6: Experiment Gating at Pipeline Adapter Level

**Decision:** Gate memory injection in `pipeline_adapter.py` before prompt compilation, not in the prompt template.

**Why:** Gating at the adapter means the prompt compiler, state loader, and AI pipeline don't need experiment awareness. The memory snippet is simply empty for Control group — the system behaves exactly as if Continuity Injection was never implemented. Clean separation of concerns.

## Risks / Trade-offs

**[Risk] Small sample size** → Mitigation: 4-week collection window, minimum 5 sessions per user before inclusion. If we can't reach statistical significance, fall back to qualitative analysis (manual review of continuity_response events).

**[Risk] Selection bias** → Mitigation: Hash-based assignment is deterministic and uniform. All users who trigger the pipeline get assigned — no opt-in bias.

**[Risk] Experiment context lost on pipeline failure** → Mitigation: experiment_context is set on the session BEFORE memory recall. If pipeline fails, the context is still persisted for audit.

**[Risk] Frontend instrumentation adds complexity** → Mitigation: All tracking is fire-and-forget via existing `emitEvent()`. No new API endpoints needed. Failures are silently caught.

**[Risk] Discovery Feed AmbientMemory conflates results** → Mitigation: Acknowledged and accepted. AmbientMemory is visible to ALL users. We're only measuring the motivation message tone shift. Document this as a known confound in the analysis.

## Migration Plan

1. Alembic migration: create `experiment_configs`, `user_assignments` tables, add `experiment_context` column to `emotion_sessions`
2. Seed the initial experiment config via a management script or direct DB insert
3. Deploy backend changes (models, service, pipeline adapter gating)
4. Deploy frontend changes (tracking hooks)
5. Monitor for 4 weeks
6. Analysis and decision

Rollback: Deactivate experiment via `is_active = false`. System reverts to default behavior (memory always injected). No data loss.

## Open Questions

- Should we add a `/api/v1/admin/experiment` endpoint for managing experiment config, or is direct DB manipulation sufficient for v1?
- How do we handle users who have never had a "went_out" session? They'll be in the experiment but the memory snippet is always empty anyway — this is a valid control, but we should document it.
- The `result_page_viewed` event needs the frontend to send a timestamp. Should this be server-received or server-generated? (Recommendation: server-received from client, since the client knows when the page mounted.)
