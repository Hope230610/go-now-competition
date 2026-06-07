## 1. Domain Models & Database Migration

- [x] 1.1 Create `ExperimentDefinition` SQLAlchemy model with dimension, status lifecycle (draft/active/paused/completed/archived), and dimension-level uniqueness constraint. Governance: defines the structural boundary for experiment dimensions — dimensions are fixed, not user-configurable.
- [x] 1.2 Create `DimensionVariant` SQLAlchemy model with experiment_definition FK, variant_value, parameter_overrides (JSONB), is_control flag. Governance: parameter_overrides are constrained to InterventionProfile fields — no raw prompt injection allowed.
- [x] 1.3 Create `VariantAssignment` SQLAlchemy model with user_id, experiment_definition FK, variant_name, hash_bucket, assigned_at. Governance: immutable after creation — no reassignment within an experiment.
- [x] 1.4 Create `ExposureRecord` SQLAlchemy model with session FK, experiment FK, variant_name, applied_parameters (JSONB), behavioral_state_snapshot (JSONB), policy_applied, pipeline_outcome. Governance: snapshot captures what was ACTUALLY delivered, not what was planned.
- [x] 1.5 Create `AttributionRecord` SQLAlchemy model with exposure FK, outcome_evaluation FK, experiment FK, variant_name, dimension, evaluation_window, attribution_confidence. Governance: confidence < 0.3 flagged as low_confidence — never excluded, always visible.
- [x] 1.6 Create `LearningInsight` SQLAlchemy model with experiment FK, insight_type enum, dimension, findings (JSONB), confidence_level, sample_sizes (JSONB), review_status (pending_review/approved/rejected/archived). Governance: review_status gates all downstream usage.
- [x] 1.7 Write Alembic migration (021_experiment_runtime_v1.py) creating all new tables with indexes, foreign keys, and constraints. Governance: migration is additive only — no modifications to existing tables in this phase.

## 2. Intervention Dimension Taxonomy

- [x] 2.1 Define `InterventionDimension` enum and `DimensionVariantValue` registry in `app/services/experiment/dimension_taxonomy.py`. Include all 7 dimensions (EMPATHY_INTENSITY, ACTION_PRESSURE, INFO_DENSITY, LOCATION_OPTION_COUNT, MEMORY_INJECTION, EXPLANATION_STYLE, UNDERSTOODNESS_STYLE) with allowed variant values. Governance: taxonomy is code-level fixed — not database-configurable in v1.
- [x] 2.2 Write Pydantic schemas for experiment definitions, dimension variants, and experiment lifecycle transitions in `app/schemas/experiment_runtime.py`. Governance: schemas enforce dimension constraints and variant value validation at API boundary.

## 3. Experiment Runtime Service

- [x] 3.1 Implement `ExperimentRuntimeService` in `app/services/experiment/experiment_runtime.py` — replaces ExperimentService as primary entry point. Methods: `resolve_for_session()`, `create_experiment()`, `activate_experiment()`, `pause_experiment()`, `complete_experiment()`, `archive_experiment()`. Governance: all lifecycle transitions audited with timestamp and operator.
- [x] 3.2 Implement dimension-level exclusivity check — reject activation when another experiment on the same dimension is already active. Governance: prevents confounding by construction.
- [x] 3.3 Implement exposure record creation — write exposure_record BEFORE recommendation generation, persist on pipeline failure. Governance: exposure records are append-only, never mutated.
- [x] 3.4 Implement behavioral state snapshot capture in exposure records — call BehaviorAggregator at exposure time, freeze output into snapshot JSONB. Governance: snapshot is historical truth — never recomputed.

## 4. Pipeline Integration

- [x] 4.1 Modify `SpecBoundAIPipeline` experiment injection point to use `ExperimentRuntimeService.resolve_for_session()` instead of `ExperimentService`. Preserve existing policy_override injection behavior. Governance: no change to pipeline execution logic — only experiment resolution source changes.
- [x] 4.2 Modify pipeline adapter to write `ExposureRecord` after experiment resolution but before recommendation generation. Ensure exposure is persisted even on pipeline failure (try/finally pattern). Governance: exposure creation failure MUST NOT block pipeline — log warning, continue.
- [x] 4.3 Add feature flag `EXPERIMENT_ATTRIBUTION_ENABLED` (default OFF) controlling whether exposure records are written. Governance: safe rollback via flag disable — exposure tables remain but are not populated.

## 5. Attribution Pipeline

- [x] 5.1 Implement `AttributionService` in `app/services/experiment/attribution_service.py` — creates attribution records when outcome evaluations complete. Method: `create_attribution(exposure_record_id, outcome_evaluation_record_id, evaluation_window)`. Governance: attribution confidence computation is deterministic and auditable.
- [x] 5.2 Implement attribution confidence scoring — composite of state_snapshot availability (0.3), evaluation confidence (0.4), time-proximity (0.3). Governance: confidence formula is fixed in code — not configurable.
- [x] 5.3 Modify circulation job `outcome_evaluation_stage` to call `AttributionService.create_attribution()` after each evaluation. Link via recommendation's session → exposure_record. Governance: attribution creation failure MUST NOT block outcome evaluation — log warning, continue.
- [x] 5.4 Extend `OutcomeEvaluationRecord` with nullable `attribution_record_id` FK via Alembic migration (022_attribution_linkage.py). Governance: migration adds nullable column only — no data backfill in migration.

## 6. State-Stratified Analysis

