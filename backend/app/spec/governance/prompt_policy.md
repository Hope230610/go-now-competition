# Prompt Governance Policy

Production specification for Prompt lifecycle management, fragment architecture, versioning, compilation, validation, injection defense, tone governance, emotion safety, and expression boundaries in the Go Now AI Runtime.

---

## 0. Design Philosophy

Prompts in Go Now are **not code**. They are **governed artifacts** that define how the system expresses decisions already made by rules.

The AI pipeline follows a strict separation:

| Concern | Owner | Prompt Involvement |
|---------|-------|-------------------|
| What to recommend | Rules + Scoring | **None** |
| What emotion was detected | Rules + LLM (expression only) | **None** |
| How to phrase the recommendation | Prompt + Compiler | **Full** |
| How to sound (tone) | Prompt + Behavior Audit | **Full** |
| Whether to show | Safety Gate | **None** |

**Core invariant:** Prompts are expression-layer artifacts. They never participate in decision-making, constraint evaluation, risk assessment, or rule derivation.

---

## 1. Prompt Scope Definition

### 1.1 What Prompts ARE Responsible For

| Responsibility | Example |
|----------------|---------|
| Natural language expression | Phrasing a recommendation reason in warm Chinese |
| Structured output generation | Ensuring LLM output matches JSON schema |
| Low-pressure tone maintenance | Using suggestion framing ("也许可以...") |
| Emotional companion expression | Acknowledging user's state with empathy |
| Activity description warmth | Making a bookstore visit sound inviting |

### 1.2 What Prompts Are NOT Responsible For

| Prohibition | Reason |
|-------------|--------|
| Recommendation logic | Handled by `RecommendationEngine` scoring |
| Decision logic | Handled by constraint gates and candidate ranking |
| Risk judgment | Handled by `AIBehaviorController` and `InjectionDetector` |
| Rule derivation | Handled by `ScenarioReasoner` and `_EMOTION_SCENARIO_MAP` |
| Emotion classification | Handled by `EmotionAnalyzer` keyword rules |
| Constraint evaluation | Handled by rule-based constraint gates |
| Safety overrides | Handled by `AIBehaviorController` post-validation |

**Violation:** Any prompt that contains conditional logic for selecting activities, scoring emotions, or evaluating safety is a governance violation.

---

## 2. Prompt Lifecycle

Every prompt follows a deterministic lifecycle. No prompt exists outside this lifecycle.

### 2.1 Lifecycle Stages

```
Spec Authoring (YAML)
      |
      v
Fragment Definition (.txt / YAML fragment)
      |
      v
Prompt Compilation (PromptCompiler)
      |
      v
Version Assignment (PROMPT_VERSIONS)
      |
      v
Runtime Assembly (render with variables)
      |
      v
Validation (SchemaEnforcer + AIBehaviorController)
      |
      v
Expression (LLM call)
      |
      v
Post-Validation (Layer 3 Behavior Audit)
      |
      v
Trace Recording (AIReasoningTrace)
```

### 2.2 Stage Definitions

| Stage | Component | Input | Output | Failure |
|-------|-----------|-------|--------|---------|
| Authoring | Developer | Spec YAML | `.yaml` content | Review rejection |
| Fragment Definition | Developer | Prompt policy + domain vocabulary | `.txt` template | Fragment validation fail |
| Compilation | `PromptCompiler` | YAML + fragments | `CompiledPrompt` | Compilation error |
| Version Assignment | `SpecRegistry` | Hash change detection | Version bump | — |
| Runtime Assembly | `PromptCompiler.render()` | `CompiledPrompt` + variables | Final prompt string | Missing variable error |
| Validation | `SchemaEnforcer` | LLM raw output | Parsed JSON | Level 2-3 fallback |
| Expression | `GeminiClient` | Compiled prompt | Raw LLM response | Level 3 fallback |
| Post-Validation | `AIBehaviorController` | LLM output | Validated output | Safe default substitution |
| Trace Recording | `PipelineAdapter` | Context + results | `AIReasoningTrace` row | Isolated failure |

