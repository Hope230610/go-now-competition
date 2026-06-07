## Context

Go Now's AI pipeline is stateless across sessions. The `{{behavioral_context}}` variable in the motivation prompt already carries aggregate statistics (momentum, success rate, patterns) from `UserBehaviorState`. However, it never references concrete past experiences — no "last time you went to the park," no "you seemed to feel better after that walk."

The data needed for memory recall already exists in the database:
- `Recommendation.went_outcome` + `mood_after` = outing success signal
- `EmotionSnapshot.raw_input` + `EmotionAnalysis.primary_emotion` = emotional context
- `RecommendationItem.metadata_` = place/activity details
- `Recommendation.feedback_at` = temporal anchor

The prompt infrastructure already accepts `{{behavioral_context}}` and the prompt instructs the LLM to "自然地融入鼓励语中（不要直接提及数据）". The only gap is: the data flowing through that channel lacks concrete memory references.

## Goals / Non-Goals

**Goals:**
- Enrich `behavioral_context` with one optional memory snippet from the most recent successful outing
- Define "successful outing" with a safety-first filter (no negative recall)
- Maintain zero impact on recommendation prompt (stateless anchor preserved)
- Handle cold start gracefully (no outings = no memory = graceful fallback)
- Keep implementation surface minimal: ~50 lines, 0 migrations, 0 new files

**Non-Goals:**
- Cross-session learning or preference adaptation
- Vector-based semantic memory or embedding infrastructure
- Memory-informed recommendation logic (recommendation stays stateless)
- Multi-memory recall or emotional trajectory display
- User-facing memory controls or deletion UI
- Emotional inertia detection or avoidance pattern recognition

## Decisions

### D1: Memory is string-appended, not structured

**Decision:** `build_memory_context()` returns an optional string. `format_behavioral_context_for_prompt()` accepts this string as a parameter and concatenates it to the statistics output. The memory snippet is NEVER stored as a key in `context.behavioral_context` dict.

**Why:** The existing formatter returns a flat string. The prompt compiler renders `{{behavioral_context}}` as a single string block. If memory were a dict key, the formatter would need to know about it, and the LLM would receive structured data instead of a natural language block. String-append ensures the LLM always sees a flat, readable text block.

**Alternatives considered:**
- Add `memory_snippet` key to `behavioral_context` dict: Rejected — formatter reads specific hardcoded keys (current_state, momentum_direction, etc.), adding a new key requires modifying the formatter's key-reading logic AND risks the key being ignored if formatter doesn't know about it
- Separate `{{memory_context}}` variable: Rejected — changes prompt contract, requires prompt template update

### D2: Query approach — single most recent qualifying outing

**Decision:** Query the single most recent `Recommendation` where `went_outcome=True AND mood_after NOT IN ('worse', None)`, ordered by `feedback_at DESC`, limited to 14-day lookback.

**Why:** Single memory avoids over-personalization. Recency bias ensures relevance. 14-day window prevents stale recall ("remember that time 3 months ago...").

**Alternatives considered:**
- Last N outings: Rejected — multiple memories feel like surveillance
- Emotion-matched recall (same emotion as current): Rejected — adds complexity, risk of reinforcing negative patterns
- All-time best outing: Rejected — stale memories feel inauthentic

### D3: Success filter uses mood_after, not satisfaction

**Decision:** Filter on `mood_after NOT IN ('worse', None)` with fallback to `went_outcome=True AND mood_after IS NULL`. Do NOT use `satisfaction` for recall filtering.

