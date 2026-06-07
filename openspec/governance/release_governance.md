# Release Governance

> Authority: Derived from `OpenSpec/project.md` §11 (Development Methodology)
> Document type: Release Gate Control Surface
> Governs: All releases, all runtime components
> Depends on: ALL governance documents in this directory
> Version: v2 | Last updated: 2026-05-17

---

## 0. Purpose

Defines the mandatory criteria that must ALL pass before any release. This is the final gate. No release proceeds without all criteria met.

---

## 1. Release Gate Principle

**All criteria are mandatory. No exceptions. No manual override without documented justification and sign-off.**

A release is blocked if ANY criterion below is unchecked. "Mostly passing" is not passing.

---

## 1.1 MVP Gate vs. Full Gate

The release gate is split into two tiers:

| Gate | Scope | When Required |
|------|-------|---------------|
| **MVP Gate** | Core runtime safety + architecture integrity + test suite | Every release |
| **Full Gate** | Complete governance compliance including all unimplemented P1/P2 components | Production release (after MVP validation) |

Items in the **Full Gate** are documented governance requirements that are NOT yet implemented. They block production release but do NOT block MVP validation releases.

---

## 2. Mandatory Criteria — MVP Gate

### 2.1 Test Suite

| Criterion | Scope | Verification |
|-----------|-------|-------------|
| All unit tests pass | `pytest tests/unit/ -v` | Exit code 0 |
| All contract tests pass | `pytest tests/contract/ -v` | Exit code 0 |
| All spec validation tests pass | `pytest tests/spec/ -v` | Exit code 0 |
| All integration tests pass | `pytest tests/integration/ -v` | Exit code 0 |
| All E2E tests pass | `pytest tests/e2e/ -v` | Exit code 0 |

### 2.2 Architecture Integrity

| Criterion | Verification | Command |
|-----------|-------------|---------|
| No frontend Gemini usage | `grep -r "generativelanguage" go_now_frontend/src/` returns nothing | Automated |
| No duplicated emotion taxonomy | `find backend/ -name "emotion_taxonomy*" -not -path "*/spec/core/*"` returns nothing | Automated |
| No service-level AI logic | `grep -r "GeminiClient\|StepExecutor\|PromptCompiler" backend/app/api/ backend/app/services/` returns nothing except PipelineAdapter | Automated |
| `SpecBoundAIPipeline` is sole AI entry point | Same grep as above | Automated |
| No inline prompts in code | `grep -rP '""".*你是一个' backend/app/` returns nothing (except prompt files) | Automated |

### 2.3 Runtime Contracts

| Criterion | Verification |
|-----------|-------------|
| All runtime outputs include `schema_version` | Schema test |
| Frozen dataclasses in `spec/contracts/` are stable | Contract test |
| No mutable internal types in API response | Contract test |

### 2.4 Fallback Coverage

| Criterion | Verification |
|-----------|-------------|
| Fallback works for LLM timeout | Timeout simulation test |
| Fallback works for malformed JSON | Malformed output test |
| Fallback works for injection detection | Injection test |
| Fallback works for behavior violation | Coercion test |
| `get_minimal_response()` returns valid response | Unit test |
| `fallback_used` flag set in context | Assertion test |

### 2.5 Validation Coverage

| Criterion | Verification |
|-----------|-------------|
| Layer 1 schema validations enforced | Schema enforcement test |
| Layer 2 domain validators active (EMO-*, SCENE-*, REC-*, MOT-*) | Validator test |
| Layer 3 behavior audits active | Behavior audit test |
| Layer 4 injection detection operational | Injection test |

### 2.6 Deployment Readiness

| Criterion | Verification |
|-----------|-------------|
| `APP_VERSION` updated in `core/config.py` | Config check |
| No stale dependencies in requirements files | `pip check` |
| `SPEC_VERSION` matches current YAML content | Hash check |
| Database migrations up to date | `alembic current` |
| All environment variables documented | Config review |

---

## 3. Mandatory Criteria — Full Gate (Production)

These criteria require components that are documented in governance specs but NOT yet implemented. They block production release.

### 3.1 Safety Components (from recommendation_safety.md)

| Criterion | Governing Doc | Status |
|-----------|--------------|--------|
| Crisis detection operational | recommendation_safety.md §2 | NOT coded — P1 Roadmap |
| Constraint gate active | recommendation_safety.md §3 | NOT coded — P1 Roadmap |
| Candidate scoring deterministic | recommendation_safety.md §4 | NOT coded — P1 Roadmap |
| Diversity selection active | recommendation_safety.md §5 | NOT coded — P2 Roadmap |
| Night-time safety filter active | recommendation_safety.md §6.3 | NOT coded — P2 Roadmap |

### 3.2 Behavior Components (from ai_behavior_policy.md)

| Criterion | Governing Doc | Status |
|-----------|--------------|--------|
| Prohibition pattern matching coded | ai_behavior_policy.md §5.1 | NOT coded — P1 |
| Reason quality audit coded | ai_behavior_policy.md §5.2 | NOT coded — P1 |
| `strategy_used` field validated | ai_behavior_policy.md §5.3 | NOT coded — P1 |

### 3.3 Observability Components (from observability_governance.md)

| Criterion | Governing Doc | Status |
|-----------|--------------|--------|
| ContextVar propagation active | observability_governance.md OBS-07 | NOT coded — P1 |
| Post-release monitoring alerts | release_governance.md §5 | NOT coded — P2 |

### 3.4 Governance Compliance

| Criterion | Verification |
|-----------|-------------|
| No governance rule documented-only without code-ification plan | Governance review |
| All `MUST NOT` rules in governance docs have corresponding test | Governance-to-test mapping |
| `OpenSpec/governance/` docs are consistent with code | Manual review |

