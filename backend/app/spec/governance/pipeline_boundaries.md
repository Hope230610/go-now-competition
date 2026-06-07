# Pipeline Boundaries

Defines the execution pipeline, step semantics, integration boundaries, and dependency direction for the Go Now AI system.

---

## Pipeline Steps

The pipeline executes 4 steps sequentially. Each step is a self-contained unit with its own prompt, validation, and fallback.

### Step 1: Emotion Analysis

- **Input:** User text (sanitized)
- **Execution:** LLM call via GeminiClient, or keyword-based fallback
- **Output:** Structured emotion with primary/secondary labels, intensity (1-10), confidence
- **Fallback:** Keyword matching against the 7-emotion taxonomy

### Step 2: Scenario Reasoning

- **Input:** Emotion analysis result + time context
- **Execution:** Rule engine (primary), or map-based fallback
- **Output:** Scenario type, strategy, matched rules, confidence
- **Fallback:** Direct mapping from emotion to scenario via `_EMOTION_SCENARIO_MAP`

### Step 3: Recommendation Generation

- **Input:** Emotion analysis + scenario result
- **Execution:** LLM call, or defaults-based fallback
- **Output:** 1-3 recommendations with title, description, reason, location, activity type
- **Fallback:** Per-emotion defaults from `_RECOMMENDATION_DEFAULTS`

### Step 4: Motivation Message

- **Input:** All prior step outputs
- **Execution:** LLM call, or rule-based fallback
- **Output:** Single motivation string (max 60 chars, no coercion)
- **Fallback:** Per-emotion templates from `_RULE_BASED_MOTIVATION`

---

## Pre-flight Gate: Injection Detection

Before any pipeline step executes, `InjectionDetector` runs on the raw user input.

| Verdict | Effect |
|---------|--------|
| `SAFE` | Pipeline proceeds normally |
| `BLOCKED` | Pipeline short-circuits; `injection_blocked=True`; minimal safe response returned |
| `SANITIZED` | User input is modified; sanitized version used for all subsequent steps |

Injection detection never raises exceptions. It always returns a verdict.

---

## Integration Boundary: PipelineAdapter

`PipelineAdapter` is the **SOLE integration boundary** between the spec layer and the application layer.

**Rules:**
1. `PipelineAdapter` is the ONLY module that imports both spec types (`spec/*`) AND application/DB models (`models/*`).
2. No other module is allowed to cross the spec/application boundary.
3. `PipelineAdapter` converts `PipelineResult` -> `PipelineResultContract` (frozen) -> `AnalyzeResponse` (Pydantic).

**What PipelineAdapter does:**
- Constructs `PipelineContext` from request data
- Populates trace data (compiled prompts, raw outputs) for observability
- Calls `SpecBoundAIPipeline.run(context)`
- Converts the result to API response types
- Handles trace persistence (writing to `AIReasoningTrace`)

---

## Dependency Direction

Strict unidirectional dependency flow. No circular imports.

```
API Endpoint (api/)
  |
  v
Session Service (services/)
  |
  v
PipelineAdapter (the boundary)
  |
  v
SpecBoundAIPipeline (spec/runtime/ai_pipeline.py)
  |
  v
StepExecutor (spec/runtime/step_executor.py)
  |
  +---> EmotionAnalyzer (spec/emotion/)
  +---> ScenarioReasoner (spec/recommendation/scenario.py)
  +---> RecommendationEngine (spec/recommendation/)
  +---> MotivationGenerator (spec/recommendation/motivation.py)
  +---> PromptCompiler (spec/compiler/)
  +---> SchemaEnforcer (spec/enforcement/)
  +---> InjectionDetector (spec/enforcement/)
  +---> AIBehaviorController (spec/enforcement/)
```

**Violation examples (these must NOT exist):**
- An API endpoint directly importing from `spec/`
- A spec module importing from `models/` or `db/`
- `StepExecutor` importing from `schemas/`

---

## PipelineAdapter as Sole Entry Point

`SpecBoundAIPipeline` is the **ONLY runtime entry point** for AI execution. No module may call GeminiClient, StepExecutor, or any spec-level AI logic directly. All AI execution flows through:

```
Application code -> PipelineAdapter -> SpecBoundAIPipeline
```

This guarantees:
- Every AI call is traced
- Every AI call is validated
- Every AI call has fallback coverage
- Version metadata is injected consistently
- Injection detection runs before every pipeline

**Deprecated service-level AI logic** must redirect to `PipelineAdapter`. Any service that directly constructs prompts or calls the LLM is a violation.
