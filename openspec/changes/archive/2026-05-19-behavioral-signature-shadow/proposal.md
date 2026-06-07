# 6C-B: Behavioral Signature Shadow Architecture

## Mission

Establish a **Semantic Shadow Architecture** that adds interpretive behavioral metadata to archetypes without any runtime coupling — creating an observational-only layer for behavioral governance learning.

## Core Principle

**6C-A prevents harm. 6C-B understands behavioral tendencies.**

6C-B MUST remain observational-only. Behavioral signatures are descriptive metadata used for telemetry, analysis, and governance learning. They MUST NOT participate in scoring, filtering, elimination, or deterministic selection.

## Architecture: Dual Semantic Plane

```
PLANE A — Operational (6C-A)        PLANE B — Interpretive (6C-B)
─────────────────────────────       ─────────────────────────────────
space_archetypes.yaml               archetype_behavioral_signatures.yaml
scoring_model.yaml                  archetype_manifest.yaml
mapping_rules.yaml
runtime_invariants.yaml             Read-only correlator
constraint_gate.py                  (selection ↔ annotation ↔ outcome)
emotion_space_matcher.py

runtime-authoritative               non-authoritative
SpecRegistry.load_all()             NOT loaded by runtime
```

## Scope

**IN SCOPE:**
- Sidecar file: `archetype_behavioral_signatures.yaml` (interpretive vocabulary only)
- Manifest file: `archetype_manifest.yaml` (shared ID index)
- Shadow correlator module (read-only, Plane B)
- Governance invariant: `INV-SHADOW-01` (spec-level, not code-enforced)
- Vocabulary contract: allowed/forbidden term lists

**OUT OF SCOPE:**
- No runtime pipeline changes
- No schema modifications to SpaceArchetype
- No scoring/filtering integration
- No bridge layer to operational plane
- No CI enforcement tests (that's 6D)
- No runtime invariant auto-enforcement

## Key Design Decisions

1. **Sidecar, not inline** — Behavioral signatures live in a separate YAML file, never loaded by SpecRegistry
2. **Interpretive vocabulary** — No executable terms (risk, severity, threshold, suitable_for)
3. **Manifest-driven index** — Correlator builds its index from `archetype_manifest.yaml`, not from direct YAML key coupling
4. **Structural blindness** — Pipeline has no code path to load, parse, or type the shadow file
5. **Governance boundary** — Any future bridge layer requires separate phase (6D+)

## Vocabulary Contract

**Allowed (interpretive):** environmental_texture, experiential_affordances, observed_behavioral_patterns, temporal_characteristics

**Forbidden (would create enforcement gravity):** risk, severity, threshold, contraindicated, suitable_for, safety_profile, behavioral_safety

## Governance Impact

**Positive:** Establishes behavioral observation capability without destabilizing 6B runtime. Creates foundation for future governance learning.

**Risk mitigation:** Structural blindness (sidecar architecture) prevents accidental coupling. Vocabulary friction prevents semantic drift toward enforcement.

**Boundary:** INV-SHADOW-01 is spec-level only. Code-level enforcement belongs to 6D.

## Success Criteria

1. Pipeline produces identical output with or without shadow files present
2. Shadow correlator records selection ↔ annotation ↔ outcome without affecting pipeline
3. No runtime module imports or references the behavioral signatures module
4. All vocabulary in shadow files is interpretive-only (no executable terms)
