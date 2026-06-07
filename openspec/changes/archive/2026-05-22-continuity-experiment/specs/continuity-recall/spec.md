## MODIFIED Requirements

### Requirement: Memory recall observability
The system SHALL log memory recall events via structlog with fields: `user_id`, `recall_found` (bool), `memory_injected` (bool), `outings_eligible` (int). Additionally, when an experiment suppresses memory injection, the system SHALL log an `experiment.memory_suppressed` event with `user_id` and `variant`.

#### Scenario: Recall event logged
- **WHEN** the memory enrichment function executes
- **THEN** a structlog event `pipeline.memory_recall` is emitted with the fields above

#### Scenario: Experiment suppression logged
- **WHEN** the session has `experiment_context.variant="Control"` and a qualifying memory recall was suppressed
- **THEN** a structlog event `experiment.memory_suppressed` is emitted with `user_id` and `variant="Control"`
