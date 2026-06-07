# Release Acceptance Checklist

All criteria must pass before any release. No exceptions.

---

## Mandatory Criteria

### Test Suite

- [ ] All unit tests pass
- [ ] All contract tests pass
- [ ] All spec validation tests pass
- [ ] All integration tests pass
- [ ] All E2E tests pass

### Architecture Integrity

- [ ] No frontend Gemini usage exists — verified: `apiService.ts` calls backend API only
- [ ] No duplicated emotion taxonomy exists — single source in `spec/core/emotion_taxonomy.yaml`
- [ ] No service-level AI decision logic exists — deprecated services redirect to PipelineAdapter
- [ ] `SpecBoundAIPipeline` is the only runtime entry point for AI execution

### Runtime Contracts

- [ ] All runtime outputs include `schema_version` field
- [ ] Runtime contracts are stable — frozen dataclasses in `spec/contracts/`
- [ ] No mutable internal types leak to API responses

### Versioning

- [ ] Version fields present in all outputs (`spec_version`, `runtime_version`)
- [ ] `prompt_version` tracked and embedded in trace records
- [ ] `SpecRegistry` hash-based change detection is functional

### Observability

- [ ] Trace data is populated — no empty `input_payload`, no 0 `latency_ms` for LLM steps
- [ ] Structured logging events fire correctly (`pipeline.started`, `pipeline.completed`, `pipeline.failed`)
- [ ] `AIReasoningTrace` records are written for each pipeline step
- [ ] Trace failure isolation is active — trace write errors do not affect pipeline response

### Fallback Coverage

- [ ] Fallback works for LLM timeout
- [ ] Fallback works for malformed JSON
- [ ] Fallback works for injection detection
- [ ] Fallback works for behavior violation (coercion, manipulation)
- [ ] `FallbackManager.get_minimal_response()` returns valid response
- [ ] `fallback_used` flag is set in context for all fallback activations

### Validation Coverage

- [ ] All Layer 1 schema validations enforced
- [ ] All Layer 2 spec constraint validators active (EMO-*, SCENE-*, REC-*, MOT-*)
- [ ] All Layer 3 behavior audits active
- [ ] Layer 4 injection detection operational with all pattern types

### Deployment Readiness

- [ ] `APP_VERSION` updated in `core/config.py`
- [ ] No stale or unused dependencies in requirements files
- [ ] `SPEC_VERSION` matches current YAML content version
- [ ] Database migrations are up to date (Alembic)
- [ ] All environment variables documented and validated

---

## Verification Commands

```bash
# Run full test suite
pytest tests/ -v

# Verify no direct Gemini usage in frontend
grep -r "generativelanguage" go_now_frontend/src/  # should return nothing

# Verify single emotion taxonomy source
find backend/ -name "emotion_taxonomy*" -not -path "*/spec/core/*"  # should return nothing

# Verify SpecBoundAIPipeline is sole entry point
grep -r "GeminiClient\|StepExecutor\|PromptCompiler" backend/app/api/ backend/app/services/  # should return nothing except PipelineAdapter

# Verify version fields in outputs
pytest tests/ -k "version" -v

# Verify fallback coverage
pytest tests/ -k "fallback" -v

# Verify validation coverage
pytest tests/ -k "validation" -v

# Verify trace population
pytest tests/ -k "trace" -v
```

---

## Release Gate

Release is blocked if ANY criterion above is unchecked. The checklist is authoritative — no manual override without documented justification and sign-off.
