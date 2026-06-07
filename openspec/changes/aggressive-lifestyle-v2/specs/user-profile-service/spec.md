## ADDED Requirements

### Requirement: Unified profile API endpoint
The system SHALL expose `GET /api/v1/user/profile` that returns a unified user profile aggregating behavior state, preference signals, recovery cycle, and temporal patterns. The endpoint SHALL resolve user identity from middleware-injected `request.state.user_id`.

#### Scenario: Full profile for active user
- **WHEN** a user with >= 10 sessions requests their profile
- **THEN** the response contains `behavior_state` (current_state, momentum, resistance_level, fatigue_level), `preferences` (top 5 preference signals with values), `recovery` (recovery_velocity, resilience_score, stabilization_window), `temporal` (preferred_time_slots, preferred_days, session_frequency), `summary_stats` (total_sessions, total_outings, avg_satisfaction, streak_days)

#### Scenario: Cold-start profile for new user
- **WHEN** a user with < 5 sessions requests their profile
- **THEN** the response contains `behavior_state` with default values, empty `preferences`, null `recovery`, null `temporal`, and `summary_stats` with actual counts, plus `cold_start: true`

#### Scenario: Profile data freshness
- **WHEN** the profile is requested
- **THEN** all preference signals SHALL have decay applied (exponential half-life) before inclusion, consistent with `PreferenceProfileBuilder` behavior

### Requirement: Profile service composition
The system SHALL implement a `UserProfileService` that composes data from `BehaviorAggregator`, `PreferenceProfileBuilder`, `RecoveryProfileManager`, and `TemporalBehaviorProfile`. The service SHALL NOT expose raw internal model fields — only user-facing summarized data.

#### Scenario: Data aggregation
- **WHEN** `UserProfileService.get_profile(user_id)` is called
- **THEN** it queries `UserBehaviorState`, `PreferenceSignal`, `RecoveryCycleProfile`, and `TemporalBehaviorProfile` in parallel using `asyncio.gather` and returns a unified `UserProfileResponse` Pydantic model

#### Scenario: Missing subsystem data
- **WHEN** a user has `UserBehaviorState` but no `RecoveryCycleProfile` (requires >= 3 sessions)
- **THEN** the profile returns `recovery: null` while other sections are populated

### Requirement: Profile response schema
The profile response SHALL include a `motivational_context` field containing structured data for the frontend to render personalized encouragement: `recent_emotion_trend` (improving/stable/declining), `days_since_last_outing`, `recovery_phase` (early/mid/stabilized), `highlight` (e.g., "连续3天出门" or "最喜欢安静咖啡馆").

#### Scenario: Improving trend highlight
- **WHEN** a user's last 3 sessions show increasing satisfaction (3→4→5)
- **THEN** `motivational_context.recent_emotion_trend` is "improving" and `highlight` contains a positive observation

#### Scenario: Streak highlight
- **WHEN** a user has gone out 3 consecutive days
- **THEN** `motivational_context.highlight` is "连续3天出门了，状态在变好"
