## Why

The CTA button "🧭 现在就出发" currently only emits analytics events — no navigation starts, no action continuation exists, no real-world execution loop exists. This creates a fatal gap between AI recommendation and real-world action. Go Now's P0 is no longer validating recommendation quality; it must validate whether AI can move users from emotional state into actual behavior. Without this, the product is an emotion journal, not an action assistant.

## What Changes

- **New action flow**: CTA triggers external map navigation (Apple Maps / Google Maps deeplink), followed by optional soft departure confirmation and arrival reflection
- **New behavioral signals**: Action lifecycle events — `navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection` — with confidence levels
- **Intervention timing**: AI intervention rules during action execution (before departure, after abandonment, after arrival, next-day continuation) with pressure ceiling integration
- **Result page redesign**: CTA hierarchy restructured around action transition; remove cognitive drag; add reflection entry points
- **Runtime state extensions**: New action states (NAVIGATING, DEPARTED, ARRIVED, ABANDONED) integrated into existing behavioral runtime
- **Metrics redesign**: Shift from recommendation-centric to action-activation metrics (action-start rate, navigation-open rate, return-after-action rate)

## Capabilities

### New Capabilities
- `action-flow`: Core MBAL loop — external map navigation integration, destination handoff, soft departure confirmation, optional arrival reflection, and action state lifecycle
- `action-signals`: Behavioral signal architecture for action lifecycle events with confidence levels, inferred vs explicit classification, and low-confidence behavior modeling
- `intervention-timing`: Rules for when AI intervenes during action execution — departure encouragement, abandonment recovery, arrival reflection, next-day continuation — with emotional safety constraints

### Modified Capabilities
- `event-backbone`: New event taxonomy types for action lifecycle; extended recommendation lifecycle states (ACTED_ON → NAVIGATING → DEPARTED → ARRIVED/ABANDONED)
- `behavior-orchestrator`: Process action signals in circulation pipeline stages; integrate action outcomes into existing outcome evaluation

## Impact

- **Frontend**: Result.tsx CTA redesign, new action state management in useAppStore, map deeplink utility, new action confirmation UI components
- **Backend event system**: Extended event type enum, new action session tracking model, action state transitions
- **Behavioral runtime**: New action states in orchestrator, signal processing extensions, intervention timing engine
- **Governance**: Pressure ceiling rules must gate action interventions; no new governance architecture needed
- **Analytics**: North-star metric shift from recommendation quality to action activation rate
