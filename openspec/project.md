# Go Now — Runtime Constitution

> **Document type:** Runtime Constitution (运行时宪法)
> **Authority level:** Single Source of Truth — all governance documents derive from this.
> **Version:** v1
> **Last updated:** 2026-05-16

---

## 0. What This Document Is

This is the **constitution** of the Go Now AI runtime. It is not a README, not a product pitch, and not a technical tutorial. It is the authoritative governance document that every spec, validator, prompt, and runtime component must conform to.

Every governance document in `backend/app/spec/governance/` answers to this constitution. When a conflict arises between this document and any downstream spec, **this document wins**.

**Scope:** This document governs the AI pipeline, not the frontend UI or business operations. Frontend and business concerns are downstream consumers.

---

## 1. Product Definition

### 1.1 What Go Now Is

Go Now is an **emotion-to-action AI product**. It takes a user's emotional state as input and produces a low-friction path to a real-world activity as output.

**Core transformation:**

```
Emotional inertia → Structured option → User-initiated action
```

### 1.2 What Go Now Is Not

| Go Now Is | Go Now Is Not |
|-----------|---------------|
| An emotion-aware decision assistant | A chatbot or conversational AI |
| A recommendation engine | A map or navigation tool |
| A low-pressure companion | A life coach or therapist |
| An AI lifestyle product | A general-purpose AI assistant |

### 1.3 Core Value Proposition

1. **Reduce decision pressure.** The user is stuck. We make the next step obvious and small.
2. **Provide emotional recognition.** The user feels unseen. We reflect their state accurately.
3. **Enable real-world action.** The user stays home. We lower the threshold to leave.
4. **Preserve autonomy.** The user decides. We propose.

### 1.4 User Promise

> "When you don't know where to go, I understand how you feel, and I have a small suggestion — only if you want it."

---

## 2. Product Boundaries

### 2.1 System Boundaries

```
┌─────────────────────────────────────────────────┐
│                  Go Now System                   │
│                                                  │
│  User Input ──→ AI Pipeline ──→ Recommendation  │
│                   │                              │
│              ┌────┴────┐                         │
│              │ Rules   │  (emotion, scenario,    │
│              │ Engine  │   constraints, safety)  │
│              └────┬────┘                         │
│                   │                              │
│              ┌────┴────┐                         │
│              │ LLM     │  (expression only:      │
│              │ Layer   │   reasons, motivation)  │
│              └─────────┘                         │
│                                                  │
└─────────────────────────────────────────────────┘
         │                              │
         v                              v
   Frontend UI              External APIs
   (consumer)               (weather, maps)
```

**Hard boundary:** The AI pipeline is the system boundary. Everything inside is governed by this constitution. The frontend is a consumer of structured output — it does not participate in AI decision-making.

### 2.2 What This System Does NOT Do

| Prohibition | Rationale |
|-------------|-----------|
| Provide therapy or diagnosis | We are not a medical device |
| Make decisions FOR the user | We propose; the user chooses |
| Track user across sessions without consent | Privacy-first, no surveillance |
| Generate free-form natural language as primary output | All output is structured |
| Bypass safety constraints for "better UX" | Safety is non-negotiable |
| Use the user's data for third-party purposes | Data stays within system boundary |

---

## 3. AI Runtime Principles

### 3.1 Rule + LLM Hybrid Architecture

This is the foundational architectural principle. Every module must conform.

**The rule:** Rules decide **what**. LLM decides **how to say it**.

| Decision Layer | Method | Trust Level |
|----------------|--------|-------------|
| What emotion the user is feeling | Rules (keyword matching + LLM augmentation) | High — rules are primary |
| What scenario applies | Rules (mapping table + time context) | High — deterministic |
| What constraints apply | Rules (hard gates) | Highest — never bypassed |
| Which candidates to recommend | Rules (scoring + filtering) | High — auditable |
| How to express the recommendation | LLM (prompted, constrained) | Medium — audited post-generation |
| How to motivate the user | LLM (prompted, constrained) | Medium — audited post-generation |