---

## 4. Governance-to-Test Mapping

Every governance rule MUST have a corresponding test. This mapping ensures governance is enforceable.

| Governance Document | Rule Category | Test Category | Status |
|--------------------|--------------|---------------|--------|
| `validation_governance.md` | EMO-V01 through EMO-V06 | `tests/spec/test_emotion_validation.py` | Partial |
| `validation_governance.md` | SCENE-V01 through SCENE-V04 | `tests/spec/test_scenario_validation.py` | Partial |
| `validation_governance.md` | REC-V01 through REC-V09 | `tests/spec/test_recommendation_validation.py` | Partial |
| `validation_governance.md` | MOT-V01 through MOT-V03 | `tests/spec/test_motivation_validation.py` | Partial |
| `ai_behavior_policy.md` | Tone forbidden phrases | `tests/spec/test_behavior_audit.py` | Partial |
| `ai_behavior_policy.md` | Anti-manipulation rules | `tests/spec/test_behavior_audit.py` | Partial |
| `ai_behavior_policy.md` | Prohibition pattern matching | **NO TEST** | NOT coded — Full Gate |
| `ai_behavior_policy.md` | Reason quality audit | **NO TEST** | NOT coded — Full Gate |
| `fallback_governance.md` | L3 fallback per step | `tests/spec/test_fallback.py` | Partial |
| `fallback_governance.md` | L4 minimal response | `tests/spec/test_fallback.py` | Partial |
| `recommendation_safety.md` | Crisis detection | **NO TEST** | NOT coded — Full Gate |
| `recommendation_safety.md` | Constraint gate | **NO TEST** | NOT coded — Full Gate |
| `recommendation_safety.md` | Candidate scoring | **NO TEST** | NOT coded — Full Gate |
| `recommendation_safety.md` | Diversity selection | **NO TEST** | NOT coded — Full Gate |
| `recommendation_safety.md` | Night-time safety | **NO TEST** | NOT coded — Full Gate |
| `prompt_governance.md` | Prompt structure requirements | **NO TEST** | NOT coded |
| `prompt_governance.md` | Inline prompt detection | **NO TEST** | NOT coded |
| `schema_versioning.md` | Version embedding | `tests/spec/test_versioning.py` | Partial |
| `observability_governance.md` | Trace recording | Trace tests | Coded |

---

## 5. Release Process

### 5.1 Pre-Release Checklist

```
MVP Gate:
1. All tests pass (§2.1)
2. Architecture integrity verified (§2.2)
3. Runtime contracts stable (§2.3)
4. Fallback coverage complete (§2.4)
5. Validation coverage complete (§2.5)
6. Deployment readiness confirmed (§2.6)

Full Gate (Production only):
7. Safety components operational (§3.1)
8. Behavior components complete (§3.2)
9. Observability components active (§3.3)
10. Governance compliance verified (§3.4)
```

### 5.2 Release Verification Commands

```bash
# Full test suite
pytest tests/ -v

# Architecture integrity
grep -r "generativelanguage" go_now_frontend/src/    # must return nothing
find backend/ -name "emotion_taxonomy*" -not -path "*/spec/core/*"  # must return nothing
grep -r "GeminiClient\|StepExecutor\|PromptCompiler" backend/app/api/ backend/app/services/  # nothing except PipelineAdapter

# Version checks
pytest tests/ -k "version" -v

# Fallback coverage
pytest tests/ -k "fallback" -v

# Validation coverage
pytest tests/ -k "validation" -v

# Trace coverage
pytest tests/ -k "trace" -v
```

### 5.3 Release Gate Decision

| Outcome | Action |
|---------|--------|
| ALL MVP Gate criteria pass | MVP release proceeds |
| ANY MVP Gate criterion fails | Release blocked. Fix required. Re-run full checklist. |
| Full Gate criteria incomplete | Production release blocked. MVP release may proceed with documented justification. |
| Criterion is N/A (feature not yet implemented) | Document as N/A with justification. Must not be left blank. |

---

## 6. Post-Release Monitoring

| Metric | Source | Alert Threshold |
|--------|--------|----------------|
| Error rate | API monitoring | > 1% in 1 hour |
| Fallback activation rate | `fallback_used` counts | > 10% in 1 hour |
| P99 latency | `step_latencies_ms` | > 5000ms |
| Behavior audit rejection rate | `BehaviorAuditResult.passed = False` | > 2% in 1 hour |
| Injection block rate | `BLOCKED` verdict counts | Spike detection |

---

## 7. Must Not

| Prohibition | Rationale |
|-------------|-----------|
| MUST NOT release with any test failure | All tests are mandatory |
| MUST NOT release with unchecked MVP Gate compliance | MVP Gate is mandatory for all releases |
| MUST NOT skip release checklist items for "small changes" | All changes affect the system |
| MUST NOT manually override release gate without documented justification | Audit trail requirement |
| MUST NOT release without version bump if runtime behavior changed | Version consistency |
| MUST NOT skip Full Gate for production releases | Production safety requires full governance |

---

## 8. Code-ification Status

| Component | Status |
|-----------|--------|
| Release checklist documentation | This document |
| Architecture integrity grep checks | Documented as shell commands |
| Governance-to-test mapping | Documented in §4 |
| Automated release gate (CI/CD) | **NOT implemented** — requires CI pipeline |
| Post-release monitoring alerts | **NOT implemented** (P2) |

---

## 9. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial release governance specification |
| v2 | 2026-05-17 | Split release gate into MVP Gate + Full Gate. Reclassified unimplemented P1/P2 components as Full Gate items. |
