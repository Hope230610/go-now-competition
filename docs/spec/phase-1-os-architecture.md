# Phase 1: Spec-Driven OS Architecture Design

## Architecture Overview

The Go Now backend transforms from a "FastAPI app that calls Gemini" into an **AI Operating System** where the Spec Layer is the runtime control plane for all AI behavior.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         SPEC LAYER (Source of Truth)                    │
│                                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌──────────────┐  │
│  │   Emotion    │  │  Scenario   │  │Recommendation│  │   AI Behavior│  │
│  │  Taxonomy    │  │   Rules     │  │   Rules      │  │   Kernel     │  │
│  │   Spec       │  │    Spec     │  │    Spec      │  │    Spec      │  │
│  └──────┬──────┘  └──────┬──────┘  └──────┬───────┘  └──────┬───────┘  │
│         │                │                │                  │           │
│         └────────────────┴────────┬───────┴──────────────────┘           │
│                                  │                                      │
│                    ┌─────────────▼─────────────┐                        │
│                    │     Spec Registry          │                        │
│                    │  (YAML/JSON, validated,    │                        │
│                    │   versioned, loadable)     │                        │
│                    └─────────────┬─────────────┘                        │
└──────────────────────────────────┼──────────────────────────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │     COMPILER LAYER           │
                    │                              │
                    │  ┌────────────────────────┐  │
                    │  │   Prompt Compiler       │  │
                    │  │   Spec → Prompts        │  │
                    │  └───────────┬────────────┘  │
                    │              │                │
                    │  ┌───────────▼────────────┐  │
                    │  │ Domain-to-Prompt Mapper │  │
                    │  │ EmotionTaxonomy →       │  │
                    │  │   prompt vocabulary     │  │
                    │  │ ScenarioRules →         │  │
                    │  │   prompt context        │  │
                    │  │ RecommendationRules →   │  │
                    │  │   prompt constraints    │  │
                    │  └───────────┬────────────┘  │
                    │              │                │
                    │  ┌───────────▼────────────┐  │
                    │  │   Schema Compiler       │  │
                    │  │   Spec → Pydantic I/O   │  │
                    │  └────────────────────────┘  │
                    └──────────────┬───────────────┘
                                   │
              ┌────────────────────▼────────────────────┐
              │         EXECUTION LAYER                  │
              │                                          │
              │  ┌────────────────────────────────────┐  │
              │  │      AI Execution Pipeline          │  │
              │  │                                     │  │
              │  │  Step 1: Emotion Analysis           │  │
              │  │    input: UserSnapshot              │  │
              │  │    spec: EmotionTaxonomy            │  │
              │  │    prompt: Compiled from Spec       │  │
              │  │    output: EmotionAnalysis          │  │
              │  │    validate: EmotionValidator       │  │
              │  │              │                      │  │
              │  │  Step 2: Scenario Reasoning         │  │
              │  │    input: EmotionAnalysis           │  │
              │  │    spec: ScenarioRules              │  │
              │  │    engine: RuleEngine (no LLM)      │  │
              │  │    output: Scenario                 │  │
              │  │    validate: ScenarioValidator      │  │
              │  │              │                      │  │
              │  │  Step 3: Recommendation Generation  │  │
              │  │    input: EmotionAnalysis+Scenario  │  │
              │  │    spec: RecommendationRules        │  │
              │  │    prompt: Compiled from Spec       │  │
              │  │    output: Recommendation[]         │  │
              │  │    validate: RecommendationValidator│  │
              │  │              │                      │  │
              │  │  Step 4: Motivation Message         │  │
              │  │    input: All prior outputs         │  │
              │  │    spec: AIBehaviorKernel           │  │
              │  │    prompt: Compiled from Spec       │  │
              │  │    output: MotivationMessage        │  │
              │  │    validate: MotivationValidator    │  │
              │  └────────────────────────────────────┘  │
              │                                          │
              │  ┌────────────────────────────────────┐  │
              │  │    AI Behavior Controller           │  │
              │  │    Enforces: tone policy,           │  │
              │  │    anti-manipulation, schema strict  │  │
              │  └────────────────────────────────────┘  │
              └──────────────────┬───────────────────────┘
                                 │
              ┌──────────────────▼───────────────────────┐
              │         VALIDATION LAYER                  │
              │                                           │
              │  ┌─────────────┐  ┌──────────────────┐   │
              │  │  Pre-flight  │  │  Post-flight      │   │
              │  │  Validation  │  │  Validation       │   │
              │  │              │  │                   │   │
              │  │  • Input     │  │  • Schema enforce  │   │
              │  │  • Injection │  │  • Semantic check  │   │
              │  │    detection │  │  • Tone policy     │   │
              │  │  • Sanitize  │  │  • Constraint      │   │
              │  │              │  │    compliance      │   │
              │  └──────┬──────┘  └────────┬──────────┘   │
              │         │                  │               │
              │  ┌──────▼──────────────────▼──────────┐   │
              │  │       Fallback / Degradation         │   │
              │  │  • Rule-based fallback for LLM fail │   │
              │  │  • Default recommendations           │   │
              │  │  • Graceful degradation path          │   │
              │  └────────────────────────────────────┘   │
              └──────────────────┬───────────────────────┘
                                 │
              ┌──────────────────▼───────────────────────┐
              │       FASTAPI + SERVICE LAYER             │
              │  Routes → Services → Pipeline             │
              │  (unchanged API surface)                  │
              └──────────────────────────────────────────┘