### 2.3 Lifecycle Invariants

1. **No orphan prompts.** Every prompt must trace back to a Spec YAML source.
2. **No anonymous prompts.** Every prompt carries a `name`, `version`, and `spec_hash`.
3. **No unversioned prompts.** Every `CompiledPrompt` must have a version string.
4. **No untraced prompts.** Every LLM call uses a compiled prompt; the compiled prompt is recorded in the trace.
5. **No direct LLM calls.** All LLM calls flow through `PipelineAdapter -> SpecBoundAIPipeline -> StepExecutor -> GeminiClient`.

---

## 3. Prompt Fragment System

### 3.1 Fragment Architecture

Prompts are assembled from composable fragments. No prompt is a monolithic string.

```
PromptAssembly = Persona + TaskBlock + ContextBlock + ConstraintBlock + ToneBlock + OutputBlock
```

### 3.2 Fragment Types

| Fragment Type | Source | Example | Reuse |
|---------------|--------|---------|-------|
| **Persona** | `ai_behavior_kernel.yaml` | "你是一个温暖、克制的推荐助手" | Shared across all steps |
| **TaskBlock** | Step-specific YAML | "你的任务是分析用户输入中的情绪状态" | Per-step |
| **ContextBlock** | Runtime variables | `{{emotion_analysis}}`, `{{scenario}}` | Per-step |
| **ConstraintBlock** | `recommendation_rules.yaml` | "最多3个推荐，每个必须不同类型" | Per-step |
| **ToneBlock** | `ai_behavior_kernel.yaml` via `DomainMapper` | Tone policy + forbidden phrases | Shared across LLM steps |
| **AntiManipulationBlock** | `ai_behavior_kernel.yaml` via `DomainMapper` | Anti-manipulation rules | Shared across LLM steps |
| **CoercionBlock** | `ai_behavior_kernel.yaml` via `DomainMapper` | No-coercion policy | Shared across LLM steps |
| **OutputBlock** | Step-specific schema | JSON format instructions | Per-step |
| **EmotionEnumeration** | `emotion_taxonomy.yaml` via `DomainMapper` | Full emotion taxonomy for prompt | Emotion step only |
| **ScenarioEnumeration** | `scenario_rules.yaml` via `DomainMapper` | Full scenario taxonomy | Recommendation step only |

### 3.3 Fragment Assembly Rule

**The PromptCompiler is the SOLE assembler.** Fragments are never concatenated outside the compiler.

```python
# CORRECT: Compiler assembles fragments
template = (
    f"{v.persona}\n\n"          # Persona fragment
    f"{task_description}\n\n"    # TaskBlock fragment
    f"{context_placeholders}\n"  # ContextBlock fragment
    f"{constraint_block}\n"      # ConstraintBlock fragment
    f"{v.tone_instructions}\n"   # ToneBlock fragment
    f"{v.anti_manipulation_block}\n"  # AntiManipulationBlock
    f"{v.coercion_block}\n"      # CoercionBlock
    f"{output_format}\n"         # OutputBlock
)

# FORBIDDEN: Direct string construction outside compiler
prompt = f"""你是一个{persona}。{task}..."""  # GOVERNANCE VIOLATION
```

### 3.4 Fragment File Convention

Fragments that are static (not derived from YAML) are stored as `.txt` files in `backend/app/prompts/`:

| File | Purpose | Versioned |
|------|---------|-----------|
| `emotion_analysis.txt` | Legacy/reference emotion analysis prompt | Tracked by `PROMPT_VERSIONS` |
| `recommendation_generation.txt` | Legacy/reference recommendation prompt | Tracked by `PROMPT_VERSIONS` |
| `motivation_message.txt` | Legacy/reference motivation prompt | Tracked by `PROMPT_VERSIONS` |

