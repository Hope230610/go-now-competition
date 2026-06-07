# Phase 5.5: Emotion Space Archetype MVP + Runtime Governance

## Context

Go Now's pipeline currently runs: `User Input → Emotion Analysis (LLM) → Cognitive Resolution (rules) → Scenario (rules) → Recommendation (LLM) → Motivation (LLM)`. The CognitiveResolver deterministically maps emotion → cognitive attributes → constraints, but those constraints float in a void — there is nothing to match against. Phase 5.5 closes this loop by building the "place side mirror" of the cognitive architecture, enabling deterministic matching between emotional state and environment archetypes.

**Key existing integration points:**
- `CognitiveResolver` (`backend/app/spec/runtime/cognitive_resolver.py`) — hardcodes profiles, outputs `CognitiveResolution` with `CognitiveAttributes` (energy_level, social_tolerance, stimulation_tolerance, recovery_need, decision_tolerance, etc.)
- `StepExecutor` (`backend/app/spec/runtime/step_executor.py`) — executes pipeline steps, has `execute_cognitive_resolution_step()` as template
- `PipelineContext` (`backend/app/spec/runtime/context.py`) — carries all step outputs, needs new fields for space matching + explainability
- `primary_emotions.yaml` (`openspec/emotion/primary_emotions.yaml`) — defines 7 emotions with cognitive profiles, 5 cognitive dimensions with ordered values
- `behavior_constraints.yaml` (`openspec/recommendation/behavior_constraints.yaml`) — 10 activity types with cognitive compatibility
- `schema_compiler.py` (`backend/app/spec/compiler/schema_compiler.py`) — Pydantic models, `RecommendationExplainability` exists but is optional/unpopulated
- `cognitive_constitution.md` (`openspec/governance/cognitive_constitution.md`) — defines determinism, explainability, safety rules

**Execution order is strict:** 5.5A → 5.5B → 5.5C → 5.5D → Tests

---

## Phase 5.5A: Governance Stabilization Layer

**Goal:** Define runtime invariants, determinism contracts, explainability schema, and validation rules as governed YAML artifacts.

### Task 1: Create `runtime_invariants.yaml`

**File:** `openspec/governance/runtime_invariants.yaml`

Defines hard invariants that must never be violated. These are loaded by the pipeline and enforced at runtime — not just documentation.

```yaml
schema_version: "runtime_invariants_v1"

invariants:
  - id: INV-01
    name: "fatigue_stimulation_cap"
    description: "High-intensity fatigue must never match high stimulation archetypes"
    rule:
      condition: "cognitive.energy_level in ['depleted', 'low'] AND cognitive.recovery_need in ['high', 'critical']"
      constraint:
        max_stimulation: "calm"
        forbidden_space_tags: ["vibrant", "energizing", "crowded"]
    severity: hard_fail

  - id: INV-02
    name: "minimal_decision_single_choice"
    description: "When decision_tolerance is none/minimal, max 1 recommendation"
    rule:
      condition: "cognitive.decision_tolerance in ['none', 'minimal']"
      constraint:
        max_recommendations: 1
    severity: hard_fail

  - id: INV-03
    name: "high_recovery_restorative_priority"
    description: "High recovery need must prioritize restorative spaces"
    rule:
      condition: "cognitive.recovery_need in ['high', 'critical']"
      constraint:
        require_space_tag: "restoring"
        max_duration_minutes: 60
    severity: hard_fail

  - id: INV-04
    name: "no_alcohol_high_negative"
    description: "Never recommend alcohol-related activities when intensity >= 7 and negative valence"
    rule:
      condition: "intensity >= 7 AND emotion in ['fatigue', 'stress', 'sadness']"
      constraint:
        forbidden_activity_types: ["alcohol"]
    severity: hard_fail

  - id: INV-05
    name: "late_night_safety"
    description: "Late night (23:00-05:00) restricts outdoor solo activities"
    rule:
      condition: "time.hour in [23, 0, 1, 2, 3, 4, 5]"
      constraint:
        forbidden_space_tags: ["outdoor_alone"]
        require_space_tag: "familiar"
    severity: hard_fail

  - id: INV-06
    name: "llm_not_in_decision_path"
    description: "LLM must never be used for archetype selection or ranking"
    rule:
      principle: "matching must be rule-based, LLM role is narration_only"
    severity: hard_fail
```