- [x] 6.1 Implement `BehavioralLearningService` in `app/services/experiment/behavioral_learning.py` — computes variant-outcome metrics segmented by behavioral_state_snapshot.state_label. Methods: `compute_stratified_metrics(experiment_id)`, `compute_variant_comparison(experiment_id, state_label)`. Governance: N < 30 threshold enforced — no metrics generated for sparse cells.
- [x] 6.2 Implement Wilson score confidence interval computation for action_rate per (variant, state) cell. Governance: Wilson interval chosen for small-sample robustness — not p-values.
- [x] 6.3 Implement aggregate (non-stratified) fallback metrics when most state cells have insufficient data. Governance: fallback is clearly labeled as non-stratified in all outputs.
- [x] 6.4 Add state-stratified metrics to existing `analysis.py` — extend `compute_variant_metrics()` to accept optional state segmentation. Governance: backward compatible — existing callers unaffected.

## 7. Learning Report Generation

- [x] 7.1 Implement `LearningReportGenerator` in `app/services/experiment/learning_report_generator.py` — produces structured markdown reports from attribution data. Methods: `generate_report(experiment_id)`. Governance: reports never make causal claims — language uses "associated with" / "observed".
- [x] 7.2 Implement report template system — markdown templates for: experiment summary, aggregate results table, state-stratified results table, key findings, confidence assessment, sample size disclosure, limitations, governance recommendation. Governance: template is code-level fixed — not user-editable.
- [x] 7.3 Integrate report generation into circulation job — weekly batch for experiments active ≥ 14 days with ≥ 30 users per variant. Governance: minimum thresholds enforced — no premature reporting.
- [x] 7.4 Implement `learning_insights` record creation from generated reports — each report produces insight records with `review_status: "pending_review"`. Governance: insights enter review queue, never auto-applied.

## 8. Governance Controls

- [x] 8.1 Implement forbidden optimization target guard in insight generation — reject any metric targeting screen_time, session_frequency, session_duration, notification_open_rate, app_open_rate. Governance: guard is hardcoded — not configurable.
- [x] 8.2 Implement governance review workflow API — endpoints for: list pending insights, view insight detail with attribution chain, approve/reject insight with reason. Governance: review is human-only — no automated approval in v1.
- [ ] 8.3 Implement experiment rollback trigger — auto-pause experiment if behavioral_computation detects anomaly (e.g., dramatic state distribution shift > 2σ from baseline). Governance: anomaly detection is conservative — false positives preferred over false negatives.
- [x] 8.4 Add governance audit entries for all experiment lifecycle transitions, insight approvals/rejections, and policy recommendations. Governance: audit entries are append-only, immutable.

## 9. API Endpoints

- [x] 9.1 Create `POST /api/v1/experiments` endpoint for experiment creation with dimension, variants, and hypothesis. Governance: creation requires admin authentication.
- [x] 9.2 Create `POST /api/v1/experiments/{id}/activate`, `POST /api/v1/experiments/{id}/pause`, `POST /api/v1/experiments/{id}/complete`, `POST /api/v1/experiments/{id}/archive` lifecycle endpoints. Governance: each transition audited.
- [x] 9.3 Create `GET /api/v1/experiments/{id}/attributions` endpoint — returns attribution records with exposure details and outcome evaluations. Governance: read-only, auditable.
- [x] 9.4 Create `GET /api/v1/experiments/{id}/learning-report` endpoint — returns latest learning report for the experiment. Governance: report includes review_status.
- [x] 9.5 Create `POST /api/v1/learning-insights/{id}/approve` and `POST /api/v1/learning-insights/{id}/reject` governance review endpoints. Governance: approve/reject requires governance role.

## 10. Testing

- [x] 10.1 Write unit tests for dimension taxonomy validation — verify variant values are constrained, unknown dimensions rejected. Governance: tests verify forbidden target guard.
- [x] 10.2 Write unit tests for experiment runtime — lifecycle transitions, dimension exclusivity, hash-bucket assignment determinism. Governance: tests verify audit trail creation.
- [x] 10.3 Write unit tests for attribution pipeline — confidence scoring, exposure→outcome linkage, missing exposure graceful handling. Governance: tests verify no causal claim language in reports.
- [ ] 10.4 Write integration test for full experiment lifecycle — create experiment → assign variant → pipeline execution → exposure record → outcome evaluation → attribution record → learning report → governance review. Governance: end-to-end audit trail verified.
- [x] 10.5 Write tests for state-stratified analysis — verify N < 30 threshold, Wilson interval computation, aggregate fallback. Governance: tests verify forbidden metric rejection.

## 11. Feature Flags & Rollout

- [x] 11.1 Define feature flags in config: `EXPERIMENT_ATTRIBUTION_ENABLED` (Phase 1), `BEHAVIORAL_LEARNING_ANALYSIS` (Phase 2), `LEARNING_REPORT_GENERATION` (Phase 3), `GOVERNED_POLICY_RECOMMENDATION` (Phase 4). Governance: all flags default OFF — no behavior change until explicitly enabled.
- [x] 11.2 Add observability metrics — structlog entries and Prometheus counters for: exposure_record_created, attribution_record_created, learning_report_generated, insight_generated, insight_approved, insight_rejected. Governance: metrics enable drift detection.
- [x] 11.3 Write migration verification script — validate new tables exist, foreign keys are correct, indexes are created, no data loss in existing tables. Governance: verification is blocking before production deploy.
