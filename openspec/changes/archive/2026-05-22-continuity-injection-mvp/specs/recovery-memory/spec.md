## ADDED Requirements

### Requirement: Memory data dual-purpose declaration
The system SHALL treat recommendation feedback data as serving dual purposes: (1) API-level aggregation for the existing memory summary and timeline endpoints, and (2) prompt-level memory recall for continuity injection. Both uses read from the same `Recommendation` and `EmotionAnalysis` tables. No data duplication or new storage is required.

#### Scenario: Same data serves both consumers
- **WHEN** a user has a completed outing with `went_out=True`, `mood_after='better'`, and `feedback_at` within 14 days
- **THEN** the same record is queryable by both the memory summary endpoint (existing) and the continuity recall function (new)

#### Scenario: Recall filter is stricter than summary filter
- **WHEN** the memory summary endpoint includes outings with `went_out=True` regardless of `mood_after`
- **THEN** the continuity recall function filters to `mood_after NOT IN ('worse', None)` only
- **AND** the difference in filter strictness does not affect the memory summary endpoint behavior
