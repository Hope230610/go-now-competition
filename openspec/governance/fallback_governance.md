# Fallback Governance

> Authority: Derived from `OpenSpec/project.md` §3.3 (Deterministic Fallback), §8.2 (Safety Invariants)
> Document type: Degradation Strategy Control Surface
> Governs: `FallbackManager`, `SchemaEnforcer` (L2 repair), `AIBehaviorController` (safety fallback)
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the degradation chain that ensures no AI failure reaches the frontend. Every possible failure path must terminate in a valid, schema-compliant response.

---

## 1. Degradation Levels

### Level 1: LLM Execution (Primary)

**Trigger:** Normal healthy operation.
**Mechanism:** `GeminiClient` called with compiled prompt. Response parsed as JSON.

**Used when:** Everything is healthy.

### Level 2: Schema Repair

**Trigger:** LLM returns parseable-but-malformed JSON.
**Mechanism:** `SchemaEnforcer` applies repair operations:

| Repair | Operation | Failure |
|--------|-----------|---------|
| Markdown extraction | Extract JSON from ` ```json ``` ` blocks | Continue to next repair |
| Trailing comma removal | Strip trailing commas | Continue to next repair |
| Field filtering | Strip unknown fields, retain schema-allowed fields | Continue to next repair |
| `schema_version` injection | Add version field if missing | Always succeeds |

**Used when:** L1 succeeds but output is malformed.

### Level 3: Rule-Based Fallback

**Trigger:** LLM call fails entirely, or L2 repair fails.
**Mechanism:** `FallbackManager` returns deterministic, schema-valid output from rule tables.

| Step | Fallback Strategy | Data Source | Deterministic |
|------|-------------------|-------------|---------------|
| Emotion Analysis | Keyword matching | `_EMOTION_KEYWORDS` dict | Yes |
| Scenario Reasoning | Map lookup + time rules | `_EMOTION_SCENARIO_MAP` + clock | Yes |
| Recommendation | Default list | `_RECOMMENDATION_DEFAULTS` keyed by emotion | Yes |
| Motivation | Template string | `_RULE_BASED_MOTIVATION` keyed by emotion | Yes |

**Used when:** L1 fails (timeout, API error, empty response) or L2 fails.

### Level 4: Minimal Safe Response

**Trigger:** All higher levels fail, or critical error prevents step execution.
**Mechanism:** `FallbackManager.get_minimal_response()` returns a complete default response.

```json
{
  "emotion_analysis": {"primary_emotion": "neutral", "intensity": 5, "confidence": 0.3, ...},
  "scenario": {"scenario_type": "rest", ...},
  "recommendations": [{"title": "附近走走", "description": "如果你愿意的话", ...}],
  "motivation_message": "如果你愿意的话，出去走走也许不错。"
}
```

**Used when:** Last resort before returning error to client.

---

## 2. Fallback Trigger Conditions

| Condition | Level | Component |
|-----------|-------|-----------|
| LLM timeout | L3 | `StepExecutor` catches timeout |
| LLM returns non-JSON | L3 | `SchemaEnforcer` fails to parse |
| LLM returns empty string | L3 | `StepExecutor` detects empty |
| JSON repair fails (unrecoverable) | L3 | `SchemaEnforcer` returns failure |
| Pydantic validation fails after repair | L3 | `SchemaEnforcer` returns failure |
| All 4 steps fail | L4 | `SpecBoundAIPipeline` detects total failure |
| Injection BLOCKED | L4 | `InjectionDetector` short-circuits pipeline |
| Behavior audit critical violation | Per-step L3 | `AIBehaviorController` rejects output |
| Coercion detected in motivation | L3 (motivation only) | `MotivationValidator` MOT-V02 |

---

## 3. Fallback Invariants

| Invariant | Statement | Enforcement |
|-----------|-----------|-------------|
| FB-INV-01 | Every fallback output is schema-valid | Fallback outputs pass Pydantic validation |
| FB-INV-02 | Fallback outputs never contain manipulation/coercion | Fallback outputs are pre-audited, no LLM involvement |
| FB-INV-03 | Fallback activation is recorded | `fallback_used[step_name] = True` in `PipelineContext` |
| FB-INV-04 | Fallback never crashes | All fallback paths are wrapped in try/except |
| FB-INV-05 | L4 is always available | `get_minimal_response()` has zero external dependencies |
| FB-INV-06 | Safety fallback replaces, never removes | When safety rejects output, safe default is substituted, not omitted |

---

## 4. Behavior Audit Fallback

When `AIBehaviorController` rejects motivation output:

```
MOT-V02 (coercion) detected
  → Violating motivation discarded
  → AIBehaviorController.get_safe_default_motivation() called
  → Safe default inserted into PipelineContext
  → behavior_audit records violation
  → Pipeline continues (does NOT fail)
```

**Safe default:** "如果你愿意的话，出去走走也许不错。不急，随你心情。"

**MUST NOT:** A behavior audit failure cause the entire pipeline to fail. It must gracefully substitute.

---

## 5. Fallback Monitoring

| Metric | Source | Alert Threshold |
|--------|--------|----------------|
| Fallback rate per step | `fallback_used` counts in `PipelineContext` | > 10% in 1 hour |
| L3 activation rate | `FallbackManager` usage logs | > 5% in 1 hour |
| L4 activation rate | `FallbackManager.get_minimal_response()` calls | Any single activation |
| Behavior audit rejection rate | `BehaviorAuditResult.passed = False` counts | > 2% in 1 hour |

**MUST:** `fallback_used` flag is set for every step that activates fallback.

**MUST:** Structured log event `pipeline.completed` includes `fallback_used_count`.

---

## 6. Fallback Response Shape

Every fallback level produces output matching the same Pydantic schema as LLM output. The frontend cannot distinguish between L1 and L3/L4 output at the schema level.

| Level | Output Quality | User Experience |
|-------|---------------|-----------------|
| L1 | Full LLM expression | Personalized, warm |
| L2 | Full LLM expression (repaired) | Same as L1 |
| L3 | Rule-based defaults | Generic but valid, not personalized |
| L4 | Minimal neutral defaults | Basic, not personalized |

**MUST NOT:** Fallback output be empty, partial, or schema-invalid.

---

## 7. Must Not

| Prohibition | Rationale |
|-------------|-----------|
| MUST NOT return error to frontend when fallback can produce valid response | User always gets a response |
| MUST NOT skip fallback levels | Always try next level before giving up |
| MUST NOT log fallback as error when it's working correctly | L3 fallback is expected behavior, not an error |
| MUST NOT disable fallback for any step | Every step MUST have fallback coverage |
| MUST NOT let fallback output contain LLM artifacts | Fallback is purely deterministic |

---

## 8. Code-ification Status

| Component | Status |
|-----------|--------|
| `FallbackManager` (L3, L4) | Coded |
| `SchemaEnforcer` (L2) | Coded |
| `StepExecutor` fallback routing | Coded |
| `PipelineContext.fallback_used` tracking | Coded |
| Structured logging of fallback events | Coded |
| Fallback monitoring / alerting | **NOT coded** (P2) |
| Fallback rate metrics | **NOT coded** (P2) |

---

## 9. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial fallback governance specification |