**Files to create:**
- `openspec/governance/runtime_invariants.yaml`

### Task 2: Create `determinism_contract.yaml`

**File:** `openspec/governance/determinism_contract.yaml`

Formalizes the rule: same input → same output. LLM only for text generation.

```yaml
schema_version: "determinism_contract_v1"

pipeline_stages:
  - stage: emotion_analysis
    engine: llm
    determinism: none  # LLM may vary
    role: "classify user emotion from natural language"

  - stage: cognitive_resolution
    engine: rule_based
    determinism: strict  # same input → same output
    role: "map emotion + intensity → cognitive attributes"

  - stage: space_matching
    engine: rule_based
    determinism: strict
    role: "map cognitive state → space archetype"
    llm_forbidden: true

  - stage: recommendation_selection
    engine: rule_based
    determinism: strict
    role: "select and rank archetypes based on constraints"
    llm_forbidden: true

  - stage: explainability
    engine: rule_based
    determinism: strict
    role: "build reasoning chain from deterministic steps"

  - stage: narrative_generation
    engine: llm
    determinism: none
    role: "rewrite explanation into natural language, generate motivation"

forbidden_patterns:
  - "LLM decides which archetype to recommend"
  - "LLM ranks or scores archetypes"
  - "LLM alters constraint matching"
  - "Temperature > 0 in any deterministic stage"
  - "Random seed in matching logic"
```

**Files to create:**
- `openspec/governance/determinism_contract.yaml`

### Task 3: Create `explainability_schema.yaml`

**File:** `openspec/governance/explainability_schema.yaml`

Standardizes the trace format for every recommendation.

```yaml
schema_version: "explainability_v1"

explainability_trace:
  required_fields:
    - field: emotion
      type: object
      required: true
      description: "Raw emotion analysis result"

    - field: cognitive_state
      type: object
      required: true
      description: "Resolved cognitive attributes"

    - field: space_requirements
      type: object
      required: true
      description: "Required space dimensions derived from cognitive state"

    - field: matching_rules
      type: array
      required: true
      item_type: string
      description: "Which rules matched and why"

    - field: archetype_match
      type: object
      required: true
      description: "Selected archetype with scores"

    - field: final_recommendation
      type: object
      required: true
      description: "Final recommendation output"

    - field: llm_role
      type: string
      required: true
      allowed_values: ["narration_only"]
      description: "LLM was only used for text generation"

  chain_completeness:
    required_steps:
      - "emotion_analysis"
      - "cognitive_resolution"
      - "runtime_invariant_check"
      - "space_matching"
      - "recommendation_selection"
      - "explainability_build"
      - "narrative_generation"
    missing_step_action: "reject_recommendation"
```

**Files to create:**
- `openspec/governance/explainability_schema.yaml`

### Task 4: Create `spec_validation_rules.yaml`

**File:** `openspec/governance/spec_validation_rules.yaml`

Defines YAML-level validation rules for the emotion space specs.

```yaml
schema_version: "spec_validation_v1"

validation_rules:
  - id: VR-01
    name: "vocabulary_dimension_coverage"
    description: "Every cognitive dimension must have a corresponding space dimension"
    check: "each cognitive_dimension maps to at least one space dimension"
    target: "emotion_space_vocabulary.yaml"

  - id: VR-02
    name: "archetype_completeness"
    description: "Every archetype must define values for all required dimensions"
    check: "all required dimensions present in each archetype"
    target: "space_archetypes.yaml"

  - id: VR-03
    name: "invariant_no_contradiction"
    description: "No two invariants can contradict each other"
    check: "pairwise constraint compatibility"
    target: "runtime_invariants.yaml"

  - id: VR-04
    name: "archetype_tag_validity"
    description: "All tags used in archetypes must exist in vocabulary"
    check: "each archetype tag ∈ vocabulary"
    target: ["emotion_space_vocabulary.yaml", "space_archetypes.yaml"]

  - id: VR-05
    name: "cognitive_space_alignment"
    description: "CognitiveResolver output dimensions must all have space-side counterparts"
    check: "cognitive_attributes fields ⊂ space_dimensions"
    target: ["primary_emotions.yaml", "emotion_space_vocabulary.yaml"]
```

