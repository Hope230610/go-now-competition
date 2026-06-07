# Schema Versioning

> Authority: Derived from `OpenSpec/project.md` §3.4 (Traceability), §7 (Governance Principles)
> Document type: Version Control Surface
> Governs: `SpecRegistry`, `SchemaCompiler`, `PromptCompiler`, `config.py`
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the versioning system for every artifact in the AI pipeline. Versioning enables debugging, rollback, audit, and contract stability.

---

## 1. Version Dimensions

Three independent version dimensions track different aspects of the pipeline.

| Dimension | Source | Tracks | Format | Bumped When |
|-----------|--------|--------|--------|-------------|
| `spec_version` | `SPEC_VERSION` in `config.py` | YAML spec content | `"v1"`, `"v2"`, ... | Any YAML content change |
| `prompt_version` | `PROMPT_VERSIONS[step]` in `schema_compiler.py` | Compiled prompt identity | `"v1.2"`, `"v1.3"`, ... | Template or YAML change affecting that step |
| `runtime_version` | `RUNTIME_VERSION` in `config.py` | Pipeline execution code | `"0.2.0"`, `"0.3.0"`, ... | Any pipeline logic change |

---

## 2. Version Bump Propagation

```
YAML file modified
  │
  ▼
SpecRegistry detects change (SHA-256 hash comparison)
  │
  ▼
spec_version bumped (if hash differs from _spec_hashes)
  │
  ▼
PromptCompiler recompiles affected prompts
  │
  ▼
prompt_version bumped for affected steps
  │
  ▼
New versions embedded in PipelineContext
  │
  ▼
All subsequent pipeline outputs carry new versions
```

**MUST NOT:** `runtime_version` be bumped by YAML changes. It is bumped ONLY by code changes.

**MUST NOT:** `spec_version` be bumped without actual YAML content change (false positive from hash collision is handled by double-checking content).

---

## 3. Hash-Based Change Detection

### 3.1 Mechanism

`SpecRegistry` maintains `_spec_hashes: dict[str, str]` — mapping of spec file paths to SHA-256 hashes.

On each pipeline start (or spec reload):
1. Each YAML file is read and SHA-256 hashed.
2. If hash differs from `_spec_hashes[path]`, spec is marked dirty.
3. Dirty specs trigger recompilation and version bumps.
4. `_spec_hashes` updated with new hashes.

### 3.2 Hash Invariants

| Invariant | Statement |
|-----------|-----------|
| HASH-INV-01 | Same YAML content always produces same hash |
| HASH-INV-02 | Hash comparison is exact (no fuzzy matching) |
| HASH-INV-03 | Dirty spec triggers recompilation of ALL affected prompts |
| HASH-INV-04 | Hash state is per-process (not persisted across restarts) |

---

## 4. Version Embedding

Every pipeline output carries all three versions:

```json
{
  "schema_version": "v1",
  "runtime_version": "0.2.0",
  "prompt_version": "v1.2"
}
```

### 4.1 Embedding Rules

| Rule | Statement |
|------|-----------|
| VER-01 | All three versions appear in every `PipelineContext` |
| VER-02 | All three versions appear in every `PipelineResult` |
| VER-03 | All three versions appear in every API response |
| VER-04 | All three versions appear in every `AIReasoningTrace` record |
| VER-05 | Versions are set at construction and never mutated |

### 4.2 Version in API Response

The `AnalyzeResponse` schema includes `schema_version`. When full versioning is implemented, all three versions will appear in the response.

---

## 5. Schema Version Mapping

Each step has a schema version tracked independently:

| Step | Schema Version Source | Schema |
|------|----------------------|--------|
| `emotion_analysis` | Emotion output schema version | `EmotionAnalysisOutput` |
| `scenario_reasoning` | Scenario output schema version | `ScenarioOutput` |
| `recommendation` | Recommendation output schema version | `RecommendationOutput` |
| `motivation` | Motivation output schema version | `MotivationMessageOutput` |

---

## 6. Version Bump Rules

### 6.1 When to Bump `spec_version`

| Change Type | Bump? | Rationale |
|------------|-------|-----------|
| Add/remove emotion from taxonomy | Yes | Changes emotion analysis output |
| Add/remove scenario type | Yes | Changes scenario reasoning output |
| Change recommendation constraints | Yes | Changes recommendation validation |
| Change behavior kernel rules | Yes | Changes behavior audit output |
| Fix typo in YAML comment | No | No runtime effect |

### 6.2 When to Bump `prompt_version`

| Change Type | Bump? | Affected Steps |
|------------|-------|----------------|
| Template text change | Yes | The specific step using that template |
| YAML vocabulary change | Yes | Steps that reference that vocabulary |
| Compiler logic change | Yes | All affected steps |
| `domain_mapper.py` change | Yes | All steps using mapped vocabulary |

### 6.3 When to Bump `runtime_version`

| Change Type | Bump? | Rationale |
|------------|-------|-----------|
| Pipeline execution logic change | Yes | Changes runtime behavior |
| Step executor change | Yes | Changes step lifecycle |
| New validator added | Yes | Changes validation behavior |
| New fallback path added | Yes | Changes degradation behavior |
| Bug fix in existing step | Yes | Changes runtime behavior |
| Comment/doc change in Python | No | No runtime effect |
| Test-only change | No | No runtime effect |

---

## 7. Version Conflict Detection

| Scenario | Detection | Response |
|----------|-----------|----------|
| Frontend receives unknown `schema_version` | Frontend logs warning | Frontend ignores unknown fields |
| `prompt_version` mismatch between compiled and expected | Hash comparison | Recompile + bump |
| `runtime_version` stale after deploy | `config.py` vs actual code | Bump required before deploy |
| Trace record has mismatched versions | Trace analysis | Investigate pipeline state |

---

## 8. Must Not

| Prohibition | Rationale |
|-------------|-----------|
| MUST NOT bump versions without actual changes | Prevents unnecessary recompilation and trace noise |
| MUST NOT use floating-point version numbers | Integer or semver only, no rounding issues |
| MUST NOT allow version fields to be mutated after construction | Immutability guarantee for traceability |
| MUST NOT deploy without matching `APP_VERSION` and `RUNTIME_VERSION` | Version consistency across deployment |

---

## 9. Code-ification Status

| Component | Status |
|-----------|--------|
| `SpecRegistry` hash detection | Coded |
| `SPEC_VERSION`, `RUNTIME_VERSION` in `config.py` | Coded |
| `PROMPT_VERSIONS` in `schema_compiler.py` | Coded |
| Version embedding in `PipelineContext` | Coded |
| Version embedding in API response | Partial (only `schema_version`) |
| Version embedding in `AIReasoningTrace` | **NOT coded** (trace persistence not implemented) |
| Version conflict detection | **NOT coded** (P2) |

---

## 10. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial schema versioning specification |
