# Runtime Governance

> Authority: Derived from `OpenSpec/project.md` §3 (AI Runtime Principles), §7 (Governance Principles)
> Document type: Runtime Governance Specification — Master Control Surface
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

This document defines the **governance layer architecture** — how all governance controls connect, what order they execute in, and what happens when any control fails. It is the index and enforcement map for the entire governance system.

**This is not a summary of other documents.** It is the runtime control surface that orchestrates them.

---

## 1. Governance Layer Stack

Every user request passes through the following governance layers, in strict order. No layer may be skipped.

```
┌──────────────────────────────────────────────────────┐
│  Layer 0: Constitution (OpenSpec/project.md)         │
│  Static authority. All other layers derive from it.  │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 1: Pre-Pipeline Controls                      │
│  ┌─────────────────────┐  ┌──────────────────────┐  │
│  │ InjectionDetector   │  │ CrisisDetector       │  │
│  │ (injection_govern.) │  │ (recommendation_     │  │
│  │                     │  │  safety.md)          │  │
│  └─────────────────────┘  └──────────────────────┘  │
│  Verdict: SAFE / BLOCKED / SANITIZED / CRISIS        │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 2: Pipeline Execution Governance              │
│  ┌──────────────────────────────────────────────┐    │
│  │ pipeline_boundaries.md — step order, deps    │    │
│  │ runtime_contracts.md — type flow invariants  │    │
│  │ prompt_governance.md — prompt lifecycle      │    │
│  └──────────────────────────────────────────────┘    │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 3: Per-Step Output Governance                 │
│  ┌──────────────────┐ ┌─────────────────────────┐   │
│  │ validation_      │ │ ai_behavior_policy.md   │   │
│  │ governance.md    │ │ (tone, manipulation,    │   │
│  │ (schema, domain, │ │  coercion enforcement)  │   │
│  │  behavior)       │ │                         │   │
│  └──────────────────┘ └─────────────────────────┘   │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 4: Recommendation-Specific Controls           │
│  ┌──────────────────────────────────────────────┐    │
│  │ recommendation_safety.md                     │    │
│  │ (constraint gate, scoring, diversity,        │    │
│  │  prohibition patterns, safety filters)       │    │
│  └──────────────────────────────────────────────┘    │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 5: Degradation & Recovery                     │
│  ┌──────────────────────────────────────────────┐    │
│  │ fallback_governance.md                       │    │
│  │ (L1→L2→L3→L4 degradation chain)             │    │
│  └──────────────────────────────────────────────┘    │
└──────────────────────┬───────────────────────────────┘
                       │
┌──────────────────────v───────────────────────────────┐
│  Layer 6: Post-Pipeline Controls                     │
│  ┌──────────────────┐ ┌─────────────────────────┐   │
│  │ observability_   │ │ schema_versioning.md    │   │
│  │ governance.md    │ │ (version embedding,     │   │
│  │ (trace, log,     │ │  bump propagation)      │   │
│  │  metrics)        │ │                         │   │
│  └──────────────────┘ └─────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

---

## 2. Governance Execution Order

For a single request, controls execute in this order:

| Order | Control | Governance Document | Failure Behavior |
|-------|---------|--------------------|--------------------|
| 1 | Injection detection | `validation_governance.md` Layer 4 | BLOCKED → short-circuit. SANITIZED → cleaned input. |
| 2 | Crisis detection | `recommendation_safety.md` §2 | CRISIS → short-circuit with safety response. |
| 3 | Prompt compilation | `prompt_governance.md` | Compilation failure → Level 3 fallback. |
| 4 | Step execution (×4) | `runtime_governance.md` §3 (pipeline_boundaries) | Step failure → per-step fallback. |
| 5 | Schema validation (per step) | `validation_governance.md` Layer 1 | Parse failure → Level 3 fallback. |
| 6 | Domain validation (per step) | `validation_governance.md` Layer 2 | Error → block step, fallback. Warning → auto-correct. |
| 7 | Behavior audit (per step) | `ai_behavior_policy.md` | Critical violation → reject output, fallback. High → reject output, fallback. |
| 8 | Recommendation constraints | `recommendation_safety.md` §3 | Hard constraint fail → eliminate candidate. All eliminated → fallback. |
| 9 | Recommendation diversity | `recommendation_safety.md` §4 | Insufficient types → expand candidate pool or accept current set. |
| 10 | Fallback activation (if needed) | `fallback_governance.md` | Per degradation level. |
| 11 | Version embedding | `schema_versioning.md` | Version missing → inject from registry. |
| 12 | Trace recording | `observability_governance.md` | Trace failure → log warning, continue. |

---

## 3. Governance Control Invariants

These invariants hold for every request. Violation of any invariant is a system-level bug.

| Invariant | Statement | Enforcement |
|-----------|-----------|-------------|
| G-INV-01 | No governance layer is skippable | `SpecBoundAIPipeline` calls all layers; no optional flags |
| G-INV-02 | Governance failure never reaches the frontend | Every failure path terminates in a valid fallback response |
| G-INV-03 | Safety controls cannot be disabled at runtime | No feature flag, config, or env var can disable safety checks |
| G-INV-04 | Every governance intervention is logged | `validation_results`, `behavior_audit`, `fallback_used` recorded |
| G-INV-05 | Governance is order-independent for safety | Safety controls (crisis, injection, coercion) must fire regardless of prior layer failures |
| G-INV-06 | Constitution wins in conflicts | If any governance doc contradicts `project.md`, the constitution is authoritative |

---

## 4. Control Ownership Matrix

Each governance control has exactly one **owner** (the component that enforces it) and one **governing document** (the specification it implements).

| Control | Owner Component | Governing Document | Status |
|---------|----------------|-------------------|--------|
| Injection detection | `InjectionDetector` | `validation_governance.md` | Coded |
| Crisis detection | `CrisisDetector` (future) | `recommendation_safety.md` | Documented only |
| Prompt compilation | `PromptCompiler` | `prompt_governance.md` | Coded |
| Schema validation | `SchemaEnforcer` | `validation_governance.md` | Coded |
| Emotion validation | `EmotionValidator` | `validation_governance.md` | Coded |
| Scenario validation | `ScenarioValidator` | `validation_governance.md` | Coded |
| Recommendation validation | `RecommendationValidator` | `validation_governance.md` | Coded |
| Motivation validation | `MotivationValidator` | `validation_governance.md` | Coded |
| Behavior audit (emotion) | `AIBehaviorController` | `ai_behavior_policy.md` | Coded |
| Behavior audit (recommendation) | `AIBehaviorController` | `ai_behavior_policy.md` | Partial — missing prohibition pattern checks |
| Behavior audit (motivation) | `AIBehaviorController` | `ai_behavior_policy.md` | Coded |
| Constraint gate | `ConstraintGate` (future) | `recommendation_safety.md` | Documented only |
| Candidate scoring | `RecommendationEngine` (future) | `recommendation_safety.md` | Documented only |
| Diversity selection | `DiversitySelector` (future) | `recommendation_safety.md` | Documented only |
| Night-time safety filter | `SafetyFilter` (future) | `recommendation_safety.md` | Documented only |
| Fallback activation | `FallbackManager` | `fallback_governance.md` | Coded |
| Version embedding | `SchemaCompiler` | `schema_versioning.md` | Coded |
| Trace recording | `TraceRecorder` (future) | `observability_governance.md` | Documented only |

---

## 5. Governance Drift Detection

**Governance drift** occurs when code behavior diverges from governance specification.

| Drift Type | Detection Method | Response |
|-----------|-----------------|----------|
| New LLM call without governance | Static analysis: grep for direct `GeminiClient` usage outside `PipelineAdapter` | Build failure |
| Validator bypass | Runtime audit: `validation_results` must be non-empty for each step | Alert + investigation |
| Safety check missing | Periodic audit: compare control ownership matrix against actual code | Governance review |
| YAML constraint unused | `SpecRegistry` tracks constraint usage; flag unused constraints | Deprecation warning |
| Prompt drift | `prompt_version` hash comparison between compiled and expected | Recompile + bump |

---

## 6. Governance Document Dependencies

Each governance document declares its dependencies on other governance documents. These dependencies form a DAG (directed acyclic graph).

```
project.md (Constitution)
  ├── runtime_governance.md (this file)
  │     ├── pipeline_boundaries.md (backend)
  │     └── runtime_contracts.md (backend)
  ├── ai_behavior_policy.md
  │     ├── ai_behavior_kernel.yaml (spec/core)
  │     └── validation_governance.md
  ├── prompt_governance.md
  │     ├── prompt_compiler.py (spec/compiler)
  │     └── schema_versioning.md
  ├── validation_governance.md
  │     ├── schema_enforcer.py (spec/enforcement)
  │     └── validators.py (spec/enforcement)
  ├── fallback_governance.md
  │     ├── fallback_manager.py (spec/enforcement)
  │     └── validation_governance.md
  ├── schema_versioning.md
  │     ├── registry.py (spec/core)
  │     └── config.py (core)
  ├── observability_governance.md
  │     ├── trace model (models/ — future)
  │     └── runtime_contracts.md (backend)
  ├── recommendation_safety.md
  │     ├── recommendation_principles.md (backend)
  │     ├── ai_behavior_policy.md
  │     └── validation_governance.md
  └── release_governance.md
        └── ALL of the above
