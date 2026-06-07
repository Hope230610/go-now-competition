## ADDED Requirements

### Requirement: Enforcement at AdaptiveScoringService entry
AdaptiveScoringService SHALL check `capabilities.LEARN` and `capabilities.PERSONALIZE` at the start of `score_candidates()`. If either is False, it SHALL fall back to base ScoringService weights immediately. The check SHALL be a single guard clause, not distributed throughout the method.

#### Scenario: LEARN=False triggers fallback
- **WHEN** AdaptiveScoringService receives capabilities with LEARN=False
- **THEN** it SHALL use base ScoringService weights for all candidates

#### Scenario: PERSONALIZE=False triggers fallback
- **WHEN** AdaptiveScoringService receives capabilities with PERSONALIZE=False but LEARN=True
- **THEN** it SHALL use base ScoringService weights (preference profile ignored)

### Requirement: Enforcement at AdaptivePolicyEngine entry
AdaptivePolicyEngine SHALL check `capabilities.WRITE_POLICY` at the start of `select_policy()`. If False, it SHALL return the base policy decision without preference overrides. If `capabilities.EXPERIMENT` is False, it SHALL exclude exploration policies from the candidate set.

#### Scenario: WRITE_POLICY=False returns base policy
- **WHEN** AdaptivePolicyEngine receives capabilities with WRITE_POLICY=False
- **THEN** it SHALL delegate to base select_policy() without preference overrides

#### Scenario: EXPERIMENT=False excludes exploration
- **WHEN** AdaptivePolicyEngine receives capabilities with EXPERIMENT=False
- **THEN** `adventure_prompt` SHALL be excluded from candidate policies

### Requirement: Enforcement at AdaptiveInterventionDial entry
AdaptiveInterventionDial SHALL check `capabilities.WRITE_POLICY` at the start of `calibrate()`. If False, it SHALL delegate to base calibrate() without preference-driven adjustments.

#### Scenario: WRITE_POLICY=False uses base calibration
- **WHEN** AdaptiveInterventionDial receives capabilities with WRITE_POLICY=False
- **THEN** it SHALL use base calibrate() result without preference adjustments

### Requirement: Enforcement at LongitudinalPreferenceState update
LongitudinalPreferenceState updates SHALL check `capabilities.MEMORY_MUTATION`. If False, the update SHALL be skipped and the existing state returned unchanged.

#### Scenario: MEMORY_MUTATION=False blocks write
- **WHEN** a longitudinal preference update is attempted with MEMORY_MUTATION=False
- **THEN** the update SHALL be skipped and the existing state returned

### Requirement: Capabilities passed through pipeline context
Capabilities SHALL be resolved once per governance stage and passed through pipeline context as `context["capability_permissions"]`. Adaptive services SHALL read capabilities from context, not re-resolve them.

#### Scenario: Single resolution per session
- **WHEN** the governance stage resolves capabilities
- **THEN** the same CapabilityPermissions SHALL be used by all adaptive services in that session