**Prohibition:** The LLM must never be the sole decision-maker for WHAT to recommend. The LLM generates language; the rules generate decisions.

### 3.2 Structured AI Output

All AI output is structured JSON. No exceptions.

**Rationale:** Structured output enables validation, audit, fallback, and programmatic reasoning. Free-form text is not machine-readable and cannot be safety-checked.

**Every output must contain:**
- All fields defined in the step's Pydantic schema
- A `schema_version` field for compatibility tracking
- No fields beyond the schema (extra fields are stripped)

### 3.3 Deterministic Fallback

Every pipeline step must have a rule-based fallback that produces schema-valid output without any LLM call.

**Fallback hierarchy:**
1. LLM execution (primary)
2. Schema repair (malformed LLM output)
3. Rule-based fallback (deterministic defaults)
4. Minimal safe response (last resort)

**Invariant:** The system never returns an error to the user when a fallback can produce a valid response.

### 3.4 Traceability

Every AI decision must be traceable from input to output.

**Trace requirements:**
- Every pipeline request gets a unique `trace_id`
- Every step records: input, output, latency, fallback status
- Version metadata (`spec_version`, `prompt_version`, `runtime_version`) embedded in every output
- Trace data is append-only — never mutated after write
- Trace failure never blocks pipeline execution

### 3.5 Observability

The system must be observable without impacting performance.

**Observability stack:**
- Structured logging (structlog) for pipeline lifecycle events
- `AIReasoningTrace` append-only table for detailed step records
- `ContextVar` propagation for request-scoped metadata
- Performance metrics: per-step latency, fallback rates, error rates

**Invariant:** Observability infrastructure failures never crash the pipeline.

---

## 4. Recommendation Principles

> Full specification: `backend/app/spec/governance/recommendation_principles.md`

### 4.1 Core Philosophy

Recommendations are ranked by **emotional safety**, not novelty, popularity, or commercial interest.

**Priority order:**
1. Emotional safety — no recommendation worsens the user's state
2. Emotional match — activity aligns with current emotion and energy
3. Constraint compliance — fits time, weather, location, budget
4. Decision simplicity — lower cost = higher rank
5. Activity diversity — variety across the result set

### 4.2 Recommendation Pipeline

```
Emotion → Constraints → Candidate Filtering → Scoring → Diversity → LLM Expression → Audit → Response
```

**Critical invariant:** The LLM appears only at the Expression stage. It does not decide what to recommend — only how to phrase it.

### 4.3 Absolute Prohibitions

| Category | Examples |
|----------|----------|
| High stimulation | Extreme activities for anxious/tired users |
| High decision cost | Multi-step itineraries, complex logistics |
| Social pressure | "Everyone is doing this!", group-activity defaults |
| Emotional manipulation | Guilt, shame, urgency, toxic positivity |
| Preachy language | Generic inspiration, unsolicited life advice |

### 4.4 Safety Response

When safety constraints override the normal pipeline:
- Crisis detected → Supportive message + crisis resources, no recommendations
- All candidates eliminated → Minimal safe suggestion
- Extreme fatigue → Comfort and rest, not activity

---

## 5. Prompt Principles

### 5.1 Prompt Management

| Rule | Enforcement |
|------|-------------|
| All prompts are standalone files in `backend/app/prompts/` | No inline prompts in code |
| Prompts are versioned and compiled by `PromptCompiler` | `prompt_version` in every output |
| Prompts use template variables (`{{variable}}`) | No string concatenation in code |
| Prompt changes trigger version bumps | `SpecRegistry` hash detection |

### 5.2 Prompt Tone

Every prompt must enforce these tone requirements:

