# Runtime Boundary

> Authority: Derived from `OpenSpec/project.md` §2 (Product Boundaries), §3.1 (Rule + LLM Hybrid), §7 (Governance Principles)
> Document type: System Boundary Control Surface — Anti-Drift Specification
> Governs: All modules in `backend/app/`
> Depends on: `runtime_governance.md`, `pipeline_boundaries.md`, `runtime_contracts.md`
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the hard system boundaries of the Go Now AI Runtime. Every module, data flow, and dependency is classified as ALLOWED or FORBIDDEN. This document is the **primary anti-drift control** — its purpose is to ensure that as the codebase grows, architectural violations are caught at design time, not production time.

**Drift is the enemy.** Without explicit boundaries, LLM calls will creep into controllers, business logic will leak into prompts, and validation will be bypassed "just this once." This document prevents that.

---

## 1. Runtime Layered Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     ZONE A: Frontend                             │
│  React 19 · TypeScript · Zustand · TailwindCSS · Framer Motion  │
│                                                                  │
│  Owns: UI rendering, user interaction, state management          │
│  May call: Backend API only (via apiService.ts)                  │
│  MUST NOT: Import Gemini API, construct prompts, call LLM       │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP (JSON)
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     ZONE B: API Layer                            │
│  backend/app/api/                                                │
│                                                                  │
│  Owns: Request routing, response serialization                   │
│  May call: Service layer only                                    │
│  MUST NOT: Import spec/, ai/, prompts/, call LLM, build prompts │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     ZONE C: Service Layer                        │
│  backend/app/services/                                           │
│                                                                  │
│  Owns: Business orchestration, DB operations, session mgmt       │
│  May call: PipelineAdapter (sole entry), repositories            │
│  MUST NOT: Import spec/, ai/, prompts/, call LLM, build prompts │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              ZONE D: PipelineAdapter (The Boundary)              │
│  backend/app/services/ (or backend/app/ai/)                     │
│                                                                  │
│  Owns: THE ONLY module that crosses spec/application boundary   │
│  May call: SpecBoundAIPipeline, SpecRegistry, models/, db/      │
│  MUST NOT: Construct prompts directly, bypass pipeline          │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     ZONE E: Spec Layer (AI Runtime)              │
│  backend/app/spec/                                               │
│                                                                  │
│  Owns: Pipeline execution, step logic, validation, enforcement  │
│  Sub-zones:                                                     │
│    E1: core/     — Registry, taxonomy, YAML loading             │
│    E2: runtime/  — Pipeline, StepExecutor, Context               │
│    E3: compiler/ — Prompt compilation, schema compilation        │
│    E4: enforcement/ — Validators, SchemaEnforcer, Injection     │
│    E5: contracts/ — Frozen API boundary types                    │
│    E6: emotion/  — Emotion analysis rules                        │
│    E7: recommendation/ — Scenario, recommendation, motivation    │
│                                                                  │
│  May call: GeminiClient (via StepExecutor only)                  │
│  MUST NOT: Import models/, db/, api/, services/, schemas/        │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     ZONE F: Infrastructure                       │
│  backend/app/ai/ (GeminiClient)                                  │
│  backend/app/db/ (Database)                                      │
│  backend/app/models/ (ORM models)                                │
│                                                                  │
│  Owns: External API calls, DB connections, ORM mapping           │
│  May call: External APIs (Gemini, weather), database             │
│  MUST NOT: Import spec/, contain business logic, build prompts  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Dependency Direction Rules

### 2.1 Allowed Dependencies

