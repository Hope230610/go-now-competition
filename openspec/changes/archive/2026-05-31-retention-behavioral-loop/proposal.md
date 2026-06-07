## Why

The Go Now system has over-built adaptive learning infrastructure (governance gates, attribution pipelines, preference signals, longitudinal analysis, experiment runtime) but has zero mechanisms to ensure users return long enough for any of it to matter. Cold-start users get a flat `resistant` state, a generic `neutral_suggestion` policy, and feedback that only appears on their *next* session — creating a chicken-and-egg problem: the system needs repeated usage to learn, but provides no incentive for repeated usage. The bottleneck is no longer infrastructure maturity; it is reality penetration.

## What Changes

- **Same-session feedback loop**: Add a lightweight one-tap reaction (like / meh / not for me) directly on recommendation cards, eliminating the requirement to return for feedback to close.
- **Session-continuation hooks**: Each session response carries a low-friction "check back tomorrow" prompt tailored to the user's current emotional trajectory (not generic push notification copy).
- **Cold-start trust policy**: New users (sessions 1-3) receive a dedicated `first_contact` intervention policy — always `gentle_push` with exactly 1 recommendation, higher empathy floor, and an explanation-oriented recommendation card style.
- **Retention funnel instrumentation**: Add `session_started`, `feedback_tapped`, `return_session` events and a lightweight `/sessions/funnel` query endpoint for funnel visibility.
- **Memory recall at cold start**: On first use, surface a "your first entry" moment that acknowledges the user's courage to start, building emotional trust without needing historical data.

## Capabilities

### New Capabilities
- `tiny-behavioral-loop`: Core same-session feedback → next-session hook loop. Covers in-card reaction UX, session continuation prompts, and the backend event flow connecting them.
- `cold-start-trust`: First 1-3 session experience policy. Dedicated intervention policy, recommendation style, and emotional trust-building for users with no behavioral history.
- `retention-funnel`: Behavioral funnel instrumentation and visibility. Event taxonomy for retention signals and a minimal query endpoint for funnel analytics.

### Modified Capabilities
- `feedback-collection`: Extend feedback beyond session-boundary prompt to include same-session lightweight reactions. New event types: `reaction_positive`, `reaction_neutral`, `reaction_negative`.
- `runtime-session`: Session response schema gains `continuation_prompt` field and cold-start session flag. Cold-start detection used to route to `first_contact` policy.
- `recommendation-feedback`: Frontend needs like/meh/not-for-me interaction surfaced on recommendation cards (currently only click_through and save are tracked).

## Impact

**Backend changes**: FeedbackService, SessionService, PipelineAdapter, AnalyzeResponse schema, BehaviorAggregator cold-start path, PolicyRegistry, InterventionDial, new funnel endpoint.
**Frontend changes**: Result.tsx (in-card reaction buttons), Home.tsx (continuation prompt display), eventService.ts (new event types), new FunnelDashboard page (admin).
**Data model**: UserBehaviorEvent gains new event types; no new tables needed — all existing infrastructure is leveraged.
**Governance**: No new governance layers. First-contact policy is a static override, not adaptive. Architecture freeze respected — no new ML or orchestration systems.
