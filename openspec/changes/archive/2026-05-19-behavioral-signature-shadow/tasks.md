# 6C-B: Behavioral Signature Shadow — Implementation Tasks

## Task 1: Create Archetype Manifest
- [x] Create `backend/app/spec/emotion_space/archetype_manifest.yaml`
- [x] List all current archetype IDs: quiet_cafe, slow_walk, cozy_rest, social_hub, active_outdoor, cultural_exploration
- [x] Schema: `{ archetype_ids: [str] }`
- [x] Verify: file exists and is loadable via yaml.safe_load
- **Governance impact:** None — pure index file, no runtime logic

## Task 2: Create Sidecar Behavioral Signatures File
- [x] Create `backend/app/spec/emotion_space/archetype_behavioral_signatures.yaml`
- [x] Schema version: `behavioral_signatures_v1`
- [x] Add signatures for all 6 archetypes using interpretive vocabulary only
- [x] Required fields per archetype: environmental_texture, experiential_affordances, observed_behavioral_patterns, temporal_characteristics, observation_only
- [x] Verify: no executable vocabulary (risk, severity, threshold, suitable_for, contraindicated) present
- **Governance impact:** Establishes Plane B metadata. Must be verified that vocabulary contract is maintained.

## Task 3: Create Shadow Correlator Module
- [x] Create `backend/app/spec/safety/shadow_correlator.py`
- [x] Implement `ShadowCorrelator` class that:
  - Loads manifest and builds shadow index at init
  - Has `record_selection(archetype_id, cognitive_snapshot, outcome)` method
  - Stores correlation records (append-only, in-memory for now)
  - Has `get_correlations()` for querying stored records
- [x] Correlator does NOT import from runtime pipeline modules
- [x] Correlator does NOT export to runtime pipeline modules
- [x] Verify: no imports from `spec/runtime/` or `spec/compiler/`
- **Governance impact:** Creates observational telemetry layer. Must remain structurally decoupled from Plane A.

## Task 4: Add Governance Invariant (Spec-Level)
- [x] Add `INV-SHADOW-01` to `backend/app/spec/core/runtime_invariants.yaml`
- [x] Severity: `governance_boundary` (new severity level, not hard_fail/soft_fail)
- [x] Description: Behavioral signature metadata MUST NOT participate in runtime selection, scoring, filtering, or elimination
- [x] Enforcement: governance_process_only
- [x] Verify: invariant appears in spec but has no runtime enforcement code
- **Governance impact:** Declares constitutional boundary. 6D will add code-level enforcement later.

## Task 5: Verify Runtime Blindness
- [x] Confirm `SpecRegistry.load_all()` does NOT load `archetype_behavioral_signatures.yaml`
- [x] Confirm `SpecRegistry.load_all()` does NOT load `archetype_manifest.yaml`
- [x] Confirm `EmotionSpaceMatcher` has no reference to behavioral signatures
- [x] Confirm `ConstraintGate` has no reference to behavioral signatures
- [x] Write test: adding behavioral signature data to YAML does not change pipeline output
- [x] Verify: pipeline produces identical results regardless of shadow file presence
- **Governance impact:** Validates structural isolation. This is the core safety precondition.

## Task 6: Write Vocabulary Contract Validator (Static Analysis)
- [x] Create `backend/app/spec/safety/vocabulary_validator.py`
- [x] Implement function that scans shadow YAML files for forbidden terms
- [x] Forbidden list: risk, severity, threshold, contraindicated, suitable_for, safety_profile, behavioral_safety
- [x] Return violations if any forbidden term appears as a key or value
- [x] Verify: validator catches forbidden terms and passes clean files
- **Governance impact:** Prevents vocabulary drift. Static analysis tool, not runtime enforcement.
