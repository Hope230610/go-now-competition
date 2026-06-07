## MODIFIED Requirements

### Requirement: L3 ignition gate criteria (from runtime-ignition proposal)

The L3 gate for runtime-ignition SHALL verify decision integrity observability, not just pipeline completion.

#### Scenario: L3 gate passes with healthy integrity
- **WHEN** the pipeline completes with `decision_integrity.status == "healthy"`
- **THEN** L3 criteria are met

#### Scenario: L3 gate detects partial degradation
- **WHEN** the pipeline completes with `decision_integrity.status == "partial_degraded"`
- **THEN** L3 criteria are met with a warning noting degraded steps

#### Scenario: L3 gate rejects full degradation
- **WHEN** the pipeline completes with `decision_integrity.status == "full_degraded"`
- **THEN** L3 criteria are NOT met and the issue is escalated
