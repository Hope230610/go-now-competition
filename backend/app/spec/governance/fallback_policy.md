# Fallback Policy

Four-level degradation strategy ensuring no uncaught AI failure reaches the frontend.

---

## Degradation Levels

### Level 1: LLM Execution (Primary)

Standard execution path. `GeminiClient` is called with the compiled prompt and the response is parsed as JSON.

**Used when:** Everything is healthy.

### Level 2: Schema Repair

`SchemaEnforcer` attempts to recover malformed LLM output before declaring failure.

Repair operations:
- **Markdown extraction** — extracts JSON from ` ```json ... ``` ` code blocks
- **Trailing comma repair** — removes trailing commas in JSON arrays/objects
- **Field filtering** — strips unknown fields, retains only schema-allowed fields
- **schema_version injection** — adds version field if missing

**Used when:** LLM returns parseable-but-malformed JSON.

### Level 3: Rule-Based Fallback

`FallbackManager` provides per-step deterministic fallbacks when LLM execution fails entirely.

| Step | Fallback Strategy | Data Source |
|------|-------------------|-------------|
| **Emotion Analysis** | Keyword matching | `_EMOTION_KEYWORDS` dict — 7 emotions with associated keyword lists |
| **Scenario Reasoning** | Map lookup + time rules | `_EMOTION_SCENARIO_MAP` dict + time-of-day heuristics |
| **Recommendation** | Default list | `_RECOMMENDATION_DEFAULTS` dict keyed by emotion |
| **Motivation** | Template string | `_RULE_BASED_MOTIVATION` dict keyed by emotion |

These fallbacks produce schema-valid, semantically reasonable output. They are not personalized but are always available.

**Used when:** LLM call fails (timeout, API error, empty response) or Level 2 repair fails.

### Level 4: Minimal Safe Response

`FallbackManager.get_minimal_response()` returns a complete default response covering all pipeline outputs.

**Used when:** All higher levels fail, or a critical error prevents step execution. This is the last resort before returning an error to the client.

---

## Additional Fallback Paths

### Behavior Audit Failure on Motivation

When `AIBehaviorController` flags the motivation message for manipulation or coercion:
- The violating motivation is discarded
- `AIBehaviorController.get_safe_default_motivation()` provides a neutral replacement
- The pipeline continues (does not fail)

### Coercion Detected

When motivation contains coercion patterns (per `MotivationValidator MOT-V02`):
- Message is replaced with safe default
- `behavior_audit` records the violation
- User receives a non-coercive motivation message

---

## Guarantee

**No uncaught AI failure reaches the frontend.**

Every possible exception path in `StepExecutor` falls back to rule-based output:
- LLM timeout -> Level 3
- LLM returns non-JSON -> Level 3
- JSON repair fails -> Level 3
- Schema validation fails after repair -> Level 3
- All steps fail -> Level 4
- Injection detected -> Pipeline short-circuits, Level 4 response

---

## Monitoring

Each step records a `fallback_used: bool` flag in `PipelineContext.fallback_used`. This enables:

- **Alerting:** Spike in fallback usage indicates LLM degradation
- **Analysis:** Track which steps fall back most often
- **Debugging:** Correlate fallback triggers with upstream failures

Fallback events are also logged via structlog with `pipeline.completed` event including `fallback_used_count`.
