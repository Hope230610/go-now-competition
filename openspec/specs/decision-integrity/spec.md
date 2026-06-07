## ADDED Requirements

### Requirement: Decision integrity response
The system SHALL include a `decision_integrity` field in every `AnalyzeResponse` that declares the integrity state of the pipeline execution.

#### Scenario: Healthy pipeline execution
- **WHEN** the pipeline completes all steps via LLM path with no fallbacks
- **THEN** `decision_integrity.status` is `"healthy"`, `fallback_count` is 0, and all `decision_source` values are `"llm"`

#### Scenario: Partially degraded pipeline
- **WHEN** the pipeline completes with at least one step using rule-based fallback but not all steps
- **THEN** `decision_integrity.status` is `"partial_degraded"`, `degraded_steps` lists the affected step names, and `fallback_count` equals the number of fallback steps

#### Scenario: Fully degraded pipeline
- **WHEN** the pipeline completes with all steps using rule-based fallback
- **THEN** `decision_integrity.status` is `"full_degraded"` and `fallback_count` equals the total number of steps

### Requirement: Per-step decision source attribution
The system SHALL declare the execution path for each pipeline step in `decision_source`, using one of three values: `"llm"`, `"rule"`, or `"none"`.

#### Scenario: Step executed via LLM
- **WHEN** emotion analysis step succeeds via LLM call without fallback
- **THEN** `decision_source["emotion_analysis"]` is `"llm"`

#### Scenario: Step used rule-based fallback
- **WHEN** emotion analysis step fails LLM call and falls back to keyword matching
- **THEN** `decision_source["emotion_analysis"]` is `"rule"`

#### Scenario: Step was not attempted
- **WHEN** scoring rerank step is skipped because no scoring service was provided
- **THEN** `decision_source["scoring"]` is `"none"`

### Requirement: Integrity tracking for scoring, behavioral_state, and constraint_gate
The system SHALL record `fallback_used` entries for the scoring rerank, behavioral state loading, and constraint gate steps.

#### Scenario: Scoring rerank succeeds
- **WHEN** scoring service resolves and rerank is applied
- **THEN** `context.fallback_used["scoring"]` is `False`

#### Scenario: Scoring rerank fails
- **WHEN** scoring service returns None or raises exception
- **THEN** `context.fallback_used["scoring"]` is `True`

#### Scenario: Behavioral state loading fails
- **WHEN** `BehaviorStateRepository.get_by_user_id` raises an exception
- **THEN** `context.fallback_used["behavioral_state"]` is `True` and the pipeline continues

#### Scenario: Constraint gate fails
- **WHEN** constraint gate raises an exception
- **THEN** `context.fallback_used["constraint_gate"]` is `True` and the pipeline continues without filtering

### Requirement: Backward-compatible response schema
The `decision_integrity` field SHALL default to `None` when not populated, ensuring existing API consumers are unaffected.

#### Scenario: Field present in response
- **WHEN** a client receives an `AnalyzeResponse`
- **THEN** the response includes `decision_integrity` as a top-level field (may be `None` in error paths)

#### Scenario: Field structure
- **WHEN** `decision_integrity` is present and non-null
- **THEN** it contains `status` (string), `degraded_steps` (list of strings), `fallback_count` (int), and `decision_source` (dict mapping step name to source string)