| From Zone | To Zone | Allowed | Condition |
|-----------|---------|---------|-----------|
| A (Frontend) | B (API) | YES | HTTP only |
| B (API) | C (Service) | YES | Via service interface |
| B (API) | D (PipelineAdapter) | NO | Must go through Service |
| C (Service) | D (PipelineAdapter) | YES | Sole AI entry point |
| C (Service) | F (Infrastructure) | YES | Via repositories |
| D (PipelineAdapter) | E (Spec) | YES | Sole cross-boundary module |
| D (PipelineAdapter) | F (Infrastructure) | YES | For DB writes (traces) |
| E (Spec) | F (GeminiClient) | YES | Via StepExecutor only |
| E (Spec) | F (Database) | NO | Spec layer never touches DB |
| E (Spec) | C (Service) | NO | Spec never imports service |
| E (Spec) | B (API) | NO | Spec never imports API |
| E (Spec) | A (Frontend) | NO | Spec never imports frontend |
| F (Infrastructure) | E (Spec) | NO | Infrastructure never imports spec |
| F (Infrastructure) | C (Service) | NO | Infrastructure never imports service |

### 2.2 Dependency Invariant

```
A → B → C → D → E → F

Direction is STRICTLY downward. No upward imports. No lateral imports.
```

**MUST NOT:** Any module in a higher zone import from a lower zone's internals.

**MUST NOT:** Any circular imports exist across the entire dependency graph.

### 2.3 Forbidden Dependency Patterns

| Pattern | Example | Why Forbidden |
|---------|---------|---------------|
| API → Spec | `from app.spec.runtime import ...` in route handler | Leaks AI internals to HTTP layer |
| Service → Spec | `from app.spec.compiler import PromptCompiler` in service | Bypasses PipelineAdapter boundary |
| Spec → Service | `from app.services.session_service import ...` in step executor | Circular dependency, breaks isolation |
| Spec → Models | `from app.models.user import User` in validator | Spec layer must not access DB |
| Frontend → Gemini | `import { GoogleGenerativeAI }` in React component | Bypasses entire backend |
| Infrastructure → Spec | `from app.spec.core.registry import SpecRegistry` in db/ module | Infrastructure must not know about AI |
| Any → API | `from app.api.routes import ...` anywhere | API is leaf node, never imported |

---

## 3. LLM Access Boundary

### 3.1 Who May Call the LLM

| Module | May Call LLM? | Condition |
|--------|--------------|-----------|
| `StepExecutor` | YES | Only via `GeminiClient.execute()` |
| `SpecBoundAIPipeline` | NO | Orchestrates steps, never calls LLM directly |
| `PipelineAdapter` | NO | Constructs context, never calls LLM directly |
| `EmotionAnalyzer` | NO | Provides rules to StepExecutor, LLM called by StepExecutor |
| `ScenarioReasoner` | NO | Provides rules, not LLM calls |
| `RecommendationEngine` | NO | Provides scoring, not LLM calls |
| `MotivationGenerator` | NO | Provides prompt input, not LLM calls |
| `PromptCompiler` | NO | Compiles prompts, never sends them |
| `SchemaEnforcer` | NO | Validates output, never generates it |
| `AIBehaviorController` | NO | Audits output, never generates it |
| `InjectionDetector` | NO | Inspects input, never calls LLM |
| `FallbackManager` | NO | Provides deterministic defaults, never calls LLM |
| `GeminiClient` | YES | Infrastructure wrapper around Gemini API |
| Any `api/` module | NO | Never |
| Any `services/` module | NO | Never |
| Any `schemas/` module | NO | Never |
| Any `models/` module | NO | Never |

**The rule:** Exactly ONE module may initiate LLM calls — `StepExecutor` via `GeminiClient`. All other modules either prepare inputs for the LLM or process its outputs.

### 3.2 LLM Call Chain

```
StepExecutor.execute_step(step_name, context)
  │
  ├── 1. PromptCompiler.compile(step_name, context) → compiled_prompt
  │       (PromptCompiler never calls LLM)
  │
  ├── 2. GeminiClient.execute(compiled_prompt) → raw_output
  │       (GeminiClient is the ONLY LLM touchpoint)
  │
  ├── 3. SchemaEnforcer.enforce(step_name, raw_output) → validated_output
  │       (SchemaEnforcer never calls LLM)
  │
  ├── 4. Validator.validate(step_name, validated_output) → validation_result
  │       (Validators never call LLM)
  │
  └── 5. AIBehaviorController.audit(step_name, validated_output) → audit_result
          (BehaviorController never calls LLM)
```

