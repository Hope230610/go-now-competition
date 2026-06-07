## ADDED Requirements

### Requirement: Route Quality Scoring Dimensions

The `RouteQualityEvaluator` SHALL score any route on 4 dimensions, each normalized to 0.0-1.0:
- `emotion_fit`: alignment between route's scene sequence and the benchmark case's emotion_tag + expected recovery goal
- `constraint_fit`: proportion of user constraints (budget, time, queue, walking) satisfied by the route
- `diversity`: uniqueness of scene types in the route stops (entropy-based, normalized to 0-1)
- `ugc_alignment`: agreement between route stops' UGC feature vectors and the benchmark case's expected atmosphere

The final `route_quality_score` SHALL be a weighted sum: `emotion_fit * 0.35 + constraint_fit * 0.30 + diversity * 0.15 + ugc_alignment * 0.20`.

#### Scenario: Score a well-matched route
- **WHEN** a route with high emotion alignment, all constraints met, diverse stops, and matching UGC is evaluated
- **THEN** the `route_quality_score` SHALL be >= 0.80

#### Scenario: Score a constraint-violating route
- **WHEN** a route exceeds the user's budget and time constraints
- **THEN** the `constraint_fit` dimension SHALL be < 0.50

#### Scenario: Score an emotion-mismatched route
- **WHEN** a route for "post_work_stress" contains only high-energy entertainment stops
- **THEN** the `emotion_fit` dimension SHALL be < 0.40

### Requirement: Batch Evaluation

The evaluator SHALL support batch evaluation of multiple routes against multiple benchmark cases via `evaluate_batch(routes, cases) -> list[RouteQualityReport]`.

#### Scenario: Batch evaluation output
- **WHEN** 3 routes are evaluated against 10 benchmark cases
- **THEN** the output SHALL contain 30 `RouteQualityReport` entries, each with all 4 dimension scores and the final `route_quality_score`

### Requirement: Quality Report Aggregation

The evaluator SHALL produce an aggregated `QualityReport` with:
- Per-scene-type average scores
- Per-difficulty average scores
- Overall mean and standard deviation
- Top/bottom 5 routes by score

#### Scenario: Aggregated report completeness
- **WHEN** a full benchmark evaluation completes
- **THEN** the `QualityReport` SHALL include stats for all 5 scene types and all 3 difficulty levels

### Requirement: V1 vs V2 Comparison

The evaluator SHALL support running the same benchmark cases through both V1 (`RouteBuilder` + `RouteScorer`) and V2 (`RouteOptimizer`) pipelines and producing a comparison report.

#### Scenario: V2 outperforms V1 on emotion_fit
- **WHEN** V1 and V2 routes are evaluated on the same benchmark cases
- **THEN** the comparison report SHALL show per-dimension score differences (V2 - V1) for each dimension