| Required | Forbidden |
|----------|-----------|
| Warm, gentle, companionable | Clinical, therapeutic, diagnostic |
| Suggestive framing ("也许可以...") | Imperative framing ("你应该...") |
| Emotionally aware | Emotionally dismissive |
| Concise | Overly detailed, preachy |
| Respectful of user agency | Presumptive or commanding |

### 5.3 Prompt Structure

Every prompt must contain:
1. **Role definition** — who the AI is in this context
2. **Task definition** — what the AI must produce
3. **Output format** — exact JSON schema (no prose alternatives)
4. **Constraints** — what the AI must NOT do
5. **Context variables** — `{{emotion_analysis}}`, `{{scenario}}`, etc.
6. **Schema version** — embedded `schema_version=v1`

### 5.4 Anti-patterns

| Anti-pattern | Why It's Forbidden |
|-------------|-------------------|
| Prompt contains business logic | Business logic belongs in rules, not prompts |
| Prompt asks LLM to self-validate | Validation is the validator's job, not the LLM's |
| Prompt uses vague instructions | Ambiguity produces inconsistent output |
| Prompt lacks output schema | LLM cannot reliably produce structured output without explicit schema |
| Prompt contains user-facing language that bypasses audit | All user-facing text passes through behavior audit |

---

## 6. Validation Principles

> Full specification: `backend/app/spec/governance/validation_policy.md`

### 6.1 Four-Layer Validation

| Layer | Component | Purpose |
|-------|-----------|---------|
| Layer 1 | `SchemaEnforcer` | JSON parsing, repair, field filtering, Pydantic validation |
| Layer 2 | Domain validators (`EmotionValidator`, `RecommendationValidator`, etc.) | Business rule enforcement |
| Layer 3 | `AIBehaviorController` | Semantic safety: manipulation, coercion, tone |
| Layer 4 | `InjectionDetector` | Pre-pipeline input safety gate |

### 6.2 Validation Invariants

- **No silent drops.** Every violation is recorded with severity, rule ID, and description.
- **Severity-based handling.** `error` → block step, trigger fallback. `warning` → auto-correct, continue.
- **Audit trail.** All validation results stored in `PipelineContext.validation_results`.
- **Layer 4 is first.** Injection detection runs before any pipeline step.

### 6.3 Validator Responsibility

| Validator | Governs | Document |
|-----------|---------|----------|
| `EmotionValidator` | Emotion taxonomy compliance, intensity range, confidence range | `validation_policy.md` |
| `ScenarioValidator` | Scenario type validity, time context, confidence range | `validation_policy.md` |
| `RecommendationValidator` | Item count, field lengths, activity type validity, diversity | `validation_policy.md` |
| `MotivationValidator` | Length, coercion patterns, forbidden phrases | `validation_policy.md` |
| `AIBehaviorController` | Anti-manipulation, anti-coercion, tone policy | `validation_policy.md` |
| `InjectionDetector` | Prompt injection, system injection, persona hijack | `validation_policy.md` |

---

## 7. Governance Principles

### 7.1 Document Hierarchy