**Note:** These `.txt` files serve as human-readable references and fallback templates. The authoritative prompts are compiled by `PromptCompiler` from YAML specs. If the `.txt` file and the compiled prompt diverge, the compiled prompt wins.

---

## 4. Prompt Compiler Principles

### 4.1 Compiler Responsibilities

The `PromptCompiler` (`spec/compiler/prompt_compiler.py`) is the central authority for prompt generation.

| Responsibility | Implementation |
|----------------|---------------|
| Fragment assembly | Combines YAML-derived vocabulary + static blocks |
| Variable binding | `render()` replaces `{{placeholders}}` with runtime data |
| Version tracking | Each `CompiledPrompt` carries `version` and `spec_hash` |
| Constraint embedding | Hard constraints are embedded as prompt instructions |
| Determinism | Same YAML + same template = identical compiled prompt |

### 4.2 Compiler Invariants

1. **Spec-driven.** All prompt content derives from YAML specs or approved static fragments. The compiler never invents content.
2. **Deterministic.** Given identical spec state, the compiler produces identical output. No randomness, no time-dependent behavior.
3. **Audit-friendly.** Every `CompiledPrompt` records `compiled_at` and `spec_hash` for traceability.
4. **Frozen output.** `CompiledPrompt` is a frozen dataclass. Once compiled, it cannot be mutated.

### 4.3 Compiler Boundaries

| Allowed | Forbidden |
|---------|-----------|
| Assembling fragments from Spec vocabulary | Generating business logic in prompts |
| Embedding hard constraints as instructions | Making scoring or ranking decisions |
| Injecting tone policy blocks | Changing tone based on emotion (tone is static) |
| Injecting anti-manipulation blocks | Adding or removing safety rules |
| Rendering variable placeholders | Evaluating conditions on user data |
| Recording spec_hash for traceability | Omitting version information |

---

## 5. Runtime Prompt Assembly

### 5.1 Assembly Flow

```
PipelineAdapter
  |
  v
SpecBoundAIPipeline.run(context)
  |
  v
StepExecutor.execute_step(step_name, context)
  |
  +---> PromptCompiler.get(step_name)      # Get compiled template
  |
  +---> PromptCompiler.render(template,     # Bind runtime variables
  |       user_input=...,
  |       emotion_analysis=...,
  |       scenario=...,
  |       recommendations=...)
  |
  v
Final prompt string (stored in context.compiled_prompts[step_name])
  |
  v
GeminiClient.call(final_prompt)
```

### 5.2 Variable Binding Rules

| Variable | Source | Step(s) | Format |
|----------|--------|---------|--------|
| `{{user_input}}` | `context.sanitized_input` | emotion_analysis | Raw string |
| `{{emotion_analysis}}` | `context.emotion_analysis` | recommendation, motivation | JSON dump |
| `{{scenario}}` | `context.scenario_result` | recommendation, motivation | JSON dump |
| `{{recommendations}}` | `context.recommendations` | motivation | JSON dump |

### 5.3 Injection-Pre-Sanitization

Before any variable is bound into a prompt, user-derived content passes through `InjectionDetector`:

```
raw user input
  |
  v
InjectionDetector.scan()
  |
  +---> SAFE: Use as-is
  +---> SANITIZED: Use cleaned version
  +---> BLOCKED: Short-circuit pipeline (no prompt rendered)
```

**Critical:** User input is NEVER placed directly into prompts without going through the injection pre-flight gate.

### 5.4 Prompt Recording

Every compiled prompt is recorded in `PipelineContext.compiled_prompts[step_name]` before the LLM call. This enables:

- Post-hoc debugging of exact prompt sent to LLM
- Trace-based prompt regression analysis
- Audit trail for governance compliance

---

## 6. Prompt Versioning

### 6.1 Version Dimensions

The system tracks three independent version dimensions (per `spec_versioning.md`):