**Files to create:**
- `openspec/governance/spec_validation_rules.yaml`

### Task 5: Wire governance YAMLs into SpecRegistry

**File:** `backend/app/spec/core/registry.py`

Add loading of the 4 new governance YAMLs to `SpecRegistry` so they're available at runtime. Follow the existing pattern (load at init, SHA-256 hash for drift detection).

**Files to modify:**
- `backend/app/spec/core/registry.py` — add `_load_governance_specs()` for the 4 new files

---

## Phase 5.5B: Emotion Space Archetype System

**Goal:** Build the place-side mirror of the cognitive architecture. Define dimensions, archetypes, and a deterministic matching engine.

### Task 6: Create `emotion_space_vocabulary.yaml`

**File:** `openspec/emotion_space/emotion_space_vocabulary.yaml`

Defines 5 core dimensions that mirror `CognitiveResolver` output fields:

| Cognitive Side | Space Side | Values |
|---|---|---|
| `stimulation_tolerance` | `stimulation` | quiet, calm, moderate, vibrant |
| `social_tolerance` | `social_pressure` | solo_friendly, low, mixed, social, crowded |
| `recovery_need` | `recovery_alignment` | draining, neutral, restoring |
| `decision_tolerance` | `decision_weight` | zero_effort, low, medium, planning |
| `movement_capacity` | `physical_demand` | sedentary, light, active |

```yaml
schema_version: "emotion_space_vocabulary_v1"

dimensions:
  stimulation:
    values: [quiet, calm, moderate, vibrant]
    ordering: [quiet < calm < moderate < vibrant]
    cognitive_mirror: stimulation_tolerance
    description: "环境刺激水平"

  social_pressure:
    values: [solo_friendly, low, mixed, social, crowded]
    ordering: [solo_friendly < low < mixed < social < crowded]
    cognitive_mirror: social_tolerance
    description: "社交压力水平"

  recovery_alignment:
    values: [draining, neutral, restoring]
    ordering: [draining < neutral < restoring]
    cognitive_mirror: recovery_need
    description: "恢复对齐度"

  decision_weight:
    values: [zero_effort, low, medium, planning]
    ordering: [zero_effort < low < medium < planning]
    cognitive_mirror: decision_tolerance
    description: "决策负担"

  physical_demand:
    values: [sedentary, light, active]
    ordering: [sedentary < light < active]
    cognitive_mirror: movement_capacity
    description: "体力需求"
```

**Files to create:**
- `openspec/emotion_space/emotion_space_vocabulary.yaml`

### Task 7: Create `space_archetypes.yaml`

**File:** `openspec/emotion_space/space_archetypes.yaml`

Defines 6-8 archetypes. These are NOT real POIs — they're emotional environment prototypes.

```yaml
schema_version: "space_archetypes_v1"

archetypes:
  quiet_cafe:
    name_zh: "安静咖啡馆"
    description: "低刺激、低社交、恢复性环境"
    dimensions:
      stimulation: calm
      social_pressure: low
      recovery_alignment: restoring
      decision_weight: zero_effort
      physical_demand: sedentary
    tags: [familiar, warm, soft_lighting, solo_friendly]

  slow_walk:
    name_zh: "慢走路线"
    description: "安静户外、轻度运动、恢复性"
    dimensions:
      stimulation: quiet
      social_pressure: solo_friendly
      recovery_alignment: restoring
      decision_weight: zero_effort
      physical_demand: light
    tags: [outdoor, nature, soft_lighting]

  cozy_rest:
    name_zh: "舒适休息空间"
    description: "极低刺激、短时恢复"
    dimensions:
      stimulation: quiet
      social_pressure: solo_friendly
      recovery_alignment: restoring
      decision_weight: zero_effort
      physical_demand: sedentary
    tags: [short_duration, dim_warm, zero_planning]

  social_hub:
    name_zh: "社交空间"
    description: "中高刺激、社交环境"
    dimensions:
      stimulation: moderate
      social_pressure: social
      recovery_alignment: neutral
      decision_weight: medium
      physical_demand: light
    tags: [crowd, lively, mixed]

  active_outdoor:
    name_zh: "活跃户外"
    description: "高刺激、高体力、探索性"
    dimensions:
      stimulation: vibrant
      social_pressure: mixed
      recovery_alignment: neutral
      decision_weight: medium
      physical_demand: active
    tags: [outdoor, dynamic, energetic]

  cultural_exploration:
    name_zh: "文化探索"
    description: "中等刺激、低社交、轻度决策"
    dimensions:
      stimulation: moderate
      social_pressure: solo_friendly
      recovery_alignment: neutral
      decision_weight: low
      physical_demand: light
    tags: [quiet, familiar, soft_lighting, moderate_duration]
```