**Why:** `mood_after` directly measures emotional trajectory (the product's core concern). `satisfaction` is sparser, noisier, and less emotionally meaningful. The `None` case (no mood feedback) is excluded from recall to avoid ambiguity.

**Alternatives considered:**
- `satisfaction >= 4`: Rejected — too sparse for MVP, many users don't rate
- Hybrid scoring (weighted mood + satisfaction): Rejected — premature optimization for MVP
- `went_outcome=True` only: Rejected — going out doesn't mean it was positive

### D4: Memory formatting is rule-based, not LLM-generated

**Decision:** The memory snippet is assembled from structured data fields using a template function. No LLM call for memory generation.

**Why:** Deterministic, auditable, zero additional latency. LLM-generated memory would add cost, latency, and unpredictability to an already 4-step pipeline.

**Template:**
```python
def format_memory_snippet(time_delta, emotion, activity, outcome):
    return (
        f"[Memory]\n"
        f"{time_delta}, when you felt {emotion}, "
        f"you went for {activity}. "
        f"You {outcome} afterward."
    )
```

### D5: Safety boundary — absence over distortion

**Decision:** If no qualifying outing exists, inject a neutral continuity phrase instead of nothing. The `behavioral_context` retains statistics + neutral presence anchor. Never fabricate, reframe, or soften negative memories.

**Why:** A user who had a bad experience and sees the system ignore it feels normal. A user who had a bad experience and sees the system reframe it feels manipulated. However, a user who goes from "system remembers me" to "system is blank" perceives personality discontinuity. The neutral phrase ("最近几天你主要在处理日常状态。") maintains system presence without personalization.

**Alternatives considered:**
- Inject nothing on cold start: Rejected — creates personality gap between sessions with/without memory
- Generate synthetic memory: Rejected — fabrication breaks trust

### D6: Priority rule — memory for tone, statistics for intensity

**Decision:** When both memory and statistics are present in `behavioral_context`, the prompt instruction SHALL direct the LLM: memory governs narrative tone (what to say), statistics govern emotional intensity (how strongly to say it).

**Why:** Without this rule, the LLM may over-index on the positive memory ("you felt better!") and ignore the negative statistics ("struggling, 30% success rate"), creating hallucinated optimism. The priority rule acts as a personality stabilizer.

**Alternatives considered:**
- Let LLM decide priority: Rejected — inconsistent across sessions, risk of emotional drift
- Remove one source (memory or stats): Rejected — both provide value, removing one reduces context quality

### D7: Cold-start neutral continuity phrase

**Decision:** When no memory snippet exists, `format_behavioral_context_for_prompt()` appends: "最近几天你主要在处理日常状态。" This is a fixed, non-personalized string identical for all cold-start users.

**Why:** Prevents the "warm/cold" personality oscillation where sessions with memory feel alive and sessions without feel mechanical. The phrase is deliberately bland — no emotion, no inference, no judgment. It's a presence anchor, not a memory.

**Alternatives considered:**
- No phrase (empty): Rejected — personality discontinuity risk
- Emotionally warm phrase ("hope you're doing well"): Rejected — feels fake without data backing it
- Statistics-only (no phrase): Rejected — statistics alone feel clinical

## Risks / Trade-offs

- **Sparse recall data** → Most new users will have no memory block. System degrades to current behavior (statistics-only context). This is acceptable for MVP — validates the concept before investing in data capture improvements.
- **LLM may ignore memory block** → The 60-char motivation limit constrains how much context the LLM can use. If memory is ignored, system behaves identically to today. No regression.
- **LLM may over-index on memory** → Risk: motivation focuses on past instead of current emotion. Mitigation: prompt instruction to treat current emotion as primary, memory as optional context.
- **Memory feels generic** → Template-based formatting may produce stiff sentences. Mitigation: keep template short (1 sentence), rely on LLM to naturally weave it into the 60-char message.

## Migration Plan

No migration required. All data fields exist. Deployment is a code-only change.

Rollback: Revert the enrichment function. System falls back to statistics-only behavioral_context (current behavior).

## Open Questions

- Should the frontend display a subtle "remembered" indicator when memory is active? (P2, not MVP)
- Should we track memory injection rate in observability logs for product validation? (Low effort, likely yes)
- What is the actual feedback submission rate? If <20%, we may need to invest in lightweight feedback flows before memory has enough data to be useful.