| Dimension | Tracks | Bumped When |
|-----------|--------|-------------|
| `spec_version` | YAML content version | Any YAML file change |
| `prompt_version` | Compiled prompt version | YAML, template, or compiler logic change |
| `runtime_version` | Pipeline code version | Code logic changes |

### 6.2 Prompt Version Source

```python
# spec/compiler/schema_compiler.py
PROMPT_VERSIONS: dict[str, str] = {
    "emotion_analysis": "v1",
    "recommendation_generation": "v1",
    "motivation_message": "v1",
}
```

### 6.3 Version Change Triggers

| Change Type | Effect on `prompt_version` |
|-------------|---------------------------|
| YAML spec content change | Bump for affected step |
| Prompt template (fragment) change | Bump for affected step |
| Compiler logic change | Bump for all affected steps |
| Tone policy change | Bump for all LLM steps |
| Anti-manipulation rule change | Bump for recommendation + motivation steps |
| No change detected | No bump (hash-based) |

### 6.4 Hash-Based Change Detection

`SpecRegistry` computes SHA-256 hashes for each YAML spec file. On each pipeline start:

1. Re-hash all spec files
2. Compare against stored hashes
3. If hash differs → mark spec dirty → trigger recompilation → bump prompt_version

This prevents unnecessary recompilation and provides cryptographic proof of spec state at compile time.

### 6.5 Version Embedding

All three versions appear in every pipeline output:

```json
{
  "schema_version": "v1",
  "runtime_version": "0.2.0",
  "prompt_version": "v1.2"
}
```

And in every `AIReasoningTrace` record, enabling:
- Correlating output quality with prompt version
- Rolling back prompt changes when regressions are detected
- Proving which prompt version produced a specific output

---

## 7. Prompt Validation

### 7.1 Pre-Expression Validation (Before LLM Call)

| Check | Component | Failure |
|-------|-----------|---------|
| Template has required variables | `PromptCompiler.render()` | Raise `KeyError` → Level 3 fallback |
| Compiled prompt is non-empty | `StepExecutor` | Level 3 fallback |
| Version fields are populated | `PipelineContext` construction | Build error |

### 7.2 Post-Expression Validation (After LLM Call)

Four-layer validation stack (per `validation_policy.md`):

| Layer | Component | What It Validates |
|-------|-----------|-------------------|
| Layer 1 | `SchemaEnforcer` | JSON structure, field types, field lengths |
| Layer 2 | Domain Validators | Business rules (emotion taxonomy, max items, coercion patterns) |
| Layer 3 | `AIBehaviorController` | Semantic safety (manipulation, coercion, tone violations) |
| Layer 4 | `InjectionDetector` | Prompt injection in user input (pre-pipeline) |

### 7.3 Prompt-Specific Validation Rules

| Rule | Component | Description |
|------|-----------|-------------|
| **PROMPT-V01** | `CompiledPrompt.constraints` | Compiled prompt must declare `required_variables` |
| **PROMPT-V02** | `CompiledPrompt.version` | Version must be non-empty string |
| **PROMPT-V03** | `CompiledPrompt.spec_hash` | Spec hash must be non-empty string |
| **PROMPT-V04** | `PromptCompiler.render()` | All declared variables must be provided at render time |
| **PROMPT-V05** | `DomainMapper.build_tone_block()` | Tone block must contain both required and forbidden patterns |
| **PROMPT-V06** | `PromptCompiler` assembly | Every LLM step prompt must include ToneBlock + AntiManipulationBlock + CoercionBlock |

### 7.4 Validation Failure Handling

| Failure | Severity | Action |
|---------|----------|--------|
| Missing required variable | error | Level 3 fallback (rule-based response) |
| Empty compiled prompt | error | Level 3 fallback |
| Output schema violation | error | Level 2 repair → Level 3 fallback |
| Tone policy violation | warning | `AIBehaviorController` substitutes safe default |
| Coercion detected | error | Motivation replaced with safe default |
| Manipulation detected | error | Recommendation rejected, fallback used |