```

---

## 7. Amendment Process

When this governance layer needs to change:

1. **Propose** — State the change, its rationale, and which governance documents are affected.
2. **Impact analysis** — Map affected controls to owner components. List tests that must be added or updated.
3. **Constitutional check** — Verify the change does not contradict `OpenSpec/project.md`. If it does, the constitution must be amended first.
4. **Cascade update** — Update all affected downstream governance documents.
5. **Code-ification plan** — For any newly documented-only control, create a code-ification task.
6. **Version bump** — Update `Last updated` date. If the change affects runtime behavior, bump `runtime_version`.

---

## 8. Code-ification Requirements

The following controls are documented in governance specs but have no runtime implementation. They MUST be implemented before the system can be considered Production-grade.

| Priority | Control | Governing Document | Target Component | Blocks |
|----------|---------|-------------------|-----------------|--------|
| P0 | Crisis detection | `recommendation_safety.md` | `CrisisDetector` | Safety invariant |
| P0 | Constraint gate | `recommendation_safety.md` | `ConstraintGate` | Rules-decide-what invariant |
| P0 | Candidate scoring | `recommendation_safety.md` | `RecommendationEngine` | Rules-decide-what invariant |
| P1 | Diversity selection | `recommendation_safety.md` | `DiversitySelector` | Activity diversity |
| P1 | Night-time safety filter | `recommendation_safety.md` | `SafetyFilter` | Safety invariant |
| P1 | Prohibition pattern matching | `ai_behavior_policy.md` | `AIBehaviorController` | Anti-manipulation |
| P1 | Reason quality audit | `ai_behavior_policy.md` | `ReasonAuditor` | Explainability |
| P1 | Trace persistence | `observability_governance.md` | `TraceRecorder` | Observability |
| P1 | ContextVar propagation | `observability_governance.md` | `core/context.py` | Request-scoped metadata |
| P2 | Weather gate | `recommendation_safety.md` | `WeatherGate` (future) | Environmental suitability |
| P2 | Distance gate | `recommendation_safety.md` | `ProximityGate` (future) | Constraint compliance |
| P2 | Overwhelm detection | `recommendation_safety.md` | `OverwhelmDetector` (future) | Cognitive load reduction |

---

## 9. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial runtime governance specification |
