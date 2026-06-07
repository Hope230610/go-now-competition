## Why

The existing `emotion-route-planner` built a functional multi-stop route planner with 7-dimension scoring, but it frames the output as "routes" — technical paths between places. Users don't want routes. They want to feel understood and gently guided from their current emotional state toward recovery. The product's core promise is "情绪 → 行动" transformation, not navigation. This change upgrades the route system from a place-optimizer to an emotional recovery engine: formal recovery goals, scene profiles with emotion attributes, recovery-first scoring, and UI copy that says "恢复路径" instead of "推荐路线".

## What Changes

- **New**: `RecoveryGoal` enum (`RESTORE_ENERGY`, `REDUCE_STIMULATION`, `LIGHT_SOCIAL`, `RELEASE_PRESSURE`, `SEEK_NOVELTY`) — formalizes the emotion→goal mapping that currently lives as loose strings in `recovery_sequences.py`
- **New**: `SceneProfile` with emotion attributes (`quiet_score`, `recovery_score`, `social_score`, `novelty_score`, `energy_score`) — gives scenes quantified recovery properties instead of just string IDs
- **New**: `RecoveryRouteGenerator` — wraps existing `RouteBuilder` + `RouteScorer` with recovery-first logic, injecting `recovery_fit` as the dominant scoring dimension
- **Modified**: Route scoring weights — `recovery_value` promoted from 0.10 to 0.30 (highest weight), distance/time demoted
- **Modified**: Frontend copy — "生成恢复路线" button on Result page, "恢复路径" framing on RouteResult page, step-by-step recovery narrative instead of generic stop list
- **Modified**: API response — add `recovery_goal` field and `recovery_narrative` to route plan response

## Capabilities

### New Capabilities
- `recovery-goal-engine`: Formal RecoveryGoal enum, emotion-to-goal mapping, goal-to-scene-type affinity matrix. Replaces the loose string-based need/route_style system in `recovery_sequences.py` with typed, testable domain objects.
- `scene-profile-system`: SceneProfile data model with 5 emotion dimensions per scene type. Enables scoring routes by how well scene progression matches recovery arc, not just stop-type matching.

### Modified Capabilities
- `route-planning`: Recovery sequences now resolve through RecoveryGoal → SceneProfile chain instead of hardcoded stop_type strings. Route composition prioritizes recovery arc quality over distance optimization.
- `route-scoring`: Weight rebalance — `recovery_value` (renamed `recovery_fit`) becomes dominant dimension at 0.30 weight. New sub-scorer evaluates scene-profile-to-goal alignment.
- `route-ui`: UI framing changes — "恢复路径" header, "开始恢复路线" CTA button on Result page, step-by-step recovery narrative with per-step reasons ("第一步：慢走15分钟，让身体放松下来"), recovery goal explanation card at top of route page.

## Impact

- **Backend**: `backend/app/services/route_planner/` — new `recovery_goal.py`, `scene_profile.py`, updated `route_scorer.py` weights, updated `route_builder.py` to use RecoveryGoal chain
- **Backend schemas**: `backend/app/schemas/route.py` — add `RecoveryGoal` enum, `SceneProfile` model, `recovery_goal` and `recovery_narrative` fields to response
- **Frontend**: `RouteResult.tsx` — recovery framing copy, recovery goal explanation card. `Result.tsx` — "生成恢复路线" CTA button. `RouteCard.tsx` — recovery narrative display.
- **API**: `POST /routes/plan` response gains `recovery_goal` (string) and `recovery_narrative` (string) fields. No breaking changes — additive only.
- **Governance**: No new AI pipeline steps, no new model calls, no new external dependencies. All changes are rule-based with existing infrastructure. Compliant with Beta Freeze policy (UX Polish + Data layer only).