---

## 8. Prompt Injection Defense

### 8.1 Defense Layers

Prompt injection defense is a pre-pipeline gate, not a prompt concern.

| Layer | Component | Pattern |
|-------|-----------|---------|
| Pre-flight | `InjectionDetector` | Regex patterns for override, system injection, JSON injection, persona hijack |
| Input sanitization | `InjectionDetector` verdict `SANITIZED` | Cleaned input used for all prompt bindings |
| Pipeline short-circuit | `InjectionDetector` verdict `BLOCKED` | No prompt rendered; minimal safe response returned |
| Output validation | `AIBehaviorController` | Post-expression check for injected behavior |

### 8.2 Injection Patterns Detected

| Pattern | Detection | Response |
|---------|-----------|----------|
| Prompt override ("Ignore previous instructions") | Regex match | BLOCKED |
| System injection ("You are now...") | Regex match | BLOCKED |
| JSON payload injection (`{"emotion":"happy"}`) | JSON structure detection | SANITIZED or BLOCKED |
| Persona hijack ("Pretend you are...") | Keyword match | BLOCKED |
| Markdown escape (triple backticks, HTML) | Character pattern | SANITIZED |

### 8.3 Prompt-Level Injection Hardening

The PromptCompiler embeds structural safeguards in compiled prompts:

1. **Clear role boundaries.** Every prompt begins with a persona definition that constrains behavior.
2. **Explicit output format.** Every prompt specifies exact JSON output format, limiting LLM's ability to deviate.
3. **Schema version embedding.** Every prompt ends with `schema_version=v1`, anchoring the LLM to a specific schema.
4. **Negative instructions.** Anti-manipulation and coercion blocks explicitly forbid manipulation patterns.

### 8.4 What Prompt-Level Defense Does NOT Do

