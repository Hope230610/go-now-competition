## Why

Go Now has a stable P1 MVP: 14-step AI Pipeline, Emotion Taxonomy, Recommendation Engine, Behavior Control Layer, and full test coverage (602 tests). The system can generate emotion-aware recommendations, but lacks the feedback loops needed to **improve over time**. Without user behavior data and feedback signals, the scoring engine operates on fixed weights with no learning path. P2 bridges this gap — moving from "AI recommends" to "AI recommends, learns, and adapts."

## What Changes

- **Place Emotion Tagging enhancements**: Extend `PlaceEmotion` with contextual attributes (atmosphere, crowd level, indoor/outdoor), support dynamic tag updates from user feedback signals, and enable secondary emotion states beyond the current primary label.
- **User Behavior Event Logging**: New `UserBehaviorEvent` model to capture atomic action events (visit, save, unsave, click-through, dwell) with device identity and timestamps. Complements existing `UserBehaviorState` (aggregate) with per-event granularity.
- **Recommendation Feedback System**: Structured `RecommendationFeedback` model for explicit (like/dislike/skip) and implicit (click-through, dwell time) signals per recommendation item. Feeds into `ScoringService.history_boost` and `ScoringService._place_type_success`.
- **Pipeline integration**: ScoringService receives feedback-derived success rates. No changes to existing pipeline steps — only data enrichment at the scoring layer.
- **API endpoints**: New routes for behavior events (`/sessions/{id}/behaviors`), recommendation feedback (`/sessions/{id}/recommendations/{item_id}/feedback`), and place tag updates (`/places/{id}/tags`).
- **Alembic migration 013**: New tables for `user_behavior_events`, `recommendation_feedback`; ALTER `place_emotions` to add contextual attributes.

## Capabilities

### New Capabilities
- `place-emotion-tags`: Enhanced emotion-contextual tagging for places with dynamic updates from feedback and contextual attributes (atmosphere, crowd, indoor/outdoor classification)
- `user-behavior-events`: Atomic per-action behavior event logging (visit, save, unsave, click-through, dwell) with device identity correlation
- `recommendation-feedback`: Structured explicit and implicit feedback collection per recommendation, feeding into scoring success rates

### Modified Capabilities
- `minimal-scoring`: ScoringService gains feedback-derived success_rate enrichment — existing weight structure unchanged, but history_boost now receives real signal
- `feedback-collection`: Existing feedback endpoint extended to accept structured recommendation-level feedback (not just session-level)

## Impact

| Area | Impact |
|------|--------|
| Database | 2 new tables (`user_behavior_events`, `recommendation_feedback`), 1 ALTER (`place_emotions` adds `contextual_attrs` JSONB) |
| Models | 2 new SQLAlchemy models, 1 model extension |
| API | 3 new endpoint groups (behaviors, recommendation feedback, place tags) |
| Services | `ScoringService` enriched with feedback success rates; new `BehaviorEventService`, `RecommendationFeedbackService` |
| Pipeline | No step changes — only scoring data enrichment via existing `PipelineAdapter` |
| Tests | ~50-80 new tests across models, services, API, and integration |
| Dependencies | No new external dependencies |
| Breaking changes | None — all additions, no modifications to existing interfaces |
