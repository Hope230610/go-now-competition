# Runtime Contracts

Type hierarchy governing data flow through the AI pipeline. Every piece of data that enters or leaves the pipeline passes through exactly one of these types.

---

## PipelineContext

**File:** `spec/runtime/context.py`
**Type:** `@dataclass(mutable=False)` (logically immutable after pipeline start)

The unified state carrier. Created once per request, threaded through every step.

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | `str` | Client session identifier |
| `request_id` | `str` | Unique request identifier |
| `trace_id` | `str` | Distributed tracing correlation ID |
| `user_input` | `str` | Raw user text before sanitization |
| `sanitized_input` | `str` | Post-injection-detection user text |
| `emotion_analysis` | `dict \| None` | Output of Emotion Analysis step |
| `scenario_result` | `dict \| None` | Output of Scenario Reasoning step |
| `recommendations` | `list[dict] \| None` | Output of Recommendation Generation step |
| `motivation_message` | `str \| None` | Output of Motivation Message step |
| `compiled_prompts` | `dict[str, str]` | Step name to compiled prompt mapping |
| `raw_outputs` | `dict[str, str]` | Step name to raw LLM response |
| `validation_results` | `dict[str, dict]` | Step name to validation outcome |
| `step_latencies_ms` | `dict[str, float]` | Step name to execution time |
| `fallback_used` | `dict[str, bool]` | Step name to whether fallback was triggered |
| `spec_version` | `str` | YAML content version (e.g. `"v1"`) |
| `runtime_version` | `str` | Pipeline code version (e.g. `"0.2.0"`) |
| `prompt_version` | `str` | Compiled prompt version |
| `injection_blocked` | `bool` | Whether injection was detected pre-flight |
| `injection_info` | `dict \| None` | Injection detection detail |
| `errors` | `list[dict]` | Accumulated step-level errors |

**Invariants:**
- `spec_version`, `runtime_version`, `prompt_version` are set at construction and never mutated.
- `injection_blocked` being `True` short-circuits all steps; remaining fields stay at defaults.

---

## StepResult

**File:** `spec/runtime/step_executor.py`
**Type:** `@dataclass(mutable=False)`

Per-step output envelope. Created by `StepExecutor` after each pipeline step.

| Field | Type | Description |
|-------|------|-------------|
| `step_name` | `str` | Canonical step identifier |
| `success` | `bool` | Whether step completed without error |
| `output` | `dict \| str \| None` | Step payload (schema-validated) |
| `validation_result` | `dict \| None` | Validation outcome including auto-corrections |
| `behavior_audit` | `dict \| None` | Behavior audit result (motivation/recommendation steps) |
| `fallback_used` | `bool` | Whether rule-based fallback was invoked |
| `latency_ms` | `float` | Execution time measured via `time.perf_counter()` |
| `error` | `str \| None` | Error message if step failed |

**Invariants:**
- `success=True` guarantees `output` is non-None and schema-valid.
- `success=False` guarantees `error` is populated and `fallback_used` reflects recovery attempt.
- `latency_ms` is always > 0, even for immediate returns.

---

## PipelineResult

**File:** `spec/runtime/ai_pipeline.py`
**Type:** `@dataclass(mutable=False)`

Pipeline output envelope. Aggregates all step outputs into a single result.

| Field | Type | Description |
|-------|------|-------------|
| `success` | `bool` | Whether the full pipeline succeeded |
| `emotion_analysis` | `dict \| None` | Validated emotion output |
| `scenario` | `dict \| None` | Validated scenario output |
| `recommendation` | `list[dict] \| None` | Validated recommendations |
| `motivation` | `str \| None` | Validated motivation message |
| `steps` | `list[StepResult]` | Ordered step results for trace/audit |
| `injection_blocked` | `bool` | Pre-flight injection verdict |
| `errors` | `list[dict]` | All errors across steps |

**Class methods:**
- `from_context(ctx: PipelineContext) -> PipelineResult` — Extracts step outputs from context fields, preserving immutability at the boundary.
- `to_response_dict() -> dict` — Serializes to the dict shape consumed by the contract layer.

---

## API Boundary Types (Frozen Dataclasses)

**File:** `spec/contracts/pipeline_result.py` and sibling files.

These are the **immutable API boundary**. Once constructed, they cannot be mutated. The `PipelineAdapter` is responsible for creating these from `PipelineResult`.

### PipelineResultContract

| Field | Type | Description |
|-------|------|-------------|
| `success` | `bool` | Overall success flag |
| `emotion_analysis` | `EmotionAnalysisContract` | Frozen emotion result |
| `scenario` | `dict` | Frozen scenario result |
| `recommendation` | `list[RecommendationContract]` | Frozen recommendations |
| `motivation` | `str` | Frozen motivation message |
| `errors` | `tuple[dict, ...]` | Immutable error list |
| `schema_version` | `str` | Embedded spec version |

### EmotionAnalysisContract

| Field | Type | Description |
|-------|------|-------------|
| `primary_emotion` | `str` | From the 7-item taxonomy |
| `secondary_emotion` | `str \| None` | Optional secondary |
| `intensity` | `int` | 1-10 range |
| `confidence` | `float` | 0.0-1.0 |
| `raw_labels_matched` | `tuple[str, ...]` | Immutable label list |

### RecommendationContract

| Field | Type | Description |
|-------|------|-------------|
| `title` | `str` | Activity title |
| `description` | `str` | Activity description |
| `reason` | `str` | Why this matches the user's state |
| `location_name` | `str` | Location name |
| `activity_type` | `str` | From allowed activity types |
| `estimated_time` | `str` | Time estimate string |
| `motivation_message` | `str` | Per-recommendation motivation |

### RecommendationItemContract

Alias or subset of `RecommendationContract` used for individual item validation.

---

## API Response Type

**File:** `schemas/session.py`
**Type:** `pydantic.BaseModel`

### AnalyzeResponse

Pydantic-serializable response returned to the frontend. Described fully in `frontend_contracts.md`.

---

## Data Flow

```
User Request
  |
  v
PipelineContext (constructed, mutable)
  |
  v
StepExecutor (per step)
  |--- produces --> StepResult (immutable)
  |--- writes to --> PipelineContext fields
  |
  v
PipelineResult.from_context(ctx)
  |
  v
PipelineResult (mutable, internal)
  |
  v
PipelineResultContract (frozen, immutable API boundary)
  |
  v
AnalyzeResponse.model_validate(contract.to_response_dict())
  |
  v
JSON response to frontend
```

**Key invariant:** No mutable internal type ever reaches the API response. The freeze boundary is at `PipelineResultContract`.
