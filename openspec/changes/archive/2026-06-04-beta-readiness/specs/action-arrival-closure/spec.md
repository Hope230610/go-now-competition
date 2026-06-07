## MODIFIED Requirements

### Requirement: Abandonment triggers behavior recomputation
When a stale ActionSession is auto-abandoned during new session creation, the system SHALL immediately trigger `BehaviorAggregator.compute()` to update `UserBehaviorState`. The recomputation SHALL happen synchronously before the new session's pipeline begins, ensuring the behavior model reflects the abandonment before generating new recommendations.

#### Scenario: Auto-abandon with immediate recomputation
- **WHEN** `process_analyze_request()` detects a stale NAVIGATING/DEPARTED ActionSession
- **THEN** the system: (1) transitions to ABANDONED, (2) creates UserBehaviorEvent, (3) calls BehaviorAggregator.compute(), (4) upserts UserBehaviorState, (5) proceeds with new session creation

#### Scenario: Abandonment affects next recommendation
- **WHEN** a user abandons a "quiet_cafe" recommendation and immediately starts a new analysis
- **THEN** the new recommendation pipeline runs with updated UserBehaviorState reflecting the abandonment, potentially recommending a different scene type
