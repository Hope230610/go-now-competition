## ADDED Requirements

### Requirement: days_since_last_outing population
The system SHALL populate `MotivationalContext.days_since_last_outing` from the user's most recent session data. The field SHALL be `null` when no sessions exist.

#### Scenario: User with recent session
- **WHEN** a user's last session was 3 days ago
- **THEN** `motivational_context.days_since_last_outing` is `3`

#### Scenario: User with no sessions
- **WHEN** a user has no sessions
- **THEN** `motivational_context.days_since_last_outing` is `null`

### Requirement: Cold-start encouragement message
The encouragement service SHALL return a specific warm welcome message for users with fewer than 3 sessions.

#### Scenario: User with < 3 sessions
- **WHEN** a user has fewer than 3 sessions requests encouragement
- **THEN** the response message is "想出门的时候随时找我" with context_type "steady"

#### Scenario: User with >= 3 sessions
- **WHEN** a user with 5+ sessions requests encouragement
- **THEN** the normal encouragement logic applies (not the cold-start message)

### Requirement: Crisis-safe encouragement output
The encouragement service SHALL detect high-intensity negative emotional states and return purely supportive messages without any action-pushing language.

#### Scenario: Declining trend with early recovery phase
- **WHEN** `motivational_context.recent_emotion_trend` is "declining" AND `recovery_phase` is "early"
- **THEN** the encouragement message is from a crisis-safe pool (e.g., "我在呢", "不用勉强自己") with context_type "recovery_support"

#### Scenario: Normal emotional state
- **WHEN** `recent_emotion_trend` is "stable" or "improving"
- **THEN** the normal encouragement logic applies

### Requirement: IndexError protection in weekly summary
The weekly summary endpoint SHALL safely handle Recommendations with empty items lists.

#### Scenario: Recommendation with empty items
- **WHEN** a Recommendation has `went_outcome=True` but empty `items` list
- **THEN** the weekly summary processes it without error, skipping metadata extraction

### Requirement: ABANDONED signal triggers behavior recomputation
When a stale ActionSession is auto-abandoned during new session creation, the system SHALL immediately trigger `BehaviorAggregator.compute()` to update `UserBehaviorState`.

#### Scenario: New session with stale NAVIGATING action
- **WHEN** a user starts a new analysis while having an ActionSession in NAVIGATING state
- **THEN** the stale session is transitioned to ABANDONED, a behavior event is created, AND `BehaviorAggregator.compute()` is called to recompute UserBehaviorState

#### Scenario: Behavior state reflects abandonment
- **WHEN** a user has 5 consecutive abandonments
- **THEN** `UserBehaviorState.success_signal` decreases and `resistance_level` may increase