```

## Module Boundaries

### Spec Layer (`/spec/core/`)

| Module | Responsibility | Boundary |
|--------|---------------|----------|
| `emotion_taxonomy.yaml` | Defines all emotion labels, intensity ranges, category mappings | Consumed by: Prompt Compiler, EmotionValidator |
| `scenario_rules.yaml` | Defines scenario types, time rules, emotion-to-scenario mapping | Consumed by: Prompt Compiler, RuleEngine, ScenarioValidator |
| `recommendation_rules.yaml` | Defines max items, required fields, constraint rules | Consumed by: Prompt Compiler, RecommendationValidator |
| `ai_behavior_kernel.yaml` | Defines tone policy, anti-manipulation rules, output format requirements | Consumed by: AI Behavior Controller, all Validators |
| `spec_registry.py` | Loads, validates, and serves all Spec files as typed Python objects | Called by: All downstream modules |

### Compiler Layer (`/spec/compiler/`)

| Module | Responsibility | Boundary |
|--------|---------------|----------|
| `prompt_compiler.py` | Reads Spec → generates prompt templates with domain vocabulary | Input: Spec Registry → Output: Compiled Prompt objects |
| `domain_mapper.py` | Maps domain concepts to prompt language | Input: EmotionTaxonomy + ScenarioRules → Output: prompt vocabulary |
| `schema_compiler.py` | Reads Spec → generates Pydantic I/O schemas | Input: Spec → Output: Pydantic model classes |

### Execution Layer (`/spec/runtime/`)

| Module | Responsibility | Boundary |
|--------|---------------|----------|
| `ai_pipeline.py` | Orchestrates Spec-bound execution steps | Input: UserRequest → Output: Validated Response |
| `step_executor.py` | Executes individual pipeline steps with Spec validation | Input: StepDefinition + Input → Output: Validated Output |
| `ai_behavior_controller.py` | Enforces AI Behavior Kernel at runtime | Wraps all LLM calls, enforces constraints |

### Validation Layer (`/spec/enforcement/`)

| Module | Responsibility | Boundary |
|--------|---------------|----------|
| `validators.py` | EmotionValidator, ScenarioValidator, RecommendationValidator, MotivationValidator | Input: AI Output → Output: ValidationResult |
| `injection_detector.py` | Detects prompt injection attempts in user input | Input: User Text → Output: SafetyVerdict |
| `schema_enforcer.py` | Runtime Pydantic validation of all AI outputs | Input: Raw AI Output → Output: Typed Output or Rejection |
| `fallback_manager.py` | Manages degradation when AI fails | Input: Failure Context → Output: Fallback Response |

### Test Enforcement Layer (`/spec/tests/`)

| Module | Responsibility | Boundary |
|--------|---------------|----------|
| `test_spec_compliance.py` | Verifies AI output matches Spec schemas | Runs against: All pipeline outputs |
| `test_emotion_consistency.py` | Verifies emotion classification matches taxonomy | Runs against: EmotionAnalysis outputs |
| `test_recommendation_rules.py` | Verifies recommendation constraints are met | Runs against: Recommendation outputs |
| `test_prompt_determinism.py` | Verifies Prompt Compiler produces consistent output | Runs against: Prompt Compiler |
| `test_no_spec_violations.py` | Verifies runtime has no Spec violations | Runs against: Full pipeline |

---

## Data Flow: Spec → AI → Output → Validation

```
1. SPEC LOAD (startup)
   spec_registry.load_all()
   → EmotionTaxonomySpec, ScenarioRulesSpec, 
     RecommendationRulesSpec, AIBehaviorKernelSpec

