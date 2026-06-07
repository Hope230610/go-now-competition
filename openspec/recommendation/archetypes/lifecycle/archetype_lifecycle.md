# Go Now — Archetype Lifecycle Specification
# 原型生命周期管理规范

> Authority: Derived from `openspec/project.md` §6 (Governance Principles)
> Status: SPEC ONLY — no runtime enforcement

---

## 1. Purpose

Archetypes are runtime-level recommendation primitives. This specification governs how archetypes are created, validated, activated, monitored, and deprecated over time.

**This spec does NOT affect runtime scoring, selection, or safety.** It is a governance and CI-level specification.

---

## 2. Lifecycle State Machine

```
                    ┌──────────────────────────────────────────────────────┐
                    │                                                      │
                    │  ┌─────────┐    ┌────────────┐    ┌──────────┐     │
                    │  │  Draft   │───▶│ Validation │───▶│ Approved │     │
                    │  └─────────┘    └────────────┘    └─────┬────┘     │
                    │       │              │                   │          │
                    │       │              │ FAIL              │          │
                    │       │              ▼                   │          │
                    │       │         ┌─────────┐             │          │
                    │       │         │ Rejected │             │          │
                    │       │         └─────────┘             │          │
                    │       │                                 ▼          │
                    │       │                          ┌───────────┐     │
                    │       │         ┌───────────────│  Active    │     │
                    │       │         │               └─────┬─────┘     │
                    │       │         │                     │           │
                    │       │         │ suspend             │ suspend   │
                    │       │         ▼                     ▼           │
                    │       │    ┌────────────┐     ┌────────────┐      │
                    │       │    │ Suspended  │◀───▶│ Suspended  │      │
                    │       │    └─────┬──────┘     └────────────┘      │
                    │       │          │ reactivate                      │
                    │       │          │                                 │
                    │       │          ▼                                 │
                    │       │    ┌───────────┐                          │
                    │       │    │  Active   │                          │
                    │       │    └─────┬─────┘                          │
                    │       │          │ deprecate                       │
                    │       │          ▼                                 │
                    │       │    ┌────────────┐     ┌────────────┐      │
                    │       │    │ Deprecated │────▶│  Removed   │      │
                    │       │    └────────────┘     └────────────┘      │
                    │       │         (30-day cooldown)                  │
                    │       │                                            │
                    └───────┴────────────────────────────────────────────┘
```

### State Definitions

| State | Description | Runtime Effect |
|-------|-------------|---------------|
| **Draft** | Archetype YAML created, incomplete or unvalidated | Not loaded by SpecRegistry |
| **Validation** | Automated checks running (CI) | Not loaded by SpecRegistry |
| **Approved** | Passed validation, awaiting activation | Not loaded by SpecRegistry |
| **Active** | Loaded by SpecRegistry, available for scoring | **Runtime scoring enabled** |
| **Suspended** | Temporarily removed from scoring | Not loaded by SpecRegistry |
| **Deprecated** | Permanently removed from scoring, cooldown before deletion | Not loaded by SpecRegistry |
| **Removed** | YAML file deleted, trace data preserved | Not loaded by SpecRegistry |

### State Transitions

| Transition | Trigger | Preconditions |
|-----------|---------|---------------|
| Draft → Validation | YAML file committed | File exists in archetypes directory |
| Validation → Approved | All CI checks pass | Schema, vocabulary, taxonomy, uniqueness checks |
| Validation → Rejected | Any CI check fails | Error report generated |
| Approved → Active | Manual approval OR batch activation | SpecRegistry reload |
| Active → Suspended | Manual action | Reason recorded, audit log entry |
| Suspended → Active | Reactivation request | Re-validation not required |
| Active → Deprecated | Deprecation trigger (manual OR auto) | Replacement documented |
| Deprecated → Removed | 30-day cooldown elapsed | Trace data archived |

---

## 3. Validation Pipeline (CI-Only)

Validation runs on every YAML change in `openspec/recommendation/archetypes/`.

### Check 1: Schema Completeness

All required fields must be present:

```yaml
required_fields:
  - id                    # Unique identifier (snake_case)
  - name_zh               # Chinese display name
  - description           # Human-readable description
  - dimensions            # Object with all 5 dimension keys
    - stimulation
    - social_pressure
    - recovery_alignment
    - decision_weight
    - physical_demand
  - emotional_tags        # List, minimum 1 entry
  - safety_profile        # Object
    - stimulation_cap
    - risk_level           # "low" | "medium" | "high"
  - tags                  # List, minimum 1 entry
  - taxonomy_tier1        # Must match a defined Tier 1 orientation
  - taxonomy_tier2        # Must match a defined Tier 2 cluster
```

### Check 2: Dimension Vocabulary Validation

Each dimension value must exist in the vocabulary (`emotion_space_vocabulary.yaml`):

```yaml
dimension_validation:
  stimulation:
    allowed_values: [quiet, calm, moderate, vibrant]
  social_pressure:
    allowed_values: [solo_friendly, low, mixed, social, crowded]
  recovery_alignment:
    allowed_values: [draining, neutral, restoring]
  decision_weight:
    allowed_values: [zero_effort, low, medium, planning]
  physical_demand:
    allowed_values: [sedentary, light, active]
```

### Check 3: Taxonomy Placement Validation

- `taxonomy_tier1` must reference a defined Tier 1 orientation
- `taxonomy_tier2` must reference a defined Tier 2 cluster under that orientation
- Each Tier 1 orientation must have between 1 and 5 concrete archetypes

### Check 4: Uniqueness Constraints

Within the same Tier 2 cluster, no two archetypes may have identical dimension profiles:

