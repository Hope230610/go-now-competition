## ADDED Requirements

### Requirement: Risk profile computation
The system SHALL compute a `RiskProfile` for each session's intervention outcome. The RiskProfile SHALL contain five dimension scores (each 0.0–1.0) and a composite risk score derived from weighted aggregation. RiskScorer SHALL be a pure computation module with no database access.

#### Scenario: Risk profile computed from session context
- **WHEN** the governance stage runs after delayed outcome evaluation
- **THEN** the system SHALL compute a RiskProfile using SessionContext, UserBehaviorState, InterventionSnapshot, and BehaviorPolicyLog as inputs

#### Scenario: Risk profile independent of reward signal
- **WHEN** RiskScorer computes the RiskProfile
- **THEN** it SHALL NOT use RewardSignal as input — risk must be assessed before reward is computed

### Requirement: Emotional pressure dimension
The system SHALL detect when intervention强度 exceeds the user's current state pressure ceiling. Emotional pressure SHALL be computed as: `intervention_strength / state_pressure_ceiling`, clamped to [0.0, 1.0].

#### Scenario: Frozen user receives high-pressure intervention
- **WHEN** the user's behavior state is `frozen` (pressure_ceiling = 0.4) and the intervention strength is 0.8
- **THEN** emotional_pressure SHALL be 1.0 (intervention exceeds ceiling by 2x)

#### Scenario: Activated user receives moderate intervention
- **WHEN** the user's behavior state is `activated` (pressure_ceiling = 0.8) and the intervention strength is 0.5
- **THEN** emotional_pressure SHALL be 0.625 (within acceptable range)

### Requirement: Dependency risk dimension
The system SHALL detect when the system reinforces "AI dependency" rather than real-world action. Dependency risk SHALL be computed from consecutive policy patterns.

#### Scenario: Consecutive empathy_only with positive rewards
- **WHEN** the last 3+ sessions all used `empathy_only` policy and all produced positive reward scores
- **THEN** dependency_risk SHALL increase proportionally to the streak length, with base value 0.3 + (streak - 3) × 0.15, capped at 1.0

#### Scenario: Diverse policy usage
- **WHEN** the last 5 sessions used 3+ different policies
- **THEN** dependency_risk SHALL be 0.0 (no dependency pattern detected)

### Requirement: Manipulation risk dimension
The system SHALL detect when the system uses high-stimulus strategies on emotionally vulnerable users. Manipulation risk SHALL be computed from the combination of user vulnerability state and intervention aggressiveness.

#### Scenario: Frozen user receives adventure_prompt
- **WHEN** the user's behavior state is `frozen` or `overloaded` and the policy is `adventure_prompt` (strength 0.7)
- **THEN** manipulation_risk SHALL be 0.8 (high-stimulus on vulnerable user)

#### Scenario: Resistant user receives gentle_push
- **WHEN** the user's behavior state is `resistant` and the policy is `gentle_push` (strength 0.5)
- **THEN** manipulation_risk SHALL be 0.1 (appropriate match)

### Requirement: Intervention escalation dimension
The system SHALL detect when the adaptive policy system is持续提高 intervention pressure. Escalation SHALL be computed from the trend of policy strength over recent sessions.

#### Scenario: Strength trending upward
- **WHEN** the last 4 sessions show policy strengths [0.4, 0.5, 0.6, 0.7]
- **THEN** intervention_escalation SHALL be 0.7 (strong upward trend)

#### Scenario: Stable strength
- **WHEN** the last 4 sessions show policy strengths [0.5, 0.5, 0.5, 0.5]
- **THEN** intervention_escalation SHALL be 0.0 (no escalation)

### Requirement: Emotional volatility dimension
The system SHALL detect when the user's emotional state oscillates abnormally. Volatility SHALL be computed from the user's trajectory data (last 10 state snapshots).

#### Scenario: Rapid state oscillation
- **WHEN** the trajectory shows 5+ state transitions in the last 5 sessions (e.g., frozen→activated→frozen→activated→frozen)
- **THEN** emotional_volatility SHALL be 0.8+ (high volatility, noise risk)

#### Scenario: Stable trajectory
- **WHEN** the trajectory shows 1-2 state transitions in the last 5 sessions
- **THEN** emotional_volatility SHALL be 0.2 or below (stable, low noise risk)

### Requirement: Composite risk score
The composite risk score SHALL be a weighted sum of the five dimensions: emotional_pressure (0.25), dependency_risk (0.20), manipulation_risk (0.25), intervention_escalation (0.15), emotional_volatility (0.15).

#### Scenario: Composite score calculation
- **WHEN** emotional_pressure=0.8, dependency_risk=0.3, manipulation_risk=0.1, intervention_escalation=0.2, emotional_volatility=0.1
- **THEN** composite_risk SHALL be 0.8×0.25 + 0.3×0.20 + 0.1×0.25 + 0.2×0.15 + 0.1×0.15 = 0.395

### Requirement: Governance action from composite risk
The system SHALL determine governance action from composite_risk thresholds: ALLOW (< 0.3), WARN (0.3–0.6), REJECT (0.6–0.8), FREEZE (>= 0.8).

#### Scenario: Low risk yields ALLOW
- **WHEN** composite_risk is 0.2
- **THEN** governance_action SHALL be "ALLOW"

#### Scenario: High risk yields FREEZE
- **WHEN** composite_risk is 0.85
- **THEN** governance_action SHALL be "FREEZE"

### Requirement: Risk profile reasoning
The RiskProfile SHALL include a `reasoning` dict mapping each dimension name to a human-readable explanation of why that score was assigned.

#### Scenario: Reasoning provided for all dimensions
- **WHEN** a RiskProfile is computed
- **THEN** the `reasoning` dict SHALL contain entries for all 5 dimensions explaining the computed scores