```
OpenSpec/project.md                          ← Constitution (Single Source of Truth)
  │
  ├── OpenSpec/governance/                   ← Governance Control Surfaces (Runtime Specifications)
  │     ├── runtime_governance.md            (P1 — Governance layer architecture & execution order)
  │     ├── runtime_boundary.md              (P1 — System boundaries, dependency rules, anti-drift)
  │     ├── ai_behavior_policy.md            (P1 — AI tone, anti-manipulation, coercion enforcement)
  │     ├── prompt_governance.md             (P1 — Prompt lifecycle, compilation, drift detection)
  │     ├── validation_governance.md         (P1 — 4-layer validation rule set, 30+ coded rules)
  │     ├── fallback_governance.md           (P1 — 4-level degradation chain, trigger conditions)
  │     ├── schema_versioning.md             (P1 — 3-dimension versioning, bump rules, propagation)
  │     ├── observability_governance.md      (P1 — Trace schema, ContextVar, structured logging)
  │     ├── recommendation_safety.md         (P1 — Crisis detection, constraint gate, scoring, safety)
  │     └── release_governance.md            (P1 — Release gate checklist, governance-to-test mapping)
  │
  ├── backend/app/spec/governance/           ← Runtime Implementation Specs (types, boundaries, contracts)
  │     ├── recommendation_principles.md     (P1 — Recommendation engine runtime principles)
  │     ├── validation_policy.md             (P1 — Validator implementation details)
  │     ├── fallback_policy.md               (P1 — Fallback implementation details)
  │     ├── runtime_contracts.md             (P1 — Type hierarchy: PipelineContext, StepResult, etc.)
  │     ├── pipeline_boundaries.md           (P1 — Step semantics, PipelineAdapter boundary)
  │     ├── spec_versioning.md               (P1 — Version dimension implementation)
  │     ├── observability.md                 (P1 — Trace model, structured logging implementation)
  │     ├── frontend_contracts.md            (P1 — API contract with frontend)
  │     ├── release_acceptance.md            (P1 — Release checklist with verification commands)
  │     ├── emotion_taxonomy.md              (P2 — MISSING, see §10)
  │     ├── scenario_governance.md           (P2 — MISSING, see §10)
  │     ├── safety_policy.md                (P2 — Partially covered by OpenSpec/governance/recommendation_safety.md)
  │     └── privacy_policy.md               (P2 — MISSING, see §10)
  │
  └── backend/app/spec/core/                 ← Runtime Source of Truth (YAML specs)
        ├── emotion_taxonomy.yaml
        ├── scenario_rules.yaml
        ├── recommendation_rules.yaml
        └── ai_behavior_kernel.yaml
```

**Layer responsibilities:**
- `OpenSpec/governance/` = **WHAT** the system must/must not do (control surfaces)
- `backend/app/spec/governance/` = **HOW** the system implements those controls (types, contracts)
- `backend/app/spec/core/` = **DATA** the system uses (YAML specs, single source of truth)

### 7.2 Reference Rule

Every governance document must declare its relationship to this constitution:

```markdown
> Authority: Derived from `OpenSpec/project.md` §[section number]
```

When a governance doc adds detail beyond this constitution, it is additive. When it contradicts this constitution, **this constitution wins**.

### 7.3 Versioning of Governance Documents

- This constitution is versioned independently (`v1`, `v2`, ...)
- Downstream governance docs inherit `schema_version` from their runtime artifacts, not from this document
- Changes to this constitution require explicit `Last updated` date bump

### 7.4 Amendment Process

1. Propose change with rationale
2. Check conflict with all downstream governance docs
3. Update this document with new `Last updated` date
4. Propagate required changes to affected downstream docs
5. Verify no governance doc contradicts the amendment

---

## 8. Safety Principles

### 8.1 Safety Hierarchy

Safety operates at three levels, each independent:

| Level | Scope | Enforcement | Failure |
|-------|-------|-------------|---------|
| Pre-pipeline | User input | `InjectionDetector` | Block or sanitize |
| In-pipeline | AI outputs | `AIBehaviorController` + validators | Reject, fallback |
| Post-pipeline | Final response | Behavior audit on motivation/recommendation | Replace with safe default |

### 8.2 Safety Invariants

- **Safety never degrades.** If a safety check fails, the system falls back to a safe default — never to a less-safe option.
- **Safety is not optional.** No feature flag, configuration, or runtime flag can disable safety checks.
- **Safety failures are logged.** Every safety intervention is recorded in trace data.
- **Crisis overrides everything.** If user input contains crisis signals, the recommendation pipeline is short-circuited.

### 8.3 Safety Response Templates

| Trigger | Response |
|---------|----------|
| Crisis/distress detected | Supportive message + crisis hotline (400-161-9995) |
| All candidates eliminated by safety | "现在也许不是出门的好时机，在家休息也完全没问题。" |
| Coercive output detected | Replace with safe default motivation |
| Manipulation detected | Reject recommendation, use rule-based fallback |
| Injection detected | Pipeline short-circuit, minimal safe response |