```yaml
uniqueness_rules:
  scope: taxonomy_tier2  # Uniqueness enforced within cluster
  check: dimensions       # Compare dimension profiles
  min_distance: 0         # Must differ in at least 1 dimension
```

### Check 5: Safety Profile Consistency

```yaml
safety_consistency:
  stimulation_cap: must_be >= dimensions.stimulation  # Cap must be at or above actual
  risk_level:
    low: requires stimulation <= moderate AND no emotional_contraindications
    medium: requires stimulation <= vibrant OR outdoor tag
    high: requires explicit safety review
```

### Validation Output Format

```yaml
validation_result:
  archetype_id: quiet_cafe
  status: passed | failed
  checks:
    - name: schema_completeness
      status: passed
    - name: vocabulary_validation
      status: passed
    - name: taxonomy_placement
      status: passed
    - name: uniqueness
      status: passed
    - name: safety_consistency
      status: passed
  errors: []
  warnings: []
```

---

## 4. Activation Rules

### Manual Activation

1. Archetype must be in **Approved** state
2. Developer moves archetype YAML to active directory
3. SpecRegistry reloads on next pipeline initialization
4. Audit log entry recorded

### Batch Activation

When multiple archetypes are approved simultaneously:
1. All archetypes validated together (cross-validation)
2. Conflicting archetypes detected and resolved
3. Single activation commit

### Activation Checklist

```yaml
activation_checklist:
  - validation_passed: true
  - no_conflicting_archetypes: true
  - taxonomy_coverage_verified: true
  - safety_profile_reviewed: true
  - audit_log_entry_created: true
```

---

## 5. Monitoring (Post-Activation)

### Selection Frequency

Track how often each archetype is selected:

```yaml
monitoring_metrics:
  selection_count: "Number of times archetype was top-1"
  selection_rate: "selection_count / total_pipeline_runs"
  elimination_count: "Times eliminated by constraint gate"
  invariant_violation_count: "Times blocked by runtime invariant"
  expression_fallback_count: "Times LLM expression failed for this archetype"
```

### Staleness Detection

```yaml
staleness_rules:
  flag_threshold_days: 30          # Flag if 0 selections in 30 days
  review_threshold_days: 60        # Review if 0 selections in 60 days
  deprecation_threshold_days: 90   # Auto-deprecate if 0 selections in 90 days
```

### Anomaly Detection

```yaml
anomaly_rules:
  high_elimination_rate:           # Archetype eliminated > 80% of the time
    threshold: 0.8
    action: flag_for_review
  high_violation_rate:             # Archetype violates invariant > 50% of the time
    threshold: 0.5
    action: flag_for_safety_review
  low_expression_success:          # LLM fails to generate expression > 30% of the time
    threshold: 0.3
    action: review_expression_template
```

---

## 6. Suspended State

### Suspension Reasons

```yaml
suspension_reasons:
  safety_concern: "Archetype may cause behavioral harm"
  low_utilization: "Archetype rarely selected, reviewing value"
  conflict_detected: "Archetype conflicts with another active archetype"
  pending_update: "Archetype dimensions being revised"
  manual_override: "Developer temporarily disabled"
```

### Suspension Requirements

- Reason must be recorded
- Audit log entry created
- Replacement archetype documented (if available)
- Maximum suspension period: 90 days (then auto-deprecated)

---

## 7. Deprecation Rules

### Deprecation Triggers

| Trigger | Condition | Automatic? |
|---------|-----------|-----------|
| Staleness | 0 selections for 90 days | Yes (auto) |
| Safety review | Flagged by monitoring | Manual |
| Conflict resolution | Superseded by new archetype | Manual |
| Manual decision | Developer decision | Manual |

### Deprecation Process

1. Archetype moved to **Deprecated** state
2. SpecRegistry reloads (archetype no longer scored)
3. Nearest active archetype documented as replacement
4. 30-day cooldown period begins
5. After cooldown: YAML file moved to archive, trace data preserved

### Deprecation Checklist

```yaml
deprecation_checklist:
  - deprecation_reason_recorded: true
  - replacement_archetype_documented: true
  - audit_log_entry_created: true
  - 30_day_cooldown_started: true
  - trace_data_archived: true
```

### Removal

After 30-day cooldown:
- YAML file removed from active directory
- Moved to `openspec/recommendation/archetypes/archive/`
- Trace data preserved in monitoring logs
- Taxonomy updated to remove reference

---

## 8. Rejected State

When validation fails:

1. Error report generated with specific failure details
2. Archetype remains in Rejected state
3. Developer fixes issues and resubmits
4. Re-validation runs on next CI cycle

### Rejection Reasons

```yaml
rejection_reasons:
  schema_incomplete: "Missing required fields"
  vocabulary_invalid: "Dimension value not in vocabulary"
  taxonomy_invalid: "Tier 1/Tier 2 reference invalid"
  uniqueness_violation: "Duplicate dimensions within cluster"
  safety_inconsistent: "Safety profile conflicts with dimensions"
```

---

## 9. Version Control

| Version | Date | Changes |
|---------|------|---------|
| archetype_lifecycle_v1 | 2026-05-18 | Initial lifecycle specification |

---

## 10. Relationship to Runtime

This specification is **governance-only**. It defines:

- How archetypes enter the system (lifecycle)
- How they are validated (CI checks)
- How they are monitored (post-activation metrics)
- How they are removed (deprecation)

It does NOT define:

- How archetypes are scored (scoring_model.yaml)
- How archetypes are selected (EmotionSpaceMatcher)
- How archetypes are filtered (ConstraintGate)
- How archetypes are expressed (LLM prompts)

The runtime reads from the same YAML files that governance manages. Governance and runtime share the spec files but operate at different levels.
