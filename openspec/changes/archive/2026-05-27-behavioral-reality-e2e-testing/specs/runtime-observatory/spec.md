## ADDED Requirements

### Requirement: Observatory test harness
The RuntimeObservatoryService SHALL expose test hooks for injecting degradation scenarios and verifying remediation directives without requiring real behavioral data.

#### Scenario: Inject loop scenario
- **WHEN** the observatory test hook is called with `inject_scenario("loop", same_archetype_count=4)`
- **THEN** the observatory SHALL detect a recommendation_loop and return the detection result

#### Scenario: Inject fatigue cascade
- **WHEN** the observatory test hook is called with `inject_scenario("fatigue_cascade", severity="critical")`
- **THEN** the observatory SHALL detect a fatigue_cascade AND produce a RemediationDirective

#### Scenario: Reset observatory state
- **WHEN** the observatory test hook is called with `reset_state()`
- **THEN** all injected scenarios SHALL be cleared and the health score SHALL reset to default

### Requirement: Remediation directive validation
The observatory test harness SHALL validate that generated RemediationDirectives have correct action types and parameters.

#### Scenario: Directive action type validation
- **WHEN** a RemediationDirective is generated for recommendation_loop
- **THEN** the action SHALL be one of: "increase_novelty_boost", "diversify_archetypes", "extend_cooldown"

#### Scenario: Directive applicability check
- **WHEN** a RemediationDirective with action "reduce_intervention_frequency" is generated
- **THEN** the directive SHALL include a valid target (intervention_cooldown or session_frequency)

### Requirement: Observability metrics export
The observatory SHALL export test-friendly metrics for validation: health_score, degradation_signal_count, remediation_directive_count, and audit_entry_count per pipeline run.

#### Scenario: Metrics available after pipeline run
- **WHEN** a full pipeline run completes
- **THEN** observability metrics SHALL be queryable via the observatory test hook
- **THEN** metrics SHALL include all four counter types