### 8.4 Emotional Safety Rules

| Rule | Implementation |
|------|---------------|
| No therapeutic claims | Prompts must not suggest the system treats mental health |
| No diagnostic language | AI must not label users with psychological terms |
| No emotional coercion | Output must not use guilt, shame, or pressure |
| No dismissal of user feelings | AI must acknowledge, not minimize, the user's state |
| No false urgency | Recommendations must not imply time pressure for emotional benefit |

---

## 9. Architecture Direction

### 9.1 Current Phase (P1):可信 MVP

**Goal:** Validate that users trust AI to decide "where should I go now?"

**Scope:**
- Single-request emotion → recommendation pipeline
- Rule + LLM hybrid with full fallback coverage
- Structured output with validation
- Traceability and observability
- No user state, no persistence, no personalization

### 9.2 Next Phase (P2): Location Intelligence

**Goal:** Replace generic activity types with real, emotion-tagged locations.

**Additions:**
- Location database with emotion-appropriate tags
- Weather API integration
- Distance/reachability filtering
- User feedback loop (accept/reject tracking)

### 9.3 Future Phase (P3): Personalization

**Goal:** Learn from user behavior to improve recommendations over time.

**Additions:**
- Lightweight preference model (implicit feedback only)
- User-defined preferences (opt-in, deletable)
- Recommendation diversity across sessions
- Long-term emotion pattern awareness

### 9.4 Architectural Invariant Across All Phases

```
Rules decide WHAT → LLM decides HOW to say it → Safety gates everything
```

This invariant holds at P1, P2, P3, and beyond. The system never becomes "fully LLM-driven."

---

## 10. Missing Governance (To Be Created)

The following governance documents are required but do not yet exist:

| Document | Purpose | Priority | Blocks | Status |
|----------|---------|----------|--------|--------|
| `emotion_taxonomy.md` | Canonical emotion definitions, categories, intensity ranges | P1 | Emotion validator accuracy | **Source of truth exists** in `spec/core/emotion_taxonomy.yaml`. Validator operates correctly from YAML. MD doc is supplementary documentation only |
| `scenario_governance.md` | Scenario type definitions, mapping rules, strategy selection | P1 | Scenario reasoning correctness | **Source of truth exists** in `spec/core/scenario_rules.yaml`. Rule engine operates correctly from YAML. MD doc is supplementary documentation only |
| `safety_policy.md` | Comprehensive safety rules beyond recommendation-specific | P1 | Safety invariant enforcement | Partially covered by `OpenSpec/governance/recommendation_safety.md` and `ai_behavior_policy.md`. Full coverage requires crisis detection (P1 Roadmap) |
| `privacy_policy.md` | Data collection, storage, retention, deletion, consent | P2 | User trust, legal compliance | MISSING |
| `location_governance.md` | Location tagging schema, emotion-location mapping, venue quality rules | P2 | Location intelligence phase | MISSING |
| `feedback_governance.md` | User feedback schema, acceptance/rejection tracking, preference model rules | P2 | Personalization phase | MISSING |

**Blocking relationship:** Emotion taxonomy and scenario governance validators operate directly from YAML files — the `.md` governance docs are documentation supplements, not runtime dependencies. Safety policy coverage requires crisis detection implementation (P1 Roadmap per release governance §3.1).

---

## 11. Development Methodology

### 11.1 Spec-Driven Development

Development follows this order:

```
1. Define governance principle (this constitution or downstream doc)
2. Define runtime contract (data types, schemas)
3. Implement rule-based logic (deterministic, testable)
4. Implement prompt (constrained, versioned)
5. Implement validator (enforces governance)
6. Implement fallback (covers failure modes)
7. Write tests (governance compliance, not just code correctness)
8. Write acceptance criteria (mapped to governance principles)
```

