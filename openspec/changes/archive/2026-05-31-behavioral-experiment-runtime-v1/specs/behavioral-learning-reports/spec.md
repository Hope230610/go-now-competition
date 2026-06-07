## ADDED Requirements

### Requirement: State-stratified variant metrics
The system SHALL compute behavioral metrics per variant, segmented by behavioral state label. For each (variant, state_label) combination, the system SHALL compute: sample_size (N), action_rate, behavioral_completion_rate, avg_satisfaction, avg_emotion_delta, and Wilson score confidence interval for action_rate. Combinations with N < 30 SHALL report `insufficient_data` instead of metrics.

#### Scenario: Sufficient data for stratification
- **WHEN** the `high_empathy` variant has 45 users in `resistant` state
- **THEN** the system computes full metrics with confidence intervals for the `resistant` cell

#### Scenario: Insufficient data for stratification
- **WHEN** the `high_empathy` variant has 12 users in `frozen` state
- **THEN** the system reports `insufficient_data` for the `frozen` cell and excludes it from comparative analysis

#### Scenario: Aggregate fallback
- **WHEN** stratified analysis is requested but most state cells have insufficient data
- **THEN** the system provides aggregate (non-stratified) metrics as a fallback, clearly labeled as non-stratified

### Requirement: Learning insight generation
The system SHALL generate `learning_insights` records from attribution data. Each insight SHALL contain: `experiment_definition_id` (FK), `insight_type` (enum: `variant_winner`, `state_interaction`, `no_signal`, `insufficient_data`), `dimension`, `findings` (JSONB — structured description of what was observed), `confidence_level` (high/medium/low), `sample_sizes` (JSONB — per-variant, per-state N counts), `generated_at`, and `review_status` (pending_review/approved/rejected/archived).

#### Scenario: Variant winner insight
- **WHEN** the `high_empathy` variant shows +18% action_rate over control for `resistant` users with confidence interval not crossing zero and N ≥ 30
- **THEN** a `learning_insight` with `insight_type: "variant_winner"` is generated containing the effect size, confidence interval, and sample sizes

#### Scenario: No signal insight
- **WHEN** both variants show overlapping confidence intervals for all state cells
- **THEN** a `learning_insight` with `insight_type: "no_signal"` is generated indicating the experiment did not produce detectable behavioral differences

#### Scenario: State interaction insight
- **WHEN** the `high_empathy` variant performs better for `resistant` users but worse for `activated` users
- **THEN** a `learning_insight` with `insight_type: "state_interaction"` is generated noting the differential response

### Requirement: Learning report format
The system SHALL generate learning reports in structured markdown format containing: (a) experiment summary (name, hypothesis, dimension, variant definitions), (b) aggregate results table, (c) state-stratified results table, (d) key findings in natural language, (e) confidence assessment, (f) sample size disclosure, (g) limitations and caveats, and (h) governance review recommendation. Reports SHALL be stored in a `learning_insights` table and retrievable via API.

#### Scenario: Report contains required sections
- **WHEN** a learning report is generated for experiment `exp_empathy_001`
- **THEN** the report includes all eight required sections: summary, aggregate table, stratified table, findings, confidence, sample sizes, limitations, and governance recommendation

#### Scenario: Report flags low sample sizes
- **WHEN** any variant-state cell in the report has N < 30
- **THEN** the report includes a `⚠ Insufficient data` marker for that cell and notes it in the limitations section

#### Scenario: Report does not make causal claims
- **WHEN** the experiment shows a positive effect
- **THEN** the report language uses "associated with" and "observed" — never "caused" or "proved"

### Requirement: Weekly batch report generation
The system SHALL generate learning reports weekly via the circulation job for all active experiments that have been running for at least 14 days and have at least 30 users per variant. Experiments not meeting these criteria SHALL be skipped with a `minimum_duration_or_sample_not_met` status. Generated reports SHALL be persisted and flagged for governance review.

#### Scenario: Experiment meets generation criteria
- **WHEN** experiment `exp_empathy_001` has been active for 21 days with 85 users per variant
- **THEN** a learning report is generated and stored with `review_status: "pending_review"`

#### Scenario: Experiment below minimum duration
- **WHEN** experiment `exp_density_001` has been active for only 10 days
- **THEN** report generation is skipped with status `minimum_duration_or_sample_not_met`

#### Scenario: Experiment below minimum sample
- **WHEN** experiment `exp_pressure_001` has been active for 30 days but only 18 users per variant
- **THEN** report generation is skipped with status `minimum_duration_or_sample_not_met`

### Requirement: Governance review workflow for insights
Each learning insight SHALL enter a `pending_review` status upon generation. Governance reviewers SHALL be able to: (a) view the full attribution chain for any finding, (b) approve the insight as valid, (c) reject the insight with a reason, or (d) archive the insight. Only `approved` insights MAY feed into policy recommendation or shadow adaptation. Rejected insights SHALL be retained for audit but excluded from downstream processing.

#### Scenario: Insight approval
- **WHEN** a governance reviewer approves insight `insight_42`
- **THEN** the insight's `review_status` changes to `approved` and it becomes eligible for policy recommendation

#### Scenario: Insight rejection with reason
- **WHEN** a governance reviewer rejects insight `insight_43` with reason "sample too small for action"
- **THEN** the insight's `review_status` changes to `rejected`, the reason is stored, and the insight is excluded from downstream processing

#### Scenario: Unreviewed insight is not applied
- **WHEN** the policy recommender runs and encounters an insight with `review_status: "pending_review"`
- **THEN** the insight is skipped — only `approved` insights inform recommendations

### Requirement: Forbidden optimization targets
The system SHALL NOT generate learning insights or reports targeting the following metrics as optimization objectives: screen_time, session_frequency, session_duration, notification_open_rate, app_open_rate, or any metric that measures platform engagement rather than user behavioral activation. The system SHALL enforce this prohibition at the insight generation layer, rejecting any attempt to compute insights against forbidden targets.

#### Scenario: Forbidden metric rejected
- **WHEN** an insight generation request targets `screen_time` as the primary outcome
- **THEN** the system rejects the request with `forbidden_target` error

#### Scenario: Allowed metric proceeds
- **WHEN** an insight generation request targets `action_rate` (recommendation engagement) as the primary outcome
- **THEN** the system proceeds with insight generation