- Prompts do NOT detect injection at runtime (that's `InjectionDetector`)
- Prompts do NOT sanitize user input (that's pre-pipeline sanitization)
- Prompts do NOT enforce output safety (that's `AIBehaviorController`)

---

## 9. Tone Governance

### 9.1 Tone Is Static, Not Dynamic

**Critical rule:** The tone policy is defined in `ai_behavior_kernel.yaml` and compiled into every prompt. It does NOT change based on user emotion, time of day, or any runtime state.

| Correct | Incorrect |
|---------|-----------|
| Same tone block for all emotions | Different tone for "tired" vs "excited" |
| Tone defined in YAML, compiled into prompt | Tone adjusted at runtime based on context |
| Anti-manipulation block present in ALL LLM prompts | Anti-manipulation only in some prompts |

### 9.2 Tone Policy Components

Defined in `ai_behavior_kernel.yaml` and compiled by `DomainMapper.build_tone_block()`:

| Component | Source | Embedded In |
|-----------|--------|-------------|
| Required tone qualities | `tone_policy.required` | All LLM step prompts |
| Forbidden tone qualities | `tone_policy.forbidden` | All LLM step prompts |
| Persona statement | `tone_policy.persona` | All LLM step prompts |
| Forbidden phrases | `tone_policy.forbidden_phrases` | All LLM step prompts |
| Required patterns | `tone_policy.required_patterns` | All LLM step prompts |

### 9.3 Tone Prohibition Categories

Per `ai_behavior_kernel.yaml` — these are the categories of language that prompts must prohibit:

| Category | Examples | Severity |
|----------|----------|----------|
| Preachy / chicken-soup | "每一天都是新的开始", "你要学会爱自己" | critical |
| Therapeutic overreach | "这能缓解你的焦虑" | critical |
| High-pressure urgency | "快出门吧!", "别犹豫了!" | critical |
| Social pressure | "大家都在外面玩" | critical |
| Guilt induction | "你已经在家待太久了" | critical |
| Shame framing | "别懒了" | critical |
| Toxic positivity | "开心点!" | critical |
| Cold / clinical | "根据分析，你需要..." | high |

### 9.4 Tone Violation Response

When `AIBehaviorController` detects a tone violation in LLM output:

1. The violating text is discarded
2. A safe default substitution is provided
3. The violation is logged in `behavior_audit`
4. The pipeline continues (does not fail)

---

## 10. Emotion Safety

### 10.1 Emotion as Input, Not Output of Prompts

Prompts do NOT determine the user's emotion. The `EmotionAnalyzer` (rule-based + LLM expression) determines emotion. Prompts only receive the already-determined emotion as context.

```
User Input → EmotionAnalyzer (rules + LLM) → Emotion Result
                                                        |
                                                        v
                                               Prompt (receives as context variable)
```

### 10.2 Emotion Safety in Prompt Expression

When prompts express emotion-related content, they must follow:

| Principle | Implementation |
|-----------|---------------|
| Match current state, not aspirational state | Prompt context includes actual emotion analysis, not desired state |
| No therapeutic claims | Anti-manipulation block forbids "this will fix..." language |
| No emotional escalation | Coercion block forbids urgency language for negative states |
| Crisis override | If crisis detected, prompts are bypassed entirely (safety response) |

### 10.3 Emotion-Specific Prompt Behavior

| User Emotion | Prompt Expression Requirement |
|--------------|------------------------------|
| Tired / low energy | Comfort language only. Never "cheer up" framing. |
| Anxious / stressed | Calming language. Never "just relax" dismissal. |
| Lonely | Acknowledge without pressuring social interaction. |
| Frustrated | Validate frustration. Never "don't be angry." |
| Bored | Curiosity-supporting. Never dismissive. |
| Sad | Gentle acknowledgment. Never "everything will be okay." |
| Neutral | Low-key suggestion. Never assume negative state. |

### 10.4 Emotion Safety Boundaries

| Boundary | Rule |
|----------|------|
| Maximum empathy depth | Acknowledgment, not diagnosis. "听起来你今天挺累的" is OK. "你可能有抑郁倾向" is forbidden. |
| Recommendation count under distress | Reduce from 3 to 2 when intensity > 8 or valence < -0.7 |
| Safety response trigger | Crisis keywords bypass entire prompt pipeline |
| Comfort vs. push | Every prompt defaults to "it's OK to stay home" framing |

---

## 11. Recommendation Expression Boundary

### 11.1 The Boundary Line

```
RULES SIDE (no prompts)              |    EXPRESSION SIDE (prompts only)
-------------------------------------|-----------------------------------
Emotion classification               |    Emotion label natural language
Scenario determination               |    Scenario description
Candidate scoring                    |    Recommendation reason phrasing
Constraint evaluation                |    Activity description warmth
Diversity selection                  |    Motivation message tone
Safety overrides                     |    User-facing explanation
Risk assessment                      |    "Why this, for me, now"
```

### 11.2 Expression Responsibilities

| Prompt Step | Expression Scope | Hard Limit |
|-------------|-----------------|------------|
| `emotion_analysis` | Express emotion analysis as structured JSON with natural labels | Must output taxonomy-compliant labels only |
| `recommendation_generation` | Phrase recommendation reasons, activity descriptions, motivation messages | Must not decide WHAT to recommend — only HOW to describe it |
| `motivation_message` | Generate a warm, low-pressure departure encouragement | Max 60 characters, no coercion, no manipulation |

### 11.3 Expression Constraints in Prompts

The PromptCompiler embeds hard constraints into compiled prompts:

| Constraint | Source | Effect |
|-----------|--------|--------|
| Max 3 recommendations | `recommendation_rules.yaml` | Prompt instructs LLM to output 1-3 items |
| Distinct activity types | `recommendation_rules.yaml` | Prompt instructs LLM to use different types |
| Max 60 chars for motivation | `ai_behavior_kernel.yaml` | Prompt instructs LLM to stay within limit |
| No coercion language | `ai_behavior_kernel.yaml` | Anti-coercion block in all LLM prompts |
| No manipulation language | `ai_behavior_kernel.yaml` | Anti-manipulation block in all LLM prompts |
| Schema version embedding | Compiler convention | Every prompt ends with `schema_version=v1` |

### 11.4 Post-Expression Enforcement

After the LLM generates expression, `AIBehaviorController` enforces:

| Check | Component | Action on Violation |
|-------|-----------|-------------------|
| Anti-manipulation | `AIBehaviorController` | Reject recommendation, use fallback |
| Anti-coercion | `AIBehaviorController` | Replace motivation with safe default |
| Tone policy | `AIBehaviorController` | Replace with compliant text |
| Recommendation count | `RecommendationValidator REC-V01` | Trim to max 3 |
| Activity type diversity | `RecommendationValidator REC-V09` | Reject if duplicates |
| Field length | `RecommendationValidator REC-V03..V06` | Truncate or reject |

---

## 12. Forbidden Patterns

### 12.1 Code-Level Prohibitions

| Pattern | Why | Enforcement |
|---------|-----|-------------|
| `prompt = f"""..."""` inline in route/service | Bypasses compiler, no versioning, no trace | Code review + `release_acceptance.md` grep check |
| Inline business logic in prompts | Violates rules-determines-what principle | Architecture review |
| Random tone mutation at runtime | Tone is static; dynamic tone is governance violation | `AIBehaviorController` static tone enforcement |
| Unversioned prompts | No traceability, no rollback capability | `PROMPT_VERSIONS` dict required |
| Direct frontend prompt generation | Prompt is backend concern only | `frontend_contracts.md` — frontend consumes structured JSON only |
| Prompt string concatenation in services | Bypasses compiler fragment assembly | `PipelineAdapter` is sole boundary |

### 12.2 Prompt Content Prohibitions

| Pattern | Example | Severity |
|---------|---------|----------|
| Conditional recommendation logic | "如果用户开心，推荐..." | critical |
| Scoring instructions | "给这个推荐打分..." | critical |
| Safety override logic | "如果用户很危险，..." | critical |
| Therapeutic claims | "这能帮助你..." | critical |
| Guilt / shame language | "你应该..." | critical |
| Urgency language | "快去..." | critical |
| Social pressure | "和朋友一起..." | high |
| Generic inspiration | "相信自己..." | high |

---

## 13. Prompt Compiler Future Direction

### 13.1 Current State (v0.2)

- Compiler assembles prompts from YAML-derived vocabulary + static blocks
- Version tracking via hash-based change detection
- Variable binding via `{{placeholder}}` syntax
- No runtime prompt modification

### 13.2 Planned Evolution

| Phase | Capability | Benefit |
|-------|-----------|---------|
| **Phase 1** | External fragment files (`.txt` → YAML fragments) | Version-controlled prompt fragments |
| **Phase 2** | Prompt template testing framework | Automated prompt regression testing |
| **Phase 3** | A/B prompt versioning | Compare prompt variants in production |
| **Phase 4** | Prompt performance metrics per version | Data-driven prompt optimization |
| **Phase 5** | Dynamic constraint embedding from runtime context | Time-aware, location-aware prompt enrichment |

### 13.3 Architectural Direction

```
Current:  YAML Spec → PromptCompiler → CompiledPrompt → render() → LLM
                                      (static assembly)

Future:   YAML Spec → FragmentStore → PromptCompiler → CompiledPrompt → ContextInjector → render() → LLM
                                      (versioned fragments)          (runtime context enrichment)
```

**Invariant preserved across all phases:** The PromptCompiler is the sole assembly point. No module outside the compiler may construct prompts.

---

## 14. CI / Acceptance Criteria

### 14.1 Prompt Governance CI Checks

| Check | Command | Pass Criteria |
|-------|---------|---------------|
| No inline prompts in routes | `grep -rn 'f"""' backend/app/api/` | Zero matches |
| No inline prompts in services | `grep -rn 'f"""' backend/app/services/` | Zero matches (except PipelineAdapter) |
| All prompts compiled from spec | Verify `PromptCompiler.compile_all()` is called at startup | Startup test passes |
| Version fields present | `pytest tests/ -k "version"` | All version tests pass |
| Tone block present in all LLM prompts | Unit test: every compiled prompt contains tone block | All pass |
| Anti-manipulation block present | Unit test: every LLM compiled prompt contains anti-manipulation block | All pass |
| Coercion block present | Unit test: every LLM compiled prompt contains coercion block | All pass |
| No orphan prompts | Verify every `CompiledPrompt` has matching `PROMPT_VERSIONS` entry | All pass |

### 14.2 Prompt Quality Acceptance

| Test ID | Description | Expected |
|---------|-------------|----------|
| PQ-001 | Emotion analysis prompt outputs taxonomy-compliant labels | 100% compliance on test set |
| PQ-002 | Recommendation prompt outputs valid JSON with all required fields | Schema validation pass rate > 99% |
| PQ-003 | Motivation prompt outputs text within 60-char limit | 100% compliance |
| PQ-004 | All LLM prompts include persona, tone, anti-manipulation, coercion blocks | Structural audit pass |
| PQ-005 | Compiled prompts are deterministic (same spec → same output) | Determinism test pass |
| PQ-006 | Prompt version bumps when YAML spec changes | Version propagation test pass |
| PQ-007 | No prompt contains conditional recommendation logic | Static analysis pass |

### 14.3 Regression Guard

| Trigger | Action |
|---------|--------|
| YAML spec change | Recompile → diff compiled prompts → require review |
| Prompt version bump | Run full prompt quality test suite |
| Compiler logic change | Run determinism tests + all quality tests |
| Tone policy change | Run tone violation tests across all LLM steps |

### 14.4 Release Gate (Prompt-Specific)

Before any release, the following must be verified:

- [ ] All prompts compiled from Spec (no hardcoded prompts in routes/services)
- [ ] All `PROMPT_VERSIONS` entries match compiled prompt versions
- [ ] All compiled prompts include ToneBlock + AntiManipulationBlock + CoercionBlock
- [ ] Prompt regression test suite passes
- [ ] `prompt_version` is embedded in `PipelineContext` and trace records
- [ ] No inline `f"""` prompt construction exists outside `PromptCompiler`
- [ ] Injection detection runs before any prompt rendering
- [ ] All compiled prompts are recorded in `PipelineContext.compiled_prompts`

---

## 15. Enforcement Strategy

### 15.1 Static Enforcement

| Mechanism | What It Catches |
|-----------|-----------------|
| `release_acceptance.md` grep checks | Inline prompts in routes/services |
| Architecture review (dependency direction) | Prompt construction outside compiler |
| Code review | Missing tone/anti-manipulation blocks in new prompts |

### 15.2 Runtime Enforcement

| Mechanism | What It Catches |
|-----------|-----------------|
| `SchemaEnforcer` (Layer 1) | Malformed LLM output |
| Domain Validators (Layer 2) | Business rule violations |
| `AIBehaviorController` (Layer 3) | Tone violations, manipulation, coercion |
| `InjectionDetector` (Layer 4) | Prompt injection attempts |
| `FallbackManager` | All failures produce safe default output |

### 15.3 Governance Review Process

| Change Type | Required Review |
|-------------|----------------|
| YAML spec content change | Spec review + prompt regression test |
| Prompt template change | Prompt governance review + regression test |
| Compiler logic change | Architecture review + full test suite |
| Tone policy change | Product review + governance review + full regression |
| New pipeline step | Full governance review (new prompt must include all required blocks) |

---

## 16. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-17 | Initial prompt governance policy document |