**MUST NOT:** Any module other than `StepExecutor` + `GeminiClient` appear in this call chain.

---

## 4. Prompt Boundary

### 4.1 What May Enter a Prompt

| Data | Allowed in Prompt? | Condition |
|------|-------------------|-----------|
| `PipelineContext.sanitized_input` | YES | Sanitized user text only |
| `PipelineContext.emotion_analysis` | YES | As structured JSON block |
| `PipelineContext.scenario_result` | YES | As structured JSON block |
| `PipelineContext.recommendations` | YES | As structured JSON block (motivation step only) |
| YAML taxonomy data | YES | Compiled via `domain_mapper.py` |
| Tone instructions from `ai_behavior_kernel.yaml` | YES | Compiled via `domain_mapper.py` |
| Anti-manipulation instructions | YES | Compiled via `domain_mapper.py` |
| `PipelineContext.user_input` (raw) | NO | Must use `sanitized_input` |
| Database records | NO | No DB data in prompts |
| Other users' data | NO | No cross-user data |
| Internal system state | NO | No internal flags, versions, or config |
| Business logic decisions | NO | No "if user is X then recommend Y" in prompt |

### 4.2 Prompt Compilation Boundary

```
                    ┌───────────────────────────┐
                    │    PromptCompilationZone    │
                    │                             │
 YAML spec ──────→ │  domain_mapper.py           │ ──→ Compiled Prompt
 templates ──────→ │  prompt_compiler.py         │
 context data ───→ │  schema_compiler.py         │
                    │                             │
                    │  ONLY THIS ZONE MAY         │
                    │  ASSEMBLE PROMPT TEXT        │
                    └───────────────────────────┘
                              │
                              ▼
                    ┌───────────────────────────┐
                    │     PromptExecutionZone     │
                    │                             │
                    │  StepExecutor               │
                    │  GeminiClient               │
                    │                             │
                    │  THIS ZONE MAY SEND         │
                    │  BUT MAY NOT EDIT           │
                    └───────────────────────────┘
```

**MUST:** All prompts are assembled in the PromptCompilationZone.

**MUST NOT:** `StepExecutor` modify the compiled prompt before sending.

**MUST NOT:** Any module construct prompt strings via concatenation, f-strings, or inline templates.

### 4.3 Prompt Anti-patterns

| Anti-pattern | Detection | Response |
|-------------|-----------|----------|
| f-string prompt in Python code | `grep -r "f\".*你是一个" backend/` | Build failure |
| String concatenation prompt | `grep -r "\+ \"请" backend/` | Build failure |
| Inline template in service | `from string import Template` in services/ | Code review flag |
| Prompt in API route handler | Any template syntax in `api/` | Build failure |
| Direct Gemini call from non-StepExecutor | `import google.generativeai` outside `ai/` | Build failure |

---

## 5. Validation Boundary

### 5.1 Validation Ownership

| Validator | Owns | May Modify Output? | May Reject Output? |
|-----------|------|-------------------|-------------------|
| `SchemaEnforcer` | JSON structure | YES (repair) | YES (→ fallback) |
| `EmotionValidator` | Emotion taxonomy compliance | YES (clamp) | YES (→ fallback) |
| `ScenarioValidator` | Scenario type compliance | YES (clamp) | YES (→ fallback) |
| `RecommendationValidator` | Recommendation constraints | YES (truncate) | YES (→ fallback) |
| `MotivationValidator` | Motivation safety | NO | YES (→ safe default) |
| `AIBehaviorController` | Tone, manipulation, coercion | NO | YES (→ fallback/safe default) |
| `InjectionDetector` | Input safety | YES (sanitize) | YES (→ short-circuit) |

### 5.2 Validation Invariant

