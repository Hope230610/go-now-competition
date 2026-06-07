## 1. P0 Stability — Bug Fix

- [x] 1.1 Fix W6: Add `if o.items` guard in `backend/app/api/v1/memory.py` weekly_summary to prevent IndexError when Recommendation has empty items list
- [x] 1.2 Fix C1: Modify `_build_motivational_context()` in `backend/app/services/user_profile_service.py` to compute and populate `days_since_last_outing` from recent session data
- [x] 1.3 Fix W1: Add `BehaviorAggregator.compute()` + `BehaviorStateRepository.upsert()` after ABANDONED transition in `backend/app/services/session.py` process_analyze_request step 0b
- [x] 1.4 Fix C3: Add crisis-safe early return in `backend/app/services/encouragement_service.py` get_encouragement() for declining trend + early recovery phase, returning purely supportive messages
- [x] 1.5 Fix C2: Add cold-start check in `backend/app/services/encouragement_service.py` get_cached_encouragement() for users with < 3 sessions, returning "想出门的时候随时找我"
- [ ] 1.6 Run existing test suite to verify no regressions from P0 fixes

## 2. Behavior Telemetry — Frontend Events

- [x] 2.1 Add telemetry event functions to `go_now_frontend/src/services/eventService.ts`: discover_open, discover_card_click, discover_navigation_start, emotion_submit, analysis_complete, recommendation_expand, reflection_open, reflection_submit, reflection_skip, profile_open, encouragement_view
- [x] 2.2 Wire discovery events in `go_now_frontend/src/pages/Discover.tsx`: discover_open on mount, discover_card_click on card tap, discover_navigation_start on navigation CTA
- [x] 2.3 Wire Go Now events in `go_now_frontend/src/pages/Home.tsx`: emotion_submit on CTA tap
- [x] 2.4 Wire analysis events in `go_now_frontend/src/pages/Result.tsx`: analysis_complete on mount, recommendation_expand on reasoning section toggle
- [x] 2.5 Wire reflection events in `go_now_frontend/src/pages/Result.tsx`: reflection_open when prompt appears, reflection_submit on submit, reflection_skip on skip
- [x] 2.6 Wire profile events in `go_now_frontend/src/pages/Profile.tsx`: profile_open on mount, encouragement_view after 1s delay

## 3. Beta Funnel Dashboard — Backend API

- [x] 3.1 Create `backend/app/services/metrics_service.py` with BetaMetricsService that queries InteractionLog to count funnel stages (emotion_input, recommendation_generated, navigation_started, departure_confirmed, arrival_confirmed, reflection_submitted)
- [x] 3.2 Create `backend/app/api/v1/metrics.py` with GET /api/v1/metrics/beta endpoint returning users, sessions, funnel counts, conversion rates, abandonment_rate, repeat_rate, sample_size_warning
- [x] 3.3 Register metrics router in `backend/app/api/v1/__init__.py` at prefix /metrics
- [x] 3.4 Add getUserCount, getSessionCount, getBetaMetrics API functions to frontend apiService.ts (optional — for admin visibility)

## 4. Behavior Learning Verification — Integration Tests

- [x] 4.1 Create `backend/tests/integration/test_behavior_learning.py` with test_arrived_updates_behavior: simulate 10 ARRIVED action sessions, verify BehaviorAggregator.compute() returns success_signal > 0.5 and momentum > 0
- [x] 4.2 Add test_abandoned_updates_behavior: simulate 10 ABANDONED sessions, verify success_signal < 0.5 and resistance_level increases
- [x] 4.3 Add test_preference_signal_from_arrivals: arrive at quiet_cafe places 5 times, verify quiet_space_preference signal value increases
- [x] 4.4 Add test_motivational_context_reflects_behavior: verify MotivationalContext.trend changes based on arrival/abandonment patterns
- [x] 4.5 Generate behavior-learning-verification.md report from test results

## 5. Beta Freeze — Documentation

- [x] 5.1 Update CLAUDE.md to add Beta Freeze section: prohibit new pages, tabs, recommendation strategies, prompt systems. Only allow bug/data/performance changes
- [x] 5.2 Create `docs/beta-freeze.md` documenting the freeze scope, allowed changes, and unfreeze criteria (100+ users, behavior learning verified, funnel metrics stable)
