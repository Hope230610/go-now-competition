## 1. Backend — Recommendation Context Persistence

- [x] 1.1 Create Pydantic model `RecommendationContextSnapshot` in `schemas/recommendation.py` defining the metadata_ shape: `location_name`, `activity_type`, `estimated_duration`, `space_archetype`, `arch_scores`. All fields optional except `arch_scores`. **Governance: No pipeline change. New schema only.**
- [x] 1.2 Modify `PipelineAdapter._persist_results()` in `services/pipeline_adapter.py` to extract `location_name`, `activity_type`, `estimated_duration`, `space_archetype` from the pipeline result and merge them into `RecommendationItem.metadata_` alongside existing `arch_scores`. Validate with `RecommendationContextSnapshot`. **Governance: Persist logic change. No pipeline step modification. No new LLM calls.**
- [ ] 1.3 Verify existing tests still pass after persist logic change. Add unit test for metadata_ containing both arch_scores and context fields. **Governance: None.**

## 2. Backend — Repository Methods

- [x] 2.1 Add `get_completed_outings(user_id, limit, offset)` to `repositories/recommendation.py`. Query: `Recommendation` where `user_id=X AND went_out=True AND feedback_status=COMPLETED`, order by `feedback_at DESC`. Eager-load `items` and `session`. **Governance: No schema change. New query only.**
- [x] 2.2 Add `get_outing_count(user_id)` to `repositories/recommendation.py`. Query: count of `Recommendation` where `user_id=X AND went_out=True AND feedback_status=COMPLETED`. **Governance: None.**
- [ ] 2.3 Add unit tests for both repository methods with mock data (0 outings, 1 outing, 5+ outings). **Governance: None.**

## 3. Backend — Memory Service & API

- [x] 3.1 Create `services/memory/__init__.py` and `services/memory/memory_service.py`. Implement `get_memory_summary(user_id)` — reads last outing from `get_completed_outings(limit=1)`, computes `days_since_outing`, `total_outings` from `get_outing_count()`, `streak` from consecutive outings, `trajectory_hint` from `UserBehaviorState.momentum` (thresholds: >0.3=improving, <-0.3=struggling, else stable). **Governance: No LLM. Pure DB reads + arithmetic.**
- [x] 3.2 Implement `get_memory_timeline(user_id, page, limit)` — reads completed outings, joins `EmotionAnalysis` for `emotion_before`, returns paginated timeline entries. **Governance: None.**
- [x] 3.3 Create Pydantic response schemas in `schemas/memory.py`: `MemorySummaryResponse`, `LastOutingContext`, `MemoryTimelineResponse`, `TimelineEntry`. **Governance: None.**
- [x] 3.4 Create `api/v1/memory.py` with `GET /api/v1/user/memory/summary` and `GET /api/v1/user/memory/timeline` endpoints. Register router in `api/v1/__init__.py`. **Governance: New API endpoints. No existing endpoints modified.**
- [ ] 3.5 Write integration tests for both endpoints: happy path, empty state, missing location_name, pagination. **Governance: None.**

## 4. Backend — Discovery Service & API

- [x] 4.1 Create `services/discovery/__init__.py` and `services/discovery/feed_aggregator.py`. Implement `get_space_curation(emotion, intensity)` — reads space archetypes from `SpecRegistry`, filters by stimulation_level and recovery_alignment matching the emotion's cognitive attributes. Returns 2-3 cards with `space_type`, `title`, `emotion_match_reason`, `tags`. **Governance: No LLM. Rule-based filtering of existing spec data.**
- [x] 4.2 Implement `get_ambient_memory(user_id)` — reads last outing from memory service, generates narrative based on satisfaction level. Returns `null` if no history. **Governance: Rule-based narrative. No LLM.**
- [x] 4.3 Implement `get_contextual_suggestion(user_id)` — reads current time and `UserBehaviorState.current_state`, returns time-appropriate suggestion from a fixed rule table. **Governance: Fixed rule table. No LLM.**
- [x] 4.4 Create `services/discovery/space_rules.py` — rule table mapping (time_of_day, behavior_state) → suggestion text. All suggestions pre-approved against behavioral philosophy constraints. **Governance: Static content. No dynamic generation.**
- [x] 4.5 Create Pydantic response schemas in `schemas/discovery.py`: `DiscoveryFeedResponse`, `SpaceCurationCard`, `AmbientMemory`, `ContextualSuggestion`. **Governance: None.**
- [x] 4.6 Create `api/v1/discovery.py` with `GET /api/v1/discovery/feed` endpoint. Accept optional `emotion` and `intensity` query params. Register router in `api/v1/__init__.py`. **Governance: New API endpoint.**
- [ ] 4.7 Write integration tests: full feed, new user (no history), missing emotion context, evening vs afternoon suggestions. **Governance: None.**

