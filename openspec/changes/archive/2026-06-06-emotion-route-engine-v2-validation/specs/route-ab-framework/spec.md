## ADDED Requirements

### Requirement: AB Test Configuration

The system SHALL define an `ABTestConfig` schema:
- `test_id`: unique identifier (string)
- `name`: human-readable test name (string)
- `baseline_pipeline`: one of `scene_recommendation` (ScenePlaceMatcher direct), `v1_route` (RouteBuilder + RouteScorer)
- `treatment_pipeline`: one of `v1_route`, `v2_route_optimizer` (RouteOptimizer)
- `benchmark_case_ids`: list of case IDs to include (list[string], or `"all"` for full suite)
- `metrics`: list of metrics to compute (subset of: `route_quality_score`, `constraint_satisfaction_rate`, `route_completion_rate`, `emotion_fit`, `diversity`)

#### Scenario: Valid AB config
- **WHEN** an `ABTestConfig` is loaded
- **THEN** it SHALL pass Pydantic validation and `baseline_pipeline != treatment_pipeline`

### Requirement: AB Test Runner

The `ABTestRunner` SHALL execute the same benchmark cases through both the baseline and treatment pipelines, collect outputs, and evaluate each with the `RouteQualityEvaluator`.

#### Scenario: Dual pipeline execution
- **WHEN** an AB test with 50 benchmark cases is run
- **THEN** the runner SHALL produce quality scores for all 50 cases across both pipelines (100 evaluations total)

#### Scenario: Pipeline failure handling
- **WHEN** a pipeline fails to produce a route for a specific case
- **THEN** the case SHALL be marked as `pipeline_failed` with a null score, and included in failure rate statistics

### Requirement: AB Comparison Report

The system SHALL produce an `ABComparisonReport` with:
- Per-metric mean and 95% confidence interval for both pipelines
- Per-metric delta (treatment - baseline) with p-value from paired t-test
- Win/tie/loss counts per metric
- Per-scene-type breakdown
- Overall recommendation: which pipeline is better and by how much

#### Scenario: Report includes statistical significance
- **WHEN** the AB comparison completes with 50+ cases
- **THEN** each metric delta SHALL include a p-value and confidence interval

#### Scenario: Treatment outperforms baseline
- **WHEN** V2 RouteOptimizer achieves higher mean `route_quality_score` than V1 RouteBuilder with p < 0.05
- **THEN** the report SHALL recommend V2 as the superior pipeline

### Requirement: Predefined AB Test Scenarios

The system SHALL include 3 predefined AB test configurations:
1. `scene_vs_v2`: ScenePlaceMatcher (direct scene match) vs V2 RouteOptimizer
2. `v1_vs_v2`: V1 RouteBuilder vs V2 RouteOptimizer
3. `scene_vs_v1`: ScenePlaceMatcher vs V1 RouteBuilder

#### Scenario: All predefined tests runnable
- **WHEN** each predefined AB test config is loaded and executed
- **THEN** each SHALL complete without configuration errors
