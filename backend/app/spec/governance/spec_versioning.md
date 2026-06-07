# Spec Versioning

Three independent version dimensions track different aspects of the AI pipeline configuration. All three are embedded in every pipeline output.

---

## Version Dimensions

### 1. spec_version — YAML Content Version

- **Source:** `core/config.py` as `SPEC_VERSION = "v1"`
- **Tracks:** The version of the YAML specification files (emotion taxonomy, scenario rules, recommendation schemas)
- **When bumped:** Any change to YAML content in `spec/core/`
- **Embedded as:** `schema_version` field in every API response and `PipelineResultContract`

### 2. prompt_version — Compiled Prompt Version

- **Source:** `spec/compiler/schema_compiler.py` as `PROMPT_VERSIONS` dict
- **Tracks:** The version of compiled prompts after PromptCompiler processes YAML + templates
- **When bumped:** When YAML content changes, template changes, or compiler logic changes
- **Embedded as:** `prompt_version` field in `PipelineContext` and trace records

### 3. runtime_version — Pipeline Code Version

- **Source:** `core/config.py` as `RUNTIME_VERSION = "0.2.0"` and mirrored in `schema_compiler.py`
- **Tracks:** The version of the pipeline execution code itself
- **When bumped:** Any change to pipeline logic, step execution, validation, or enforcement
- **Embedded as:** `runtime_version` field in `PipelineContext` and trace records

---

## Version Bump Propagation

When a YAML specification file changes, the following cascade occurs:

```
YAML file modified
  |
  v
SpecRegistry detects change (SHA-256 hash comparison)
  |
  v
spec_version bumped (if hash differs)
  |
  v
PromptCompiler recompiles affected prompts
  |
  v
prompt_version bumped for affected steps
  |
  v
New prompt versions embedded in PipelineContext
  |
  v
All subsequent pipeline outputs carry new versions
```

**Note:** `runtime_version` is NOT bumped by YAML changes. It is only bumped by code changes.

---

## Hash-Based Change Detection

`SpecRegistry` maintains `_spec_hashes: dict[str, str]` — a mapping of spec file paths to their SHA-256 hashes.

On each pipeline start (or spec reload):
1. Each YAML file is read and hashed.
2. If a hash differs from `_spec_hashes`, the spec is marked dirty.
3. Dirty specs trigger recompilation and version bumps.
4. `_spec_hashes` is updated with new hashes.

This prevents unnecessary recompilation when YAML files have not changed.

---

## Schema Version Mapping

`SCHEMA_VERSIONS` dict in `spec/compiler/schema_compiler.py` maps step names to their schema versions:

| Step | Schema Version Source |
|------|-----------------------|
| `emotion_analysis` | Version of the emotion output schema |
| `scenario_reasoning` | Version of the scenario output schema |
| `recommendation` | Version of the recommendation output schema |
| `motivation` | Version of the motivation output schema |

These versions are embedded in validation payloads and allow schema evolution without breaking existing consumers.

---

## Version Embedding in Output

Every pipeline output carries all three versions:

```json
{
  "schema_version": "v1",
  "runtime_version": "0.2.0",
  "prompt_version": "v1.2"
}
```

This enables:
- **Debugging:** Identify exactly which spec, prompt, and runtime produced a given output
- **Rollback:** Correlate regressions with specific version changes
- **Audit:** Full traceability from user request to system configuration
- **Contract stability:** Frontend can verify expected schema_version before parsing
