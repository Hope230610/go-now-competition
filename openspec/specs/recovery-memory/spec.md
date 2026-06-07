## ADDED Requirements

### Requirement: Recommendation context persistence
The system SHALL persist recommendation context metadata in `RecommendationItem.metadata_` JSONB when a recommendation is created. The metadata snapshot SHALL include `location_name`, `activity_type`, `estimated_duration`, and `space_archetype` when available from the pipeline output.

#### Scenario: Context persisted on recommendation creation
- **WHEN** the pipeline generates a recommendation with `location_name: "滨江公园"`, `activity_type: "散步"`, `estimated_duration: 40`
- **THEN** the `RecommendationItem.metadata_` field contains `{"location_name": "滨江公园", "activity_type": "散步", "estimated_duration": 40, "space_archetype": "park", "arch_scores": {...}}`

#### Scenario: Missing context fields degrade gracefully
- **WHEN** the pipeline generates a recommendation without `location_name` (e.g., fallback path)
- **THEN** the `RecommendationItem.metadata_` field contains `{"location_name": null, "activity_type": null, "estimated_duration": null, "space_archetype": null, "arch_scores": {...}}`

#### Scenario: Existing arch_scores preserved
- **WHEN** recommendation context is persisted alongside existing arch_scores
- **THEN** both `arch_scores` and the new context fields coexist in the same metadata_ JSONB object

### Requirement: User memory summary endpoint
The system SHALL expose `GET /api/v1/user/memory/summary` that returns an aggregated memory summary for the authenticated user. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: User with outing history
- **WHEN** a user has 3 completed outings with `went_outcome=true` and `feedback_status=COMPLETED`
- **THEN** the response includes `last_outing` (date, location, activity, satisfaction, mood_after), `days_since_outing`, `total_outings`, `streak`, and `trajectory_hint`

#### Scenario: Trajectory hint from momentum
- **WHEN** the user's `UserBehaviorState.momentum` is `0.5`
- **THEN** `trajectory_hint` is `"improving"`

#### Scenario: Trajectory hint stable range
- **WHEN** the user's `UserBehaviorState.momentum` is `0.1`
- **THEN** `trajectory_hint` is `"stable"`

#### Scenario: Trajectory hint struggling range
- **WHEN** the user's `UserBehaviorState.momentum` is `-0.4`
- **THEN** `trajectory_hint` is `"struggling"`

#### Scenario: No outing history
- **WHEN** a user has no completed outings (`went_outcome=true` with `feedback_status=COMPLETED`)
- **THEN** the response includes `last_outing: null`, `days_since_outing: null`, `total_outings: 0`, `streak: 0`, `trajectory_hint` derived from default momentum (0.0 → "stable")

#### Scenario: Missing location_name in old recommendations
- **WHEN** the most recent outing's `RecommendationItem.metadata_` does not contain `location_name`
- **THEN** `last_outing.location` is `null` and the frontend renders without location context

#### Scenario: Raw momentum never exposed
- **WHEN** the memory summary is computed
- **THEN** the response SHALL NOT contain the raw `momentum` value — only the derived `trajectory_hint` string

### Requirement: User memory timeline endpoint
The system SHALL expose `GET /api/v1/user/memory/timeline` that returns the user's outing history as a recovery trajectory. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: Timeline with outing history
- **WHEN** a user has 5 recommendations with `went_outcome=true` and `feedback_status=COMPLETED`
- **THEN** the response returns up to 20 entries sorted by `feedback_at` DESC, each containing `date`, `location`, `emotion_before`, `satisfaction`, and `mood_after`

#### Scenario: Emotion before joined from analysis
- **WHEN** a timeline entry is constructed
- **THEN** `emotion_before` is read from the `EmotionAnalysis.primary_emotion` associated with the recommendation's session

#### Scenario: Only completed outings included
- **WHEN** a user has recommendations with `went_outcome=false` or `feedback_status=PENDING`
- **THEN** those recommendations are excluded from the timeline

#### Scenario: Empty timeline
- **WHEN** a user has no completed outings
- **THEN** the response returns `{"entries": []}`

#### Scenario: Pagination
- **WHEN** a user requests `?page=2&limit=10`
- **THEN** the response returns entries 11-20 (if available) with correct pagination metadata

### Requirement: Memory data dual-purpose declaration
The system SHALL treat recommendation feedback data as serving dual purposes: (1) API-level aggregation for the existing memory summary and timeline endpoints, and (2) prompt-level memory recall for continuity injection. Both uses read from the same `Recommendation` and `EmotionAnalysis` tables. No data duplication or new storage is required.

#### Scenario: Same data serves both consumers
- **WHEN** a user has a completed outing with `went_out=True`, `mood_after='better'`, and `feedback_at` within 14 days
- **THEN** the same record is queryable by both the memory summary endpoint (existing) and the continuity recall function (new)

#### Scenario: Recall filter is stricter than summary filter
- **WHEN** the memory summary endpoint includes outings with `went_out=True` regardless of `mood_after`
- **THEN** the continuity recall function filters to `mood_after NOT IN ('worse', None)` only
- **AND** the difference in filter strictness does not affect the memory summary endpoint behavior