**Files to create:**
- `openspec/emotion_space/space_archetypes.yaml`

### Task 8: Create `mapping_rules.yaml`

**File:** `openspec/emotion_space/mapping_rules.yaml`

Defines how cognitive attributes map to required space dimension ranges.

```yaml
schema_version: "mapping_rules_v1"

mapping_rules:
  # stimulation_tolerance → stimulation
  - cognitive_dimension: stimulation_tolerance
    space_dimension: stimulation
    rules:
      - condition: "value in ['minimal']"
        target_range: [quiet, calm]
      - condition: "value in ['low']"
        target_range: [quiet, calm, moderate]
      - condition: "value in ['moderate']"
        target_range: [calm, moderate]
      - condition: "value in ['high']"
        target_range: [moderate, vibrant]

  # social_tolerance → social_pressure
  - cognitive_dimension: social_tolerance
    space_dimension: social_pressure
    rules:
      - condition: "value in ['none']"
        target_range: [solo_friendly]
      - condition: "value in ['minimal']"
        target_range: [solo_friendly, low]
      - condition: "value in ['moderate']"
        target_range: [low, mixed]
      - condition: "value in ['high']"
        target_range: [mixed, social]
      - condition: "value in ['craving']"
        target_range: [social, crowded]

  # recovery_need → recovery_alignment
  - cognitive_dimension: recovery_need
    space_dimension: recovery_alignment
    rules:
      - condition: "value in ['none', 'mild']"
        target_range: [neutral, restoring]
      - condition: "value in ['moderate']"
        target_range: [restoring]
      - condition: "value in ['high', 'critical']"
        target_range: [restoring]

  # decision_tolerance → decision_weight
  - cognitive_dimension: decision_tolerance
    space_dimension: decision_weight
    rules:
      - condition: "value in ['none', 'minimal']"
        target_range: [zero_effort]
      - condition: "value in ['low']"
        target_range: [zero_effort, low]
      - condition: "value in ['moderate']"
        target_range: [low, medium]
      - condition: "value in ['high']"
        target_range: [medium, planning]

  # movement_capacity → physical_demand
  - cognitive_dimension: movement_capacity
    space_dimension: physical_demand
    rules:
      - condition: "value in ['none', 'minimal']"
        target_range: [sedentary]
      - condition: "value in ['mild']"
        target_range: [sedentary, light]
      - condition: "value in ['moderate']"
        target_range: [light]
      - condition: "value in ['active']"
        target_range: [light, active]
```

**Files to create:**
- `openspec/emotion_space/mapping_rules.yaml`

### Task 9: Create `scoring_model.yaml`

**File:** `openspec/emotion_space/scoring_model.yaml`

Deterministic scoring rules for archetype matching.

```yaml
schema_version: "scoring_model_v1"

scoring:
  exact_match:
    points: +2
    description: "Archetype dimension exactly matches target range"

  partial_match:
    points: +1
    description: "Archetype dimension is adjacent to target range"

  mismatch:
    points: -3
    description: "Archetype dimension is outside target range"

  hard_invariant_violation:
    points: -999
    description: "Violates a runtime invariant"

tie_breaking:
  priority_order:
    - "recovery_alignment match > other dimensions"
    - "social_pressure match > stimulation match"
    - "decision_weight match > physical_demand match"

  final_tiebreaker: "archetype with fewest mismatches wins"
```

**Files to create:**
- `openspec/emotion_space/scoring_model.yaml`

### Task 10: Build `EmotionSpaceMatcher`

**File:** `backend/app/spec/runtime/emotion_space_matcher.py`

Core matching engine. Pure rule-based, no LLM.