```
LLM Output → SchemaEnforcer → DomainValidator → BehaviorAudit → Accepted Output
     │              │                │                  │
     │         Repair possible   Clamp possible    Reject only
     │              │                │                  │
     └──── On failure: Level 3 Fallback ────────────────┘
```

**MUST:** Every LLM output passes ALL applicable validation layers before reaching the response.

**MUST NOT:** Any module skip validation by calling `model_validate()` directly without going through `SchemaEnforcer`.

**MUST NOT:** Any module accept LLM output without behavior audit.

---

## 6. Recommendation Engine Boundary

### 6.1 The Core Rule

```
┌──────────────────────────────────────────────────┐
│          RECOMMENDATION DECISION BOUNDARY         │
│                                                    │
│  Rules Zone (Deterministic)                        │
│  ┌──────────────────────────────────────────┐     │
│  │  ConstraintGate    → What is feasible?    │     │
│  │  CandidateScorer   → What matches?        │     │
│  │  DiversitySelector → What is varied?       │     │
│  │                                               │     │
│  │  OUTPUT: Ranked candidate list              │     │
│  │  (activity_type, location_type, scores)      │     │
│  └──────────────────┬───────────────────────┘     │
│                     │                              │
│  ═══════════════════╪══════════════════════════   │
│  BOUNDARY: Rules decide WHAT │ LLM decides HOW    │
│  ═══════════════════╪══════════════════════════   │
│                     │                              │
│  LLM Zone (Generative)                            │
│  ┌──────────────────┴───────────────────────┐     │
│  │  PromptCompiler  → Assemble expression     │     │
│  │  GeminiClient    → Generate text           │     │
│  │  BehaviorAudit   → Safety check            │     │
│  │                                               │     │
│  │  OUTPUT: Natural language expression        │     │
│  │  (reason, description, motivation)           │     │
│  └──────────────────────────────────────────┘     │
│                                                    │
└──────────────────────────────────────────────────┘
```

### 6.2 What Rules Own

| Decision | Owner | Data |
|----------|-------|------|
| Which activity types are candidates | `ConstraintGate` | Emotion + constraints |
| Which candidates survive filtering | `ConstraintGate` | Hard/soft constraints |
| How candidates are scored | `CandidateScorer` | Emotion match, cost, diversity |
| Which 1-3 candidates are selected | `DiversitySelector` | Scored candidates |
| What strategy was used | `DiversitySelector` | Selection metadata |

### 6.3 What LLM Owns

| Decision | Owner | Input |
|----------|-------|-------|
| How to describe the activity | LLM | Selected candidate + emotion |
| How to explain the reason | LLM | Candidate + emotion + context |
| How to phrase motivation | LLM | All prior outputs |
| Tone and warmth of expression | LLM | Prompt instructions |

### 6.4 What LLM Must NOT Own

| Decision | Why Forbidden |
|----------|--------------|
| Which activity types to recommend | Violates "rules decide what" |
| How many recommendations to return | Constrained by REC-V01/V02 |
| Whether to include a recommendation | Determined by scoring threshold |
| What location to suggest | Determined by constraint gate |
| Whether the user should go out | User decides, never the LLM |

---

## 7. Data Flow Boundaries

### 7.1 Structured Data Flow

```
User Input (string)
  │
  ▼ PipelineAdapter.sanitize()
Sanitized Input (string)
  │
  ▼ Step 1: Emotion Analysis
Emotion Analysis (dict: primary_emotion, intensity, confidence, ...)
  │  STRUCTURED — Pydantic validated
  │
  ▼ Step 2: Scenario Reasoning
Scenario Result (dict: scenario_type, strategy, time_context, ...)
  │  STRUCTURED — Pydantic validated
  │
  ▼ Step 3: Recommendation
Recommendations (list[dict]: title, reason, activity_type, ...)
  │  STRUCTURED — Pydantic validated
  │
  ▼ Step 4: Motivation
Motivation Message (string, max 60 chars)
  │  STRUCTURED — validated, audited
  │
  ▼ PipelineResult → PipelineResultContract (frozen)
API Response (JSON)
  │  STRUCTURED — immutable contract
  │
  ▼ Frontend
UI Display
```

