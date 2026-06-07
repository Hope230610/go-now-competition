## Context

Go Now's recommendation pipeline successfully generates emotionally-contextualized place recommendations, but the CTA button ("🧭 现在就出发") only emits analytics events. No navigation starts. No action lifecycle is tracked. No feedback loop connects real-world behavior back to the AI system. The product currently ends at "here's a place" — it never bridges to "you went there."

The behavioral runtime, governance layer, and event backbone already exist. The orchestrator processes 11 circulation stages. The event taxonomy supports recommendation lifecycle states. What's missing is the **action execution layer** — the thin bridge between digital recommendation and physical movement.

User context: anonymous device identity, no accounts, no GPS permissions assumed. The product philosophy demands low-pressure emotional UX — no surveillance, no gamification, no productivity-app patterns.

## Goals / Non-Goals

**Goals:**
- Close the gap between recommendation delivery and real-world action
- Generate genuine behavioral signals (did the user actually go?)
- Support low-pressure intervention at emotional inflection points
- Preserve the product's gentle, non-coercive identity
- Stay within the architecture freeze boundary (no new subsystems)

**Non-Goals:**
- Real-time GPS tracking or live location monitoring
- Building any map UI or route visualization
- Autonomous agent action loops
- Social features, leaderboards, or gamification
- Full city knowledge graph
- Account system or user authentication
- Offline mode or caching strategy for maps

## Decisions

### D1: External Maps via Platform Deeplinks (Not In-App Maps)

**Decision**: Use `applemaps://` / `comgooglemaps://` / `https://maps.google.com` web fallback to delegate all navigation to native map apps.

**Rationale**: Building map UI, routing, or POI display would multiply frontend complexity 10x and destroy the emotional product identity. Maps are infrastructure — Go Now's job is emotional activation, not wayfinding.

**Alternatives considered**:
- *Mapbox/Google Maps SDK embed*: Adds ~2MB bundle, requires location permissions upfront, shifts product identity toward "map app." Rejected.
- *Server-side route generation*: Overengineering for MVP. Maps apps already solve this perfectly. Rejected.
- *No navigation (current state)*: Fatal product gap. Rejected.

### D2: Action Session Model (Not Extended Session Model)

**Decision**: Create a lightweight `ActionSession` model linked to `EmotionSession`, rather than extending the existing session schema.

**Rationale**: The emotion session and action session have different lifecycles. Emotion session lives in the pipeline. Action session lives in the real world (minutes to hours). Separating them keeps the pipeline untouched and allows independent state management.

**Schema**:
```
ActionSession {
  id: UUID
  emotion_session_id: FK → EmotionSession
  user_id: UUID
  place_id: UUID (nullable)
  place_name: String
  latitude: Float (nullable)
  longitude: Float (nullable)
  action_state: Enum (NAVIGATING, DEPARTED, ARRIVED, ABANDONED, REFLECTED)
  navigation_opened_at: Timestamp (nullable)
  departure_confirmed_at: Timestamp (nullable)
  arrival_confirmed_at: Timestamp (nullable)
  abandoned_at: Timestamp (nullable)
  reflected_at: Timestamp (nullable)
  metadata_: JSONB
  created_at: Timestamp
  updated_at: Timestamp
}
```

**Alternatives considered**:
- *Adding action fields to EmotionSession*: Couples two unrelated lifecycles. The emotion session is done after pipeline output. Rejected.
- *No persistence, frontend-only state*: Loses behavioral signals on app close. Rejected.

### D3: User-Confirmed State Transitions (Not Inferred)

**Decision**: Action state transitions are driven by explicit user actions (button taps), not GPS-based inference. `departure_confirmed` requires a tap. `arrival_confirmed` requires a tap.

