# Prompt Governance

> Authority: Derived from `OpenSpec/project.md` §5 (Prompt Principles), §3.1 (Rule + LLM Hybrid)
> Document type: Prompt Lifecycle Control Surface
> Governs: `PromptCompiler`, `domain_mapper.py`, all `backend/app/prompts/*.txt`
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the lifecycle, structure, drift-detection, and enforcement rules for every prompt in the system. Prompts are not "templates" — they are **compiled specifications** that execute AI behavior.

---

## 1. Prompt Lifecycle

Every prompt follows this lifecycle:

```
YAML Spec (source of truth)
  → PromptCompiler (compilation)
    → Compiled Prompt (runtime artifact)
      → LLM Call (execution)
        → Output (validated against schema)
          → Behavior Audit (tone/safety check)
```

**MUST NOT:** Any prompt exist outside this lifecycle. No inline prompts in code. No hardcoded prompt strings.

---

## 2. Prompt File Registry

| Prompt File | Step | Template Variables | Schema Output |
|-------------|------|-------------------|---------------|
| `emotion_analysis.txt` | Emotion Analysis | `{{user_input}}` | `EmotionAnalysisOutput` |
| `recommendation_generation.txt` | Recommendation | `{{emotion_analysis}}`, `{{scenario}}` | `RecommendationOutput` |
| `motivation_message.txt` | Motivation | `{{emotion_analysis}}`, `{{scenario}}`, `{{recommendations}}` | `MotivationMessageOutput` |

**MUST:** Every prompt file exists as a standalone `.txt` file in `backend/app/prompts/`.

**MUST NOT:** Prompts be defined as Python strings, f-strings, or inline constants.

---

## 3. Prompt Structure Requirements

Every prompt MUST contain, in order:

| Section | Purpose | Required |
|---------|---------|----------|
| Role definition | Who the AI is for this step | Yes |
| Task definition | What the AI must produce | Yes |
| Tone constraints | What the AI must NOT say | Yes |
| Output format | Exact JSON schema | Yes |
| Template variables | `{{variable}}` placeholders | Yes |
| Schema version | `schema_version=v1` | Yes |

**MUST NOT:** A prompt contain business logic (constraint filtering, scoring, candidate selection). Business logic belongs in rules, not prompts.

---

## 4. Prompt Compilation Rules

### 4.1 Compilation Sources

`PromptCompiler` compiles prompts from:

| Source | Purpose | Example |
|--------|---------|---------|
| `.txt` template | Base prompt structure | `emotion_analysis.txt` |
| YAML spec | Domain vocabulary, rules | `ai_behavior_kernel.yaml`, `emotion_taxonomy.yaml` |
| `domain_mapper.py` | Runtime vocabulary injection | Emotion enumeration, scenario enumeration, tone block |

### 4.2 Compilation Output

Each compiled prompt includes:

| Field | Description |
|-------|-------------|
| `compiled_text` | Final prompt string sent to LLM |
| `template_version` | Version of the `.txt` template |
| `yaml_version` | Version of the YAML spec used |
| `prompt_version` | Composite version (`PROMPT_VERSIONS[step]`) |

### 4.3 Compilation Invariants

| Invariant | Statement |
|-----------|-----------|
| PC-INV-01 | Same inputs always produce same compiled prompt (deterministic) |
| PC-INV-02 | Compiled prompt always contains `schema_version` |
| PC-INV-03 | Compiled prompt always contains exact output JSON schema |
| PC-INV-04 | Compiled prompt always contains anti-manipulation instructions from `ai_behavior_kernel.yaml` |
| PC-INV-05 | Template variable resolution is exhaustive (no unresolved `{{...}}` in output) |

---

## 5. Prompt Drift Detection

**Prompt drift** occurs when the compiled prompt diverges from the expected output due to spec changes, template edits, or compiler bugs.

### 5.1 Drift Detection Mechanism

| Detection | Method | Frequency |
|-----------|--------|-----------|
| Spec change drift | `SpecRegistry` SHA-256 hash comparison | Every pipeline start |
| Template change drift | `PROMPT_VERSIONS` dict comparison | Every pipeline start |
| Compiler logic drift | `RUNTIME_VERSION` bump required on compiler changes | On code change |
| Content drift (future) | Compare compiled prompt hash against baseline hash | Per-request |