**MUST:** Every arrow in this flow passes through a validator.

**MUST NOT:** Any step produce unstructured natural language as its primary output. All step outputs are structured JSON. Only the final `motivation_message` and recommendation text fields are natural language — and they are bounded by length, tone, and safety constraints.

### 7.2 Data Mutation Rules

| Zone | May Mutate | May Read |
|------|-----------|----------|
| A (Frontend) | Local UI state | API responses |
| B (API) | Nothing (stateless) | Request body |
| C (Service) | DB records, PipelineContext (pre-pipeline) | DB records, user data |
| D (PipelineAdapter) | PipelineContext (threaded) | Request data, DB (for trace writes) |
| E (Spec) | PipelineContext fields (per step) | PipelineContext, YAML specs |
| F (Infrastructure) | DB records, external API state | Nothing from E |

**MUST NOT:** Spec layer (Zone E) mutate DB records, API responses, or service state.

**MUST NOT:** Service layer (Zone C) mutate PipelineContext after passing it to PipelineAdapter.

---

## 8. Frontend-AI Runtime Boundary

### 8.1 Frontend Responsibilities

| Allowed | Forbidden |
|---------|-----------|
| Render API response | Construct AI prompts |
| Display emotion analysis | Call Gemini API directly |
| Display recommendations | Process user input through AI |
| Display motivation message | Make recommendation decisions |
| Send user input to backend API | Import any AI/ML library |
| Show loading states | Construct scenario rules |
| Handle error responses | Access PipelineContext |
| Display version metadata | Access SpecRegistry |

### 8.2 API Contract Boundary

```
Frontend                              Backend
  │                                      │
  │  POST /api/session/analyze           │
  │  { "session_id": "...",             │
  │    "user_input": "今天有点累" }       │
  │  ──────────────────────────────────→ │
  │                                      │
  │                          AI Pipeline executes
  │                                      │
  │  { "session_id": "...",             │
  │    "emotion_analysis": {...},        │
  │    "recommendations": [...],         │
  │    "motivation_message": "...",      │
  │    "schema_version": "v1" }          │
  │  ←────────────────────────────────── │
  │                                      │
```

**MUST:** Frontend sends ONLY `session_id` + `user_input`. All AI processing is backend-only.

**MUST NOT:** Frontend include any pre-processed AI data, emotion hints, or recommendation preferences in the request (P1 — personalization will add optional fields later).

---

## 9. Trace Boundary

### 9.1 What Gets Traced

| Data | Traced? | Location |
|------|---------|----------|
| Compiled prompt | YES | `input_payload.compiled_prompt` |
| Sanitized user input | YES | `input_payload.user_input` |
| Raw LLM output | YES | `output_payload.raw_output` |
| Validated output | YES | `output_payload.validated_output` |
| Fallback status | YES | `output_payload.fallback_used` |
| Step latency | YES | `latency_ms` |
| Version metadata | YES | `spec_version`, `prompt_version`, `runtime_version` |
| Behavior audit result | YES | `output_payload.behavior_audit` |
| Validation violations | YES | `output_payload.validation_result` |
| Raw (unsanitized) user input | NO | Privacy — must not persist |
| Database records read | NO | Internal only |
| API keys / secrets | NO | Security |

### 9.2 Trace Invariants

| Invariant | Statement |
|-----------|-----------|
| TR-INV-01 | Trace writes are append-only (no UPDATE, no DELETE) |
| TR-INV-02 | Trace failure never blocks pipeline response |
| TR-INV-03 | Trace data never reaches frontend |
| TR-INV-04 | Trace records carry all three version dimensions |
| TR-INV-05 | Every step produces exactly one trace record |

---

## 10. Single Source of Truth Rules