**Responsibilities:**
1. Load vocabulary, archetypes, mapping rules, scoring model from `SpecRegistry`
2. Accept `CognitiveResolution` as input
3. Map cognitive attributes → required space dimension ranges (using mapping_rules)
4. Score each archetype against required dimensions (using scoring_model)
5. Check runtime invariants (reject archetypes that violate hard invariants)
6. Return ranked list of archetypes with scores and reasoning

**Key method signature:**
```python
class EmotionSpaceMatcher:
    def __init__(self, registry: SpecRegistry) -> None: ...

    def match(
        self,
        cognitive_resolution: CognitiveResolution,
        time_context: str | None = None,
    ) -> SpaceMatchingResult: ...

class SpaceMatchingResult:
    ranked_archetypes: list[ScoredArchetype]
    space_requirements: SpaceRequirements
    matching_rules_applied: list[str]
    invariant_checks: list[InvariantCheckResult]

class ScoredArchetype:
    archetype_id: str
    archetype_name_zh: str
    total_score: int
    dimension_scores: dict[str, int]
    invariant_violated: bool
    violation_reason: str | None

class SpaceRequirements:
    stimulation_range: list[str]
    social_pressure_range: list[str]
    recovery_range: list[str]
    decision_range: list[str]
    physical_range: list[str]

class InvariantCheckResult:
    invariant_id: str
    passed: bool
    details: str
```

**Scoring logic (deterministic):**
```python
def _score_archetype(self, archetype, requirements) -> ScoredArchetype:
    score = 0
    for dim, target_range in requirements.items():
        archetype_val = archetype.dimensions[dim]
        if archetype_val in target_range:
            score += 2  # exact match
        elif self._is_adjacent(archetype_val, target_range):
            score += 1  # partial match
        else:
            score += -3  # mismatch
    # Check invariants
    for inv in self._invariants:
        if inv.violates(archetype):
            score = -999
            break
    return ScoredArchetype(...)
```

**Files to create:**
- `backend/app/spec/runtime/emotion_space_matcher.py`

### Task 11: Extend `CognitiveResolver` to load from YAML

**File:** `backend/app/spec/runtime/cognitive_resolver.py`

Change `_load_specs()` to actually load from `primary_emotions.yaml` via `SpecRegistry` instead of calling `_init_default_profiles()`.

**Current state (line 88-93):**
```python
def _load_specs(self) -> None:
    self._init_default_profiles()
```

**Change to:**
```python
def _load_specs(self) -> None:
    try:
        primary_emotions = self._registry.get("primary_emotions")
        self._load_cognitive_profiles_from_spec(primary_emotions)
        self._intervention_strategies = primary_emotions.get("interventions", [])
    except Exception:
        logger.warning("cognitive_resolver.spec_load_failed, using defaults")
        self._init_default_profiles()
```

Keep `_init_default_profiles()` as the fallback.

**Files to modify:**
- `backend/app/spec/runtime/cognitive_resolver.py` — update `_load_specs()`, add `_load_cognitive_profiles_from_spec()`

---

## Phase 5.5C: Explainable Recommendation Layer

**Goal:** Every recommendation carries its full reasoning chain. LLM role is strictly narration_only.

### Task 12: Create `explainability_builder.py`

**File:** `backend/app/spec/runtime/explainability_builder.py`

Builds the complete trace from deterministic pipeline data. No LLM involvement.

**Responsibilities:**
1. Accept `PipelineContext` (or equivalent step outputs)
2. Build the explainability trace object with all required fields from `explainability_schema.yaml`
3. Validate trace completeness (no missing steps)
4. Output `ExplainabilityTrace`

**Key method:**
```python
class ExplainabilityBuilder:
    def build(self, context: PipelineContext) -> ExplainabilityTrace: ...

class ExplainabilityTrace(BaseModel):
    emotion: EmotionAnalysisOutput
    cognitive_state: CognitiveResolution
    space_requirements: SpaceRequirements
    matching_rules: list[str]
    archetype_match: ScoredArchetype
    final_recommendation: RecommendationOutput
    llm_role: Literal["narration_only"]
    chain_completeness: bool  # all required steps present

class ExplainabilityCheckResult:
    complete: bool
    missing_steps: list[str]
    llm_leakage_detected: bool  # LLM touched deterministic steps
```

