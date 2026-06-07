## ADDED Requirements

### Requirement: Automated remediation triggers
The RuntimeObservatoryService SHALL dispatch automated remediation actions when degradation signals are detected, via the BehaviorRuntimeOrchestrator. When a degradation signal exceeds its severity threshold, the observatory SHALL produce a RemediationDirective that the orchestrator applies to the user's next circulation run. Detection-only behavior is extended to detection-plus-response.

#### Scenario: Loop detection triggers intervention cooldown
- **WHEN** recommendation_loop is flagged with severity "warning"
- **THEN** the observatory SHALL produce a RemediationDirective with action "increase_novelty_boost" and the orchestrator SHALL apply it during the next adaptive_refresh stage

#### Scenario: Fatigue cascade triggers pacing adjustment
- **WHEN** fatigue_cascade is flagged with severity "critical"
- **THEN** the observatory SHALL produce a RemediationDirective with action "reduce_intervention_frequency" and the orchestrator SHALL apply it to the intervention_cooldown state

#### Scenario: Healthy runtime produces no remediation
- **WHEN** no degradation signals are flagged
- **THEN** no RemediationDirectives SHALL be produced

### Requirement: Runtime health score
The RuntimeObservatoryService SHALL compute a composite runtime health score from individual degradation signals. The health score SHALL be recomputed as the final observability stage of each orchestration circulation run, incorporating the latest stage results.

#### Scenario: Healthy runtime
- **WHEN** no degradation signals are flagged
- **THEN** the health score SHALL be ≥ 0.8

#### Scenario: Degraded runtime
- **WHEN** 2 or more degradation signals are flagged
- **THEN** the health score SHALL be ≤ 0.5

#### Scenario: Critical runtime
- **WHEN** fatigue_cascade OR recommendation_loop is flagged with severity "critical"
- **THEN** the health score SHALL be ≤ 0.3

#### Scenario: Health score updated per circulation
- **WHEN** the orchestrator completes an observability stage
- **THEN** the health score SHALL be recomputed with the latest behavioral state data

## MODIFIED Requirements

### Requirement: Recommendation loop detection
The RuntimeObservatoryService SHALL detect recommendation loops by scanning the user's recent recommendation history for repeated archetype patterns. When a loop is detected, the observatory SHALL produce a RemediationDirective for the orchestrator to apply, extending detection from passive reporting to active remediation triggering.

#### Scenario: Loop detected (same archetype 3+ sessions)
- **WHEN** the same recommendation archetype appears in 3 or more of the user's last 5 sessions
- **THEN** the system SHALL flag a recommendation_loop with severity "warning" AND produce a RemediationDirective with action "increase_novelty_boost"

#### Scenario: No loop detected
- **WHEN** all recent sessions recommend different archetypes
- **THEN** recommendation_loop SHALL be None AND no RemediationDirective SHALL be produced

### Requirement: Fatigue cascade detection
The system SHALL detect fatigue cascades by correlating rising fatigue_level with declining activation success. When a cascade is detected with "critical" severity, the observatory SHALL produce a RemediationDirective that the orchestrator applies to reduce intervention frequency.

#### Scenario: Fatigue cascade in progress
- **WHEN** fatigue_level has increased for 3+ consecutive sessions AND success_signal has decreased for 2+ consecutive sessions
- **THEN** the system SHALL flag fatigue_cascade with the rate of degradation AND (if critical) produce a RemediationDirective

#### Scenario: Fatigue stable
- **WHEN** fatigue_level is stable or declining
- **THEN** fatigue_cascade SHALL be None
