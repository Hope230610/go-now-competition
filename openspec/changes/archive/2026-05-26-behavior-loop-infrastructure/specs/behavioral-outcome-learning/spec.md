## ADDED Requirements

### Requirement: Outcome evaluation trigger mechanism
The system SHALL create `PendingEvaluation` records at recommendation persistence time. The `OutcomeTriggerService` SHALL be invoked by `PipelineAdapter._persist_results()` for each `RecommendationItem` created, creating a pending evaluation in the same database transaction.

#### Scenario: Trigger creates pending evaluation
- **WHEN** `PipelineAdapter._persist_results()` saves a new `RecommendationItem`
- **THEN** a `PendingEvaluation` record SHALL be created with `recommendation_item_id`, `user_id`, `created_at`, `valence_at_recommendation`, `status=pending`

#### Scenario: Trigger captures baseline emotion
- **WHEN** the pending evaluation is created
- **THEN** `valence_at_recommendation` SHALL be populated from the session's `EmotionAnalysisOutput.valence`

#### Scenario: No trigger for fallback recommendations
- **WHEN** the pipeline produced a fallback/degraded recommendation (no full pipeline execution)
- **THEN** no pending evaluation SHALL be created

### Requirement: Delayed evaluation via circulation pipeline
The system SHALL evaluate pending recommendations through a new orchestrator stage `DELAYED_OUTCOME_EVALUATION`. This stage SHALL scan for `PendingEvaluation` records where the evaluation window (24h or 7d) has elapsed and `status=pending`, then execute the existing `OutcomeEvaluator` and `BehavioralCompletionDetector` logic.

#### Scenario: Due evaluations are processed
- **WHEN** the `DELAYED_OUTCOME_EVALUATION` stage runs and finds due pending evaluations
- **THEN** each SHALL be evaluated using the existing `OutcomeEvaluator.evaluate()` and `BehavioralCompletionDetector.detect_completion()` functions

#### Scenario: Evaluation updates pending record
- **WHEN** an evaluation completes
- **THEN** the `PendingEvaluation.status` SHALL be updated to `completed` and an `OutcomeEvaluationRecord` SHALL be created

#### Scenario: Batch processing limits load
- **WHEN** more than 50 evaluations are due in a single circulation cycle
- **THEN** the stage SHALL process at most 50 per cycle, leaving the rest for subsequent cycles
