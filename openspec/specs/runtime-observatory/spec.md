## ADDED Requirements

### Requirement: Recommendation loop detection
The RuntimeObservatoryService SHALL detect recommendation loops by scanning the user's recent recommendation history for repeated archetype patterns. When a loop is detected, the observatory SHALL produce a RemediationDirective for the orchestrator to apply, extending detection from passive reporting to active remediation triggering.

#### Scenario: Loop detected (same archetype 3+ sessions)
- **WHEN** the same recommendation archetype appears in 3 or more of the user's last 5 sessions
- **THEN** the system SHALL flag a recommendation_loop with severity "warning" AND produce a RemediationDirective with action "increase_novelty_boost"

#### Scenario: No loop detected
- **WHEN** all recent sessions recommend different archetypes
- **THEN** recommendation_loop SHALL be None AND no RemediationDirective SHALL be produced

### Requirement: Emotional recurrence detection
The system SHALL detect emotional recurrence by analyzing whether the same primary emotion persists across consecutive sessions without resolution.

#### Scenario: Unresolved emotion pattern
- **WHEN** the user's primary emotion is the same in 4 or more consecutive sessions AND mood_after is "same" or "worse" in those sessions
- **THEN** the system SHALL flag emotional_recurrence with the persistent emotion label

#### Scenario: Emotion resolved between sessions
- **WHEN** the user's primary emotion repeats but mood_after is "better" or "much_better"
- **THEN** emotional_recurrence SHALL NOT be flagged (emotion is being processed)

### Requirement: Fatigue cascade detection
The system SHALL detect fatigue cascades by correlating rising fatigue_level with declining activation success. When a cascade is detected with "critical" severity, the observatory SHALL produce a RemediationDirective that the orchestrator applies to reduce intervention frequency.

#### Scenario: Fatigue cascade in progress
- **WHEN** fatigue_level has increased for 3+ consecutive sessions AND success_signal has decreased for 2+ consecutive sessions
- **THEN** the system SHALL flag fatigue_cascade with the rate of degradation AND (if critical) produce a RemediationDirective

#### Scenario: Fatigue stable
- **WHEN** fatigue_level is stable or declining
- **THEN** fatigue_cascade SHALL be None

### Requirement: Motivation decay detection
The system SHALL detect motivation decay by tracking whether motivation message effectiveness (measured by action conversion) is declining over time.

#### Scenario: Motivation messages losing effectiveness
- **WHEN** the average satisfaction score for sessions with motivation messages has declined by ≥ 20% over the last 10 sessions compared to the prior 10 sessions
- **THEN** the system SHALL flag motivation_decay

#### Scenario: Insufficient data for decay detection
- **WHEN** the user has fewer than 20 completed sessions with feedback
- **THEN** motivation_decay SHALL be None (insufficient data)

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

---

## ADDED (behavioral-reality-e2e-testing)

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