**Files to create:**
- `backend/app/spec/runtime/explainability_builder.py`

### Task 13: Add `SpaceMatchingOutput` Pydantic model

**File:** `backend/app/spec/compiler/schema_compiler.py`

Add new Pydantic models for the space matching step output and explainability trace.

```python
class SpaceRequirements(BaseModel):
    stimulation_range: list[str]
    social_pressure_range: list[str]
    recovery_range: list[str]
    decision_range: list[str]
    physical_range: list[str]

class ScoredArchetypeOutput(BaseModel):
    archetype_id: str
    archetype_name_zh: str
    total_score: int
    dimension_scores: dict[str, int]
    tags: list[str]
    invariant_violated: bool = False

class SpaceMatchingOutput(BaseModel):
    space_requirements: SpaceRequirements
    ranked_archetypes: list[ScoredArchetypeOutput]
    matching_rules_applied: list[str]
    schema_version: str = "v1"

class ExplainabilityTraceOutput(BaseModel):
    emotion: dict  # serialized EmotionAnalysisOutput
    cognitive_state: dict  # serialized CognitiveResolution
    space_requirements: SpaceRequirements
    matching_rules: list[str]
    archetype_match: ScoredArchetypeOutput
    final_recommendation: dict  # serialized RecommendationOutput
    llm_role: str = "narration_only"
    chain_completeness: bool
    schema_version: str = "v1"
```

**Files to modify:**
- `backend/app/spec/compiler/schema_compiler.py` — add 4 new Pydantic models

### Task 14: Update `PipelineContext`

**File:** `backend/app/spec/runtime/context.py`

Add new fields for space matching and explainability.

```python
# New fields
space_matching: SpaceMatchingOutput | None = None
explainability_trace: ExplainabilityTraceOutput | None = None
```

**Files to modify:**
- `backend/app/spec/runtime/context.py` — add 2 fields

---

## Phase 5.5D: Runtime Enforcement Integration

**Goal:** Wire everything into the pipeline as a new step. Final pipeline form:

```
User Input
  → Emotion Analysis (LLM)
  → Cognitive Resolver (deterministic)
  → Runtime Invariants Check (deterministic)
  → Emotion Space Matching (deterministic)
  → Explainability Builder (deterministic)
  → LLM Narrative Layer (LLM, narration_only)
  → Final Output
```

### Task 15: Add `execute_emotion_space_matching_step()` to StepExecutor

**File:** `backend/app/spec/runtime/step_executor.py`

New method following the pattern of `execute_cognitive_resolution_step()`.

```python
async def execute_emotion_space_matching_step(
    self,
    cognitive_resolution: CognitiveResolution,
    context: PipelineContext | None = None,
) -> StepResult:
```

This method:
1. Creates `EmotionSpaceMatcher(registry)`
2. Calls `matcher.match(cognitive_resolution)`
3. Records result to `context.space_matching`
4. Records latency, fallback status
5. On failure: falls back to default archetype selection (top-scoring based on `preferred_environment` from cognitive attributes)

**Files to modify:**
- `backend/app/spec/runtime/step_executor.py` — add new method + fallback method

### Task 16: Add `execute_explainability_step()` to StepExecutor

**File:** `backend/app/spec/runtime/step_executor.py`

```python
async def execute_explainability_step(
    self,
    context: PipelineContext,
) -> StepResult:
```

Builds the full explainability trace from `PipelineContext` data.

**Files to modify:**
- `backend/app/spec/runtime/step_executor.py` — add new method

### Task 17: Wire into `SpecBoundAIPipeline`

**File:** `backend/app/spec/runtime/spec_bound_pipeline.py`

The pipeline doesn't exist as a single file — the orchestration happens in `StepExecutor` methods called from `services/session.py` via `pipeline_adapter.py`. We need to update the orchestration sequence.

The new step insertion point is in the service layer where `StepExecutor` methods are called sequentially. Add the two new steps between cognitive_resolution and the LLM-based steps.

**Files to modify:**
- `backend/app/spec/runtime/step_executor.py` — the new steps are already added in Tasks 15-16
- `backend/app/services/session.py` or `backend/app/services/pipeline_adapter.py` — update orchestration to call the new steps in order

