## MODIFIED Requirements

### Requirement: Scoring step insertion point
The system SHALL execute the scoring step after archetype selection (Step 2.7) and before LLM expression generation (Step 3). When scoring rerank fails or is skipped, the system SHALL record the failure in `context.fallback_used["scoring"]`.

#### Scenario: Scoring rerank selects top candidate
- **WHEN** the pipeline reaches the scoring step with N ranked archetypes from the constraint gate
- **THEN** each archetype receives a computed score, candidates are re-ranked by score, and the highest-scoring archetype becomes the selected candidate for expression generation

#### Scenario: Scoring step is optional (backward compatible)
- **WHEN** no scoring service is provided to the pipeline
- **THEN** the pipeline executes without the scoring step, preserving current behavior

#### Scenario: Scoring rerank failure is tracked
- **WHEN** the scoring service raises an exception or returns None
- **THEN** `context.fallback_used["scoring"]` is set to `True` and the pipeline continues with the pre-rerank selection

## ADDED Requirements

### Requirement: Scoring rerank integrity tracking
The scoring rerank step SHALL participate in the pipeline integrity system by recording its execution state.

#### Scenario: Scoring rerank executed successfully
- **WHEN** the scoring service resolves and produces scored candidates
- **THEN** `context.fallback_used["scoring"]` is `False` and `context.rerank_applied` is `True`

#### Scenario: Scoring rerank not attempted
- **WHEN** the scoring factory is `None` or resolves to `None`
- **THEN** `context.fallback_used["scoring"]` is `True` and `context.rerank_applied` remains `False`