| Domain | Single Source | Location | Must Not Be Duplicated |
|--------|-------------|----------|----------------------|
| Emotion taxonomy | `emotion_taxonomy.yaml` | `spec/core/` | No hardcoded emotion lists in Python |
| Scenario rules | `scenario_rules.yaml` | `spec/core/` | No hardcoded scenario maps in Python |
| Recommendation constraints | `recommendation_rules.yaml` | `spec/core/` | No hardcoded limits in validators |
| AI behavior rules | `ai_behavior_kernel.yaml` | `spec/core/` | No hardcoded phrases in behavior controller |
| Prompt templates | `prompts/*.txt` | `app/prompts/` | No inline prompts in Python |
| Version numbers | `config.py` | `core/` | No hardcoded versions elsewhere |
| Runtime contracts | `spec/contracts/*.py` | `spec/contracts/` | No duplicate type definitions |
| API contracts | `schemas/session.py` | `schemas/` | No duplicate response types |

**MUST:** When a value appears in both YAML and Python code, the YAML is authoritative and Python must read from `SpecRegistry`.

**MUST NOT:** Any module maintain its own copy of taxonomy data, constraint values, or behavior rules.

---

## 11. Boundary Enforcement Strategy

### 11.1 Static Enforcement

| Check | Method | Frequency |
|-------|--------|-----------|
| No LLM imports outside `ai/` and `spec/` | `grep -r "generativelanguage\|google.generativeai" backend/ --include="*.py"` excluding `ai/` and `spec/` | CI per commit |
| No GeminiClient usage outside StepExecutor | `grep -r "GeminiClient" backend/ --include="*.py"` — only `step_executor.py` and test files | CI per commit |
| No service → spec imports | `grep -r "from app.spec" backend/app/services/` — must return nothing | CI per commit |
| No spec → service imports | `grep -r "from app.services" backend/app/spec/` — must return nothing | CI per commit |
| No spec → model imports | `grep -r "from app.models" backend/app/spec/` — must return nothing | CI per commit |
| No API → spec imports | `grep -r "from app.spec" backend/app/api/` — must return nothing | CI per commit |
| No inline prompts | `grep -rP '""".*你是一个\|""".*You are' backend/app/ --include="*.py"` — must return nothing | CI per commit |
| No f-string prompts | `grep -rP 'f".*请.*分析\|f".*Please.*analyze' backend/app/ --include="*.py"` — must return nothing | CI per commit |

### 11.2 Runtime Enforcement

| Check | Method | Response |
|-------|--------|----------|
| Validation results populated | `PipelineContext.validation_results` non-empty per step | Alert if empty |
| Behavior audit executed | `StepResult.behavior_audit` non-null for motivation/recommendation | Alert if null |
| Fallback flag recorded | `PipelineContext.fallback_used` populated per step | Alert if missing |
| Version fields embedded | `PipelineContext.spec_version` non-empty | Pipeline fails if missing |

### 11.3 Architectural Enforcement

| Rule | Enforcement |
|------|-------------|
| PipelineAdapter is sole entry point | Only PipelineAdapter imports from both `spec/` and `models/` — enforced by import grep |
| SpecBoundAIPipeline is sole pipeline executor | Only it calls StepExecutor — enforced by import grep |
| Spec layer has no DB access | No `sqlalchemy` imports in `spec/` — enforced by import grep |
| Frontend has no AI imports | No `generativelanguage` in frontend — enforced by import grep |

---

## 12. CI Tests for Boundary Verification

### 12.1 Required CI Checks