## 5. Frontend — Navigation & Routing

- [x] 5.1 Modify `Layout.tsx` to add `useNavigate` and `useLocation` hooks. Map bottom nav buttons to routes: "发现" → `/discover`, "出发" → `/`, "足迹" → `/footprint`. Highlight active tab based on current route. **Governance: None.**
- [x] 5.2 Add routes in `App.tsx`: `/discover` → `Discover`, `/footprint` → `Footprint`. Lazy-load new pages with `React.lazy()`. **Governance: None.**

## 6. Frontend — API Layer

- [x] 6.1 Add `getMemorySummary()` and `getMemoryTimeline(page, limit)` to `services/apiService.ts`. Types: `MemorySummary`, `MemoryTimeline`, `TimelineEntry`. **Governance: None.**
- [x] 6.2 Add `getDiscoveryFeed(emotion?, intensity?)` to `services/apiService.ts`. Type: `DiscoveryFeed`. **Governance: None.**

## 7. Frontend — Discovery Page

- [x] 7.1 Create `pages/Discover.tsx` — fetches discovery feed on mount, renders three sections. Handles loading state with skeleton placeholders. Handles empty ambient_memory gracefully (section hidden). **Governance: None.**
- [x] 7.2 Create `components/discovery/EmotionSpaceCard.tsx` — renders a space archetype card with title, emotion_match_reason, and tags. Uses existing glass-card styling. **Governance: None.**
- [x] 7.3 Create `components/discovery/AmbientMemory.tsx` — renders the memory narrative line. Muted styling, secondary color. **Governance: None.**
- [x] 7.4 Create `components/discovery/ContextualSuggestion.tsx` — renders the time/behavior-based suggestion. Single line, subtle. **Governance: None.**

## 8. Frontend — Footprint Page

- [x] 8.1 Create `pages/Footprint.tsx` — fetches memory timeline on mount, renders vertical timeline. Shows empty state when no entries. **Governance: None.**
- [x] 8.2 Create `components/footprint/TimelineEntry.tsx` — renders a single timeline entry: date, location, emotion badge, satisfaction indicator, mood_after. **Governance: None.**
- [x] 8.3 Create `components/footprint/EmotionBadge.tsx` — renders emotion name as a styled pill/badge. **Governance: None.**

## 9. Frontend — Home Integration

- [x] 9.1 Modify `pages/Home.tsx` — fetch memory summary on mount (when user_id available). Render ambient memory line below greeting if `last_outing` is non-null. Use muted styling. **Governance: None.**

## 10. Integration Verification

- [ ] 10.1 Run full backend test suite to verify no regressions. **Governance: None.**
- [ ] 10.2 Manual E2E: submit emotion → see recommendation → verify metadata_ contains location_name in DB. **Governance: None.**
- [ ] 10.3 Manual E2E: submit feedback → navigate to Footprint → verify timeline entry appears. **Governance: None.**
- [ ] 10.4 Manual E2E: navigate to Discover → verify three sections render correctly. **Governance: None.**
- [ ] 10.5 Manual E2E: verify Home page shows ambient memory after completing an outing. **Governance: None.**
- [ ] 10.6 Verify bottom navigation routing works for all three tabs. **Governance: None.**