2. COMPILE (startup + on spec change)
   prompt_compiler.compile(emotion_spec)
   → CompiledPrompt(emotion_analysis)
   prompt_compiler.compile(recommendation_spec)
   → CompiledPrompt(recommendation_generation)
   prompt_compiler.compile(motivation_spec)
   → CompiledPrompt(motivation_message)

3. REQUEST ARRIVES
   POST /api/v1/sessions/analyze { text: "..." }

4. PRE-FLIGHT VALIDATION
   injection_detector.scan(text) → Safe / Blocked
   schema_enforcer.validate_input(text) → ValidInput

5. STEP 1: EMOTION ANALYSIS
   compiled_prompt = prompt_compiler.get("emotion_analysis")
   prompt = compiled_prompt.render(user_input=sanitized_text)
   raw_output = gemini_client.call(prompt)
   validated = schema_enforcer.validate(raw_output, EmotionAnalysisSpec)
   emotion_validator.check(validated, EmotionTaxonomySpec)
   → EmotionAnalysis (validated)

6. STEP 2: SCENARIO REASONING
   scenario = rule_engine.evaluate(emotion_analysis, time_context)
   scenario_validator.check(scenario, ScenarioRulesSpec)
   → Scenario (validated)

7. STEP 3: RECOMMENDATION
   compiled_prompt = prompt_compiler.get("recommendation_generation")
   prompt = compiled_prompt.render(emotion=validated, scenario=validated)
   raw_output = gemini_client.call(prompt)
   validated = schema_enforcer.validate(raw_output, RecommendationSpec)
   recommendation_validator.check(validated, RecommendationRulesSpec)
   → Recommendation[] (validated, max 3)

8. STEP 4: MOTIVATION
   compiled_prompt = prompt_compiler.get("motivation_message")
   prompt = compiled_prompt.render(all_prior_outputs)
   raw_output = gemini_client.call(prompt)
   validated = schema_enforcer.validate(raw_output, MotivationSpec)
   motivation_validator.check(validated, AIBehaviorKernelSpec)
   → MotivationMessage (validated)

9. POST-FLIGHT VALIDATION
   Full response validator checks cross-step consistency
   ai_behavior_controller.audit整个 pipeline

10. RETURN
    AnalyzeResponse (all outputs Spec-validated)
```

## Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| Spec files are YAML, not code | Non-engineers can read/modify behavior rules. Version-controllable. Diffable. |
| Compilation happens at startup, not per-request | Zero overhead at runtime. Spec changes require restart (or hot-reload). |
| Validation happens at EVERY pipeline step | Fail-fast. Don't let bad emotion analysis propagate to recommendations. |
| AI Behavior Controller wraps LLM calls | Single enforcement point. All LLM I/O passes through it. |
| Fallback manager is part of Validation Layer | Degradation is a validation concern — when output fails validation, fallback kicks in. |
| Tests verify Spec compliance, not just code correctness | Ensures the OS behavior matches the Spec, not just that code doesn't crash. |