### 5.2 Drift Response

| Drift Type | Response |
|-----------|----------|
| Spec hash mismatch | Recompile affected prompts, bump `prompt_version` |
| Template hash mismatch | Recompile, bump `prompt_version` |
| Compiler code change | Bump `RUNTIME_VERSION`, recompile all prompts |
| Unresolved template variable | `SchemaEnforcer` Level 2 repair: log error, use last-known-good compiled prompt |
| Compiled prompt missing `schema_version` | Auto-inject from `SpecRegistry` |

---

## 6. Prompt Versioning

### 6.1 Version Dimensions

| Dimension | Source | Tracks | Bumped When |
|-----------|--------|--------|-------------|
| `template_version` | `PROMPT_VERSIONS[step]` in `schema_compiler.py` | Template + compiler output | Template or YAML change |
| `schema_version` | `SPEC_VERSION` in `config.py` | YAML spec content | YAML content change |
| `prompt_version` | Composite | Full compiled prompt identity | Any of the above changes |

### 6.2 Version Embedding

Every compiled prompt carries its version in the output:

```json
{
  "prompt_version": "v1.2",
  "schema_version": "v1",
  "runtime_version": "0.2.0"
}
```

**MUST:** All three versions appear in every `PipelineContext` and `PipelineResult`.

---

## 7. Prompt Anti-patterns (MUST NOT)

| Anti-pattern | Why It's Forbidden | Detection |
|-------------|-------------------|-----------|
| Inline prompt in Python code | Not version-controlled, not auditable | Static analysis: grep for `"""你是一个` or `"""You are` in `app/` |
| Prompt contains scoring logic | Violates "rules decide what" invariant | Code review: no `if/else` or scoring in prompt text |
| Prompt tells LLM to self-validate | Validation is the validator's job | Prompt review: no "validate your output" instructions |
| Prompt lacks output schema | LLM cannot reliably produce structured output | Compilation check: PC-INV-03 |
| Prompt bypasses behavior audit | All user-facing text must be audited | Runtime: `behavior_audit` must run on every step |
| Prompt contains hardcoded values | Values must come from YAML or context | Compilation check: no numeric literals for thresholds |
| Prompt uses English in Chinese product | Inconsistent UX language | Prompt review: all user-facing prompt text in Chinese |

---

## 8. Prompt Quality Gates

Before a prompt is accepted into the system:

| Gate | Check | Failure |
|------|-------|---------|
| Structure check | Contains all 6 required sections (§3) | Reject prompt |
| Schema check | Output JSON schema is valid and matches Pydantic model | Reject prompt |
| Tone check | No forbidden phrases in prompt instructions | Reject prompt |
| Variable check | All `{{variables}}` are resolvable | Reject prompt |
| Version check | `schema_version` is present | Reject prompt |
| Anti-pattern check | No violations from §7 | Reject prompt |

---

## 9. Prompt Update Process

When a prompt must change:

1. **Edit the `.txt` template** or **YAML spec** (never both simultaneously)
2. **Bump** the appropriate version in `PROMPT_VERSIONS`
3. **Recompile** via `PromptCompiler`
4. **Verify** compilation invariants (§4.3) hold
5. **Run** prompt quality gates (§8)
6. **Test** pipeline output against acceptance criteria
7. **Commit** template + version bump together

**MUST NOT:** Change a prompt without bumping its version.

---

## 10. Code-ification Requirements

| Rule | Current Status | Required Action |
|------|---------------|-----------------|
| Prompt file registry enforcement | Documented only | Implement: automated check that all expected prompt files exist |
| Inline prompt detection | Documented only | Implement: static analysis rule or test that greps for inline prompts |
| Unresolved variable detection | Documented only | Implement: `PromptCompiler` check for unresolved `{{...}}` |
| Prompt quality gates | Documented only | Implement: pre-commit or CI gate |
| Content drift detection (hash comparison) | Not implemented | P2: add baseline hash comparison |

---

## 11. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial prompt governance specification |