**Prohibition:** Writing code before governance is defined. If a principle cannot be stated clearly, the implementation will be unclear.

### 11.2 Acceptance Criteria Rule

Every feature or change must have acceptance criteria traceable to a governance principle:

```
Feature: "Add weather constraint to recommendation"
  → Governed by: recommendation_principles.md §Principle 3 (Constraint-first)
  → Acceptance: T-CONS-002 (Simulate heavy rain → no outdoor activities)
```

### 11.3 Code Quality Requirements

| Requirement | Standard |
|-------------|----------|
| Type annotations | All function signatures typed |
| Pydantic schemas | All data exchange through Pydantic models |
| Service layer | Business logic in services, not routes |
| Repository layer | Data access in repositories, not services |
| Module boundaries | No circular imports, strict dependency direction |
| Test coverage | All governance rules have corresponding test cases |

---

## 12. Reference Map

### 12.1 Documents That Reference This Constitution

| Document | Reference Section |
|----------|------------------|
| `recommendation_principles.md` | §4 (Recommendation Principles) |
| `validation_policy.md` | §6 (Validation Principles) |
| `fallback_policy.md` | §3.3 (Deterministic Fallback) |
| `runtime_contracts.md` | §3.1 (Rule + LLM Hybrid), §3.2 (Structured AI Output) |
| `pipeline_boundaries.md` | §3.1 (Rule + LLM Hybrid), §9.1 (Architecture Direction) |
| `spec_versioning.md` | §3.4 (Traceability) |
| `observability.md` | §3.5 (Observability) |
| `frontend_contracts.md` | §1 (Product Definition), §3.2 (Structured AI Output) |
| `release_acceptance.md` | §8 (Safety Principles), §11 (Development Methodology) |

### 12.2 Runtime Components and Their Governing Sections

| Component | Governed By |
|-----------|------------|
| `SpecBoundAIPipeline` | §3.1, §3.3, §9.1 |
| `StepExecutor` | §3.1, §3.3 |
| `EmotionAnalyzer` | §3.1, §6, §10 (emotion_taxonomy.md) |
| `ScenarioReasoner` | §3.1, §6, §10 (scenario_governance.md) |
| `RecommendationEngine` | §3.1, §4, §6 |
| `MotivationGenerator` | §4.3, §5.2, §8 |
| `AIBehaviorController` | §6, §8 |
| `InjectionDetector` | §8.1, §8.2 |
| `SchemaEnforcer` | §3.2, §6.1 |
| `PromptCompiler` | §5.1, §5.3 |
| `PipelineAdapter` | §3.4, §3.5 |
| `FallbackManager` | §3.3, §8.2 |

---

## 13. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial constitution — establishes all 12 sections |
| v1.1 | 2026-05-20 | Add Decision Integrity vocabulary (§14) |

---

## 14. Decision Integrity Vocabulary

> Added by `runtime-decision-integrity` change. These terms are frozen and must be used consistently across all governance, spec, and runtime documents.

| Term | Definition |
|------|-----------|
| **Decision Integrity** | The runtime's ability to declare how a recommendation was formed — which steps used LLM, which used fallback, and which were skipped. |
| **Degraded** | A pipeline step that used rule-based fallback instead of LLM execution. The step produced valid output, but not through the primary decision path. |
| **Full Degraded** | All pipeline steps used fallback. The recommendation was generated entirely from rule tables, not from LLM understanding of the user. |
| **Decision Source** | Per-step attribution of execution path: `"llm"` (primary), `"rule"` (fallback), or `"none"` (not attempted). |
| **Consumer Gap** | A system state where observability data is collected (in `PipelineContext`) but not consumed, exposed, or used for gate decisions. |
| **Behavioral Confidence** | (Future, P2) A learned estimation of how likely a recommendation is to drive user action, based on behavior history and feedback loops. Distinct from Decision Integrity. |
