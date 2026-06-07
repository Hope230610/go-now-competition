## ADDED Requirements

### Requirement: Append-only governance event log
The system SHALL maintain an append-only governance event log in the `governance_audit_log` table. All governance decisions (risk scoring, reward validation, adaptive pause) SHALL be recorded. Entries SHALL NEVER be updated or deleted.

#### Scenario: Every governance stage produces audit entry
- **WHEN** the governance pipeline runs for a session
- **THEN** audit log entries SHALL be created for each stage: risk_scored, reward_computed, reward_accepted/rejected/ignored, adaptive_learning_paused (if triggered)

#### Scenario: No UPDATE or DELETE on audit log
- **WHEN** an application attempts to UPDATE or DELETE a row in `governance_audit_log`
- **THEN** the operation SHALL be rejected at the ORM/database level

### Requirement: Event type taxonomy
The governance audit log SHALL support the following event types: `risk_scored`, `reward_computed`, `reward_accepted`, `reward_rejected`, `reward_ignored`, `adaptive_learning_paused`, `adaptive_learning_resumed`, `adaptive_layer_bypassed`, `capability_resolved`, `capability_enforced`, `capability_revoked`, `capability_restored`, `shadow_proposed`, `shadow_blocked`.

#### Scenario: Risk scoring event
- **WHEN** RiskScorer computes a RiskProfile
- **THEN** a `risk_scored` event SHALL be logged with event_payload containing the full RiskProfile

#### Scenario: Reward accepted event
- **WHEN** PreRewardValidator produces ACCEPT decision
- **THEN** a `reward_accepted` event SHALL be logged with event_payload containing the ValidationDecision

#### Scenario: New capability events logged
- **WHEN** the CapabilityResolver produces a CapabilityPermissions
- **THEN** a `capability_resolved` event SHALL be logged with the full permissions and reason

#### Scenario: Shadow events logged on blocked writes
- **WHEN** WRITE_POLICY=False and proposed weights are computed
- **THEN** a `shadow_blocked` event SHALL be logged with proposed values and blocking capability

### Requirement: Extended audit log schema
The `governance_audit_log` table SHALL be extended with: `event_type` (String, indexed), `event_payload` (JSONB), `risk_snapshot` (JSONB, nullable), `decision_trace` (JSONB, nullable). Existing columns (user_id, signal_key, creation_rationale, usage_context, enforcement_point, timestamp) SHALL be preserved.

#### Scenario: Extended columns populated
- **WHEN** a `reward_rejected` event is logged
- **THEN** event_type SHALL be "reward_rejected", event_payload SHALL contain the ValidationDecision, risk_snapshot SHALL contain the RiskProfile, and decision_trace SHALL contain the decision pathway

#### Scenario: Backward compatibility
- **WHEN** existing governance dimension validation events are logged
- **THEN** they SHALL continue to use the existing columns (signal_key, creation_rationale, etc.) with event_type set to the appropriate value

### Requirement: Risk snapshot in audit entry
Each governance audit entry SHALL include the RiskProfile as `risk_snapshot` when available. This enables replay and forensic analysis of why a particular governance decision was made.

#### Scenario: Risk snapshot present for reward events
- **WHEN** a reward_accepted or reward_rejected event is logged
- **THEN** risk_snapshot SHALL contain the full 5-dimension RiskProfile that informed the decision

#### Scenario: Risk snapshot absent for dimension validation
- **WHEN** a creation/scoring validation event is logged (governance_v2 path)
- **THEN** risk_snapshot MAY be null (not applicable to dimension-level governance)

### Requirement: Audit trail is replayable
All governance decisions SHALL be deterministically replayable from the audit log. Given the same input context, the same sequence of audit events SHOULD be producible.

#### Scenario: Forensic replay
- **WHEN** an auditor queries all events for a specific user_id in a time range
- **THEN** the events SHALL form a complete, ordered timeline of all governance decisions for that user
