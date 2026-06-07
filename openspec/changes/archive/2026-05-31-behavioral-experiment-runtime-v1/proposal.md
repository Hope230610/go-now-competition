## Why

Go Now can observe what users do after receiving a recommendation, but cannot answer *why* one intervention strategy works better than another for a given emotional state. The existing `ExperimentService` assigns variants and records them on sessions, but `OutcomeEvaluationRecord` is never linked back to variant — creating a broken attribution chain. Without attribution, the behavioral intelligence flywheel cannot turn: we accumulate data without learning.

This blocks the transition from "recommendation system" to "behavioral intelligence platform" — the core product thesis.

## What Changes

- **Intervention Dimension Taxonomy**: Formal model for behavioral experiment dimensions (empathy intensity, action pressure, info density, location count, memory injection, explanation style, understoodness style). Dimensions are independent of experiments — experiments operate *on* dimensions.
- **ExperimentRuntime**: Single-dimension experiment lifecycle — definition, variant assignment, exposure tracking, outcome observation, attribution, archival. Replaces current `ExperimentService` with attribution-aware infrastructure.
- **Attribution Pipeline**: Causal linkage from recommendation → applied variant → delayed outcome evaluation → attribution record with confidence scoring. This is the critical missing link.
- **State-Stratified Analysis**: Learning segmented by emotional-behavioral state (frozen, resistant, activated, exploratory), answering "which intervention for which state?" rather than global optimization.
- **Behavioral Learning Reports**: Human-readable, auditable insight reports with statistical caution — governance-reviewable, not black-box scores.
- **Governance Boundaries**: Hard prohibitions on automatic policy mutation, autonomous self-optimization, and engagement-maximizing optimization. Human-reviewed learning mandatory in v1.

## Capabilities

### New Capabilities

- `behavioral-experiment-runtime`: Core experiment lifecycle — definition, dimension variants, assignment, exposure tracking, attribution pipeline, and archival.
- `behavioral-learning-reports`: State-stratified learning insight generation, statistical validity assessment, and governance-reviewable report format.
- `attribution-pipeline`: Causal linkage between experiment variants, applied interventions, delayed outcomes, and attribution records with confidence scoring.

### Modified Capabilities

- `experiment-manager`: Requirement change — current single-active-experiment constraint relaxed to allow one experiment per dimension. Attribution linkage added to session experiment_context.
- `feedback-collection`: Outcome evaluation records must carry experiment attribution metadata for variant-level comparison.

## Impact

- **Models**: New tables — `experiment_definitions`, `dimension_variants`, `exposure_records`, `attribution_records`, `learning_insights`. Extend `outcome_evaluation_records` with attribution foreign keys.
- **Services**: New `ExperimentRuntime` service replacing `ExperimentService`. New `AttributionPipeline` and `LearningReportGenerator` services. Modifications to `OutcomeEvaluator` to tag evaluation records with variant context.
- **Pipeline**: `SpecBoundAIPipeline` experiment injection point extended — variant resolution now includes dimension-aware context.
- **Governance**: New `ExperimentGovernance` rules prohibiting autonomous policy mutation. Rollback triggers on detection of manipulation-adjacent optimization targets.
- **API**: New endpoints for experiment management, attribution queries, and learning reports. Existing experiment endpoints migrated.
- **Migration**: Alembic migration for new tables + backfill strategy for existing experiment sessions lacking attribution metadata.