**Rationale**: Without GPS (which we don't have), there's no reliable way to infer departure or arrival. Even with GPS, inference creates surveillance anxiety. Explicit confirmation preserves user agency and emotional safety. The tradeoff is lower signal volume — accepted.

**Alternatives considered**:
- *GPS-based inference*: Requires location permission (high friction), creates surveillance perception. Rejected.
- *Time-based heuristics* ("if 30min passed since navigation opened, assume arrived"): Low confidence, no user agency. Rejected.
- *Hybrid (explicit + inference)*: Adds complexity for marginal benefit at MVP stage. Rejected.

### D4: Single Deeplink Utility, Not Multi-Provider Router

**Decision**: One `openMapNavigation(destination)` utility that tries Apple Maps → Google Maps web fallback. No provider selection UI.

**Rationale**: Provider selection adds cognitive load at the exact moment we need zero friction. Platform detection is trivial (`navigator.userAgent`). The user doesn't care which map app opens — they care about getting there.

### D5: Action Events Extend Existing Event Backbone

**Decision**: New action lifecycle events (`navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection`) are added to the existing event taxonomy, not a separate event system.

**Rationale**: The event backbone already handles ingestion, deduplication, and dispatch to the orchestrator. Adding types to the closed set is the minimal change. The orchestrator's outcome_evaluation stage already exists — action events flow through the same pipeline.

### D6: Intervention Timing via Governance Pressure Ceiling

**Decision**: Action-phase interventions reuse the existing governance pressure ceiling system. No new intervention scheduler.

**Rationale**: The governance layer already tracks intervention frequency and pressure levels. Action interventions (nudge to depart, abandonment recovery, arrival reflection) are just new intervention types checked against existing pressure rules.

**Intervention rules**:
| Trigger | Timing | Pressure | Copy tone |
|---|---|---|---|
| Departure hesitation | 10min after nav_opened | Low | "不着急，随时出发都好" |
| Abandonment recovery | 2h after abandoned | Very Low | "没关系，下次想去的时候再说" |
| Arrival reflection | 30min after arrival_confirmed | Low | "到了吗？想说点什么吗？" |
| Next-day continuation | Next morning if unreflected | Very Low | Soft reminder in next session |
| Pressure ceiling hit | Any trigger | N/A | **Silent** — no intervention |

### D7: Result Page Restructured Around Action Transition

**Decision**: The Result page CTA hierarchy becomes: primary "出发" (action) → secondary "收藏" (save) → tertiary "换个推荐" (retry). The recommendation explanation moves below the fold.

**Rationale**: The current page buries the action in explanation. Momentum peaks at recommendation delivery — the CTA must capture it immediately. Explanation serves trust, but action serves the product's core promise.

**What disappears from current UI**:
- Large emotion analysis display (move to collapsible summary)
- Full reasoning text (move to "为什么推荐这里" expandable section)

**What appears**:
- Destination card with place name + activity + estimated duration
- Primary CTA: "出发 →" (with map deeplink)
- Post-navigation soft confirmation: "已经出发了吗？" (appears after nav_opened)
- Arrival reflection entry: "到了吗？想说说感受吗？" (appears after arrival_confirmed or time heuristic)

## Risks / Trade-offs

**[Low signal volume from explicit confirmation]** → Users may not tap "departure confirmed" or "arrival confirmed." Mitigation: Keep confirmation optional, never punish absence, treat low signal volume as a design constraint not a bug. The signal we DO get is high-confidence.

**[Deeplink failures on some devices]** → Some Android devices don't have Google Maps installed, and `comgooglemaps://` fails silently. Mitigation: Web fallback to `https://maps.google.com/?q=...` always works in a webview/PWA.

**[Action session never closed]** → User opens nav but never confirms anything. Mitigation: Auto-abandon after 4 hours with a gentle timestamp. No notification, no intervention.

**[Architecture freeze conflict]** → Phase policy says architecture is frozen until Ignition. Mitigation: MBAL is a thin action layer on top of existing infrastructure. No new subsystems, no new patterns. ActionSession is a new model but uses existing ORM/repository patterns. Event types are additions to an existing closed set.

**[Map app switches context permanently]** → User leaves Go Now, may not return. Mitigation: This is expected and healthy. The product's job was to help them leave. Return signals (`return_after_action`, `app_reopened`) are bonus, not requirement.