### Task 18: Register new step output schema

**File:** `backend/app/spec/compiler/schema_compiler.py`

Add `SpaceMatchingOutput` to `STEP_OUTPUT_SCHEMAS` and `SCHEMA_VERSIONS`.

**Files to modify:**
- `backend/app/spec/compiler/schema_compiler.py` — add entries to `STEP_OUTPUT_SCHEMAS` and `SCHEMA_VERSIONS`

---

## Tests

### Task 19: Determinism Tests

**File:** `backend/tests/test_determinism.py`

Tests that identical inputs produce identical outputs across the deterministic pipeline stages.

**Test cases:**
1. `test_fatigue_high_determinism` — fatigue intensity=9 → same CognitiveResolution, same space match
2. `test_stress_low_determinism` — stress intensity=3 → same output
3. `test_boredom_extreme_determinism` — boredom intensity=10 → same output
4. `test_loneliness_high_determinism` — loneliness intensity=8 → same output
5. `test_restlessness_moderate_determinism` — restlessness intensity=5 → same output
6. `test_cognitive_resolution_determinism` — call resolve() 100x, all outputs identical
7. `test_space_matching_determinism` — call match() 100x with same cognitive state, all outputs identical

### Task 20: Invariant Violation Tests

**File:** `backend/tests/test_invariants.py`

Tests that runtime invariants are enforced.

**Test cases:**
1. `test_fatigue_high_rejects_vibrant` — INV-01: fatigue high + recovery high cannot match vibrant stimulation
2. `test_minimal_decision_limits_choices` — INV-02: minimal decision tolerance → max 1 recommendation
3. `test_high_recovery_requires_restoring` — INV-03: high recovery need → only restorative archetypes
4. `test_no_alcohol_high_negative` — INV-04: fatigue+stress+sadness at intensity>=7 → no alcohol
5. `test_invariant_blocks_archetype` — when invariant violated, archetype gets -999 score

### Task 21: Explainability Completeness Tests

**File:** `backend/tests/test_explainability.py`

Tests that every output has a complete reasoning chain.

**Test cases:**
1. `test_trace_completeness` — all 7 required steps present in trace
2. `test_no_llm_in_deterministic_steps` — llm_role is always "narration_only"
3. `test_reasoning_chain_not_empty` — matching_rules list is non-empty
4. `test_cognitive_to_space_link` — space_requirements traceably derived from cognitive state
5. `test_invariant_check_recorded` — invariant checks present in trace

### Task 22: Matching Stability Tests

**File:** `backend/tests/test_matching_stability.py`

Tests that archetype ranking is stable and non-random.

**Test cases:**
1. `test_ranking_stability` — same input 50x → same ranked order
2. `test_top_match_is_never_violating_invariant` — top-scoring archetype never violates an invariant
3. `test_archetype_scores_are_deterministic` — scores are integers, no floating point
4. `test_all_archetypes_scored` — every archetype gets a score (no None/skip)

---

## Dependency Graph

```
Task 1  ──┐
Task 2  ──┤
Task 3  ──┼── Task 5 ── Task 10 ──┐
Task 4  ──┘                       │
                                  ├── Task 15 ── Task 17
Task 6  ──┐                       │
Task 7  ──┼── Task 10              │
Task 8  ──┤         │              │
Task 9  ──┘         │              │
                    │              │
Task 11 ────────────┘              │
                                  │
Task 12 ──┐                       │
Task 13 ──┼── Task 14 ── Task 16 ─┘
Task 14 ──┘

Task 19 ──┐
Task 20 ──┼── (after all implementation tasks)
Task 21 ──┤
Task 22 ──┘
```

## Verification

After implementation, run:
1. `pytest backend/tests/test_determinism.py -v`
2. `pytest backend/tests/test_invariants.py -v`
3. `pytest backend/tests/test_explainability.py -v`
4. `pytest backend/tests/test_matching_stability.py -v`
5. `pytest backend/tests/ -v` — full regression suite

All tests must pass. No existing tests should break.

## Non-Goals (Explicitly Forbidden)

- POI database or real location data
- Embedding / vector DB
- Cross-session memory
- Personalization
- User profiling
- City emotion map
- Phase 6 work