| Test ID | Check | Command | Failure |
|---------|-------|---------|---------|
| BND-001 | No frontend Gemini usage | `grep -r "generativelanguage" go_now_frontend/src/` | Build failure |
| BND-002 | No service → spec imports | `grep -r "from app.spec" backend/app/services/` | Build failure |
| BND-003 | No spec → service imports | `grep -r "from app.services" backend/app/spec/` | Build failure |
| BND-004 | No spec → model imports | `grep -r "from app.models" backend/app/spec/` | Build failure |
| BND-005 | No spec → DB imports | `grep -r "from app.db\|import sqlalchemy" backend/app/spec/` | Build failure |
| BND-006 | No API → spec imports | `grep -r "from app.spec" backend/app/api/` | Build failure |
| BND-007 | No API → service AI logic | `grep -r "GeminiClient\|StepExecutor\|PromptCompiler" backend/app/api/` | Build failure |
| BND-008 | No inline prompts | `grep -rP '""".*你是一个' backend/app/ --include="*.py"` | Build failure |
| BND-009 | No f-string prompts | `grep -rP 'f".*请' backend/app/ --include="*.py"` | Build failure |
| BND-010 | Sole LLM entry point | `grep -r "GeminiClient" backend/app/ --include="*.py"` — only `step_executor.py` | Build failure |
| BND-011 | No duplicate taxonomy | `find backend/ -name "emotion_taxonomy*" -not -path "*/spec/core/*"` | Build failure |
| BND-012 | SpecRegistry is single source | Unit test: verify `SpecRegistry` loads all YAML, no hardcoded alternatives | Test failure |
| BND-013 | PipelineAdapter sole boundary | `grep -r "from app.spec.*from app.models\|from app.models.*from app.spec" backend/app/` — only PipelineAdapter | Build failure |
| BND-014 | Version fields present | Test: `PipelineContext` created with all three versions | Test failure |
| BND-015 | Frozen contracts immutable | Test: attempt mutation of frozen dataclass, expect `FrozenInstanceError` | Test failure |

### 12.2 CI Pipeline Integration

```yaml
# Example CI step (GitHub Actions / similar)
boundary-checks:
  runs-on: ubuntu-latest
  steps:
    - name: Verify no frontend AI imports
      run: grep -r "generativelanguage" go_now_frontend/src/ && exit 1 || echo "PASS"

    - name: Verify no service→spec imports
      run: grep -r "from app.spec" backend/app/services/ && exit 1 || echo "PASS"

    - name: Verify no spec→service imports
      run: grep -r "from app.services" backend/app/spec/ && exit 1 || echo "PASS"

    - name: Verify no spec→model imports
      run: grep -r "from app.models" backend/app/spec/ && exit 1 || echo "PASS"

    - name: Verify sole LLM entry point
      run: grep -rl "GeminiClient" backend/app/ --include="*.py" | grep -v step_executor | grep -v test && exit 1 || echo "PASS"

    - name: Verify no inline prompts
      run: grep -rP '""".*你是一个' backend/app/ --include="*.py" && exit 1 || echo "PASS"
```

---

## 13. Boundary Violation Response

| Severity | Example | Response |
|----------|---------|----------|
| CRITICAL | Frontend calls Gemini API directly | Immediate rollback, hotfix |
| HIGH | Service imports from spec layer | Build failure, must fix before merge |
| HIGH | Spec layer imports from models/ | Build failure, must fix before merge |
| MEDIUM | Inline prompt in Python code | Build failure, refactor to .txt file |
| MEDIUM | Duplicate taxonomy in Python | Deprecation warning, must migrate to YAML |
| LOW | Unused import across boundary | Lint warning, fix in next PR |

---

## 14. Future Boundary Extensions

| Extension | When | Boundary Change |
|-----------|------|----------------|
| Weather API integration | P2 | New module in Zone F (Infrastructure). Spec layer reads weather data via PipelineAdapter context, never calls API directly. |
| Location database | P2 | New module in Zone F. RecommendationEngine reads via PipelineAdapter-injected context. |
| User preference model | P3 | New module in Zone C (Service). PipelineAdapter receives preferences as context input. Spec layer never queries user DB directly. |
| Multi-modal input (voice, image) | P3 | New preprocessing in Zone C. Converts to text before entering pipeline. Spec layer receives only text. |

---

## 15. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial runtime boundary specification |
