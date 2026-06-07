# Reality Validation Spec

> The product constitution. Defines what "success" means — not for the system, but for the human using it.

## Product Definition

**The product is not a recommendation system.**
**The product is a behavioral activation system.**

It solves: "I don't want to decide what to do."
It does NOT solve: "I don't know where to go."

The core mechanism is **friction reduction** — lowering the cognitive and emotional cost of transitioning from "staying" to "going."

## Product Philosophy

```
AI recommendation success ≠ "good suggestion"
AI recommendation success = "user's behavioral state changed"
```

A technically accurate recommendation that the user ignores is a failed product.
A simple recommendation that the user acts on is a successful product.

## Behavioral Success Levels

### L0 — Delivered

**Definition:** User received a recommendation.

**What it proves:** The system works technically.

**How to measure:** API response succeeded, frontend rendered.

**Integrity gate:** L0 requires `decision_integrity` present in the API response. A recommendation that was fully degraded (all fallback) still counts as delivered, but its `decision_integrity.status` MUST be recorded for observability. See `specs/decision-integrity/spec.md`.

**Why it matters:** Baseline. Nothing else is possible without this.

---

### L1 — Recognized Self

**Definition:** User feels "this describes my current state."

**What it proves:** Emotion analysis resonated with the user's actual experience.

**What it sounds like:**
- "嗯，确实是这种感觉"
- "它说得挺准的"
- "这就是我现在的心情"

**How to measure:**
- Post-session one-question survey: "它理解你了吗？" (Yes/No/Partially)
- Qualitative: what did the user say about the emotion analysis?

**Why it matters:** If the user doesn't feel understood, nothing else happens.

---

### L2 — Cognitive Relief (CORE PRODUCT METRIC)

**Definition:** User stops deliberating. The thinking burden is lifted.

**What it proves:** The product achieved its primary goal — decision friction reduction.

**What it sounds like:**
- "不用再想了"
- "就这个吧"
- "挺好的，不用换了"

**How to measure:**
- Dwell time on result page (longer = reading, not confused)
- **No regeneration** — user did NOT click "换一个" / "重新生成"
- User did NOT open other apps (大众点评, 小红书, 大众点评) to search independently
- Qualitative: "你还需要继续想吗？" (No / A little / Yes, still thinking)

**Why it matters:** This is the product's value proposition. Not "going out" — "not having to think about going out."

**CRITICAL:** L2 is the PRIMARY success metric. Not L4. The product succeeds when thinking stops, not when walking starts.

---

### L3 — Action Intent

**Definition:** User shows behavioral tendency toward action.

**What it proves:** The recommendation created motivational momentum.

**Observable behaviors:**
- User clicked "出发" (depart)
- User viewed route / directions
- User bookmarked / saved the recommendation
- User stayed on result page for extended time
- User shared the recommendation (screenshot, message)

**How to measure:**
- `departure_clicked` event
- `route_viewed` event
- `recommendation_saved` event
- `dwell_time_seconds` > 30s on result page

**Why it matters:** Strong signal that the recommendation has motivational power.

---

### L4 — Real Action

**Definition:** User actually left their current space.

**What it proves:** The product achieved behavioral change in the physical world.

**How to measure (future):**
- Location change detected (requires geolocation permission)
- Follow-up check-in ("你出去了吗？")

**How to measure (now, v1):**
- Self-report in follow-up message
- "你现在在哪里？" after 30 minutes

**Why it matters:** Ultimate validation. But NOT required for v1 testing — L0-L3 are sufficient to validate the product hypothesis.

## Priority of Metrics

```
┌──────────────────────────────────────────────────────┐
│                                                      │
│   L2 (Cognitive Relief) is the PRIMARY metric.       │
│                                                      │
│   Why:                                               │
│   - L4 is hard to measure and measure late            │
│   - L3 requires behavioral tracking infrastructure   │
│   - L1 is subjective and variable                    │
│   - L2 directly measures the VALUE PROPOSITION        │
│                                                      │
│   "Did the user stop thinking?"                      │
│   is more important than                             │
│   "Did the user go out?"                             │
│                                                      │
│   Because the product promise is:                     │
│   "I'll handle the deciding"                         │
│   not                                                │
│   "I'll force you outside"                           │
│                                                      │
└──────────────────────────────────────────────────────┘
```

## Event Instrumentation Requirements

The system SHALL implement behavioral event tracking as defined below. Events SHALL be recorded to the existing `interaction_logs` table via `POST /api/v1/sessions/{session_id}/events`.

### Required Events (P2 Implemented)

| Event Name | Trigger | Status |
|-----------|---------|--------|
| `recommendation_delivered` | Backend returns recommendation | Implemented |
| `recommendation_clicked` | User taps primary action button | Implemented |
| `feedback_submitted` | User provides outcome feedback | Implemented |

### Required Events (Future)

| Event Name | Trigger | Required For |
|-----------|---------|-------------|
| `session_started` | User opens app | L0 |
| `emotion_viewed` | Result page renders | L1 |
| `recommendation_viewed` | Recommendation card visible | L2, L3 |
| `recommendation_regenerated` | User clicks "换一个" | L2 (negative signal) |
| `departure_clicked` | User clicks "出发" | L3 |
| `route_viewed` | User opens route/directions | L3 |
| `recommendation_saved` | User bookmarks result | L3 |
| `session_abandoned` | User closes app/leaves | All (negative signal) |

### Backend Collection

Events are written to the `interaction_logs` table via `EventService`:

```
InteractionLog {
    session_id: FK
    user_id: FK
    event_type: string (from ALLOWED_EVENT_TYPES)
    event_data: JSONB (event payload)
    severity: "info"
}
```

API endpoint: `POST /api/v1/sessions/{session_id}/events`

### Event Tracking Scenarios

#### Scenario: Delivered event recorded
- **WHEN** the backend completes a recommendation for a session
- **THEN** an `InteractionLog` row with `event_type: "recommendation_delivered"` is created and the recommendation `status` becomes `DELIVERED`

#### Scenario: Clicked event recorded
- **WHEN** the user taps the primary action button on the Result page
- **THEN** an `InteractionLog` row with `event_type: "recommendation_clicked"` is created and the recommendation `status` becomes `ACTED_ON`

#### Scenario: Feedback event recorded
- **WHEN** the user submits feedback at the next session
- **THEN** an `InteractionLog` row with `event_type: "feedback_submitted"` is created, the recommendation `feedback_status` becomes `COMPLETED`, and outcome fields are populated

#### Scenario: Event failure is non-blocking
- **WHEN** an event emission or ingestion fails
- **THEN** the user experience is unaffected and no error is shown to the user

## Measurement Protocol for User Testing

### Test Setup (5-10 users)

1. User receives link to frontend (deployed or local ngrok)
2. User types real emotional state
3. System returns recommendation
4. **After session:** One-question survey: "它理解你了吗？" (L1)
5. **After 30 min:** Follow-up message: "你出去了吗？" (L4 self-report)
6. **Backend logs:** All events captured automatically (L0, L2, L3)

### What to Record for Each User

```
User #  | L0? | L1 (survey)     | L2 (no regen?) | L3 (click?) | L4 (self-report)
--------|-----|-----------------|----------------|-------------|------------------
User 1  | Yes | "挺准的"        | Yes            | No          | "没有"
User 2  | Yes | "不太像"        | No (3 regens)  | No          | N/A
User 3  | Yes | "差不多"        | Yes            | Yes         | "去了咖啡店"
...
```

### Interpreting Results

**If most users are L1 but not L2:** Emotion analysis works, but recommendation tone/quality needs work.

**If most users are L2 but not L3:** Decision friction reduced, but motivational push is too weak.

**If most users regenerate (negative L2):** The archetype or recommendation type doesn't match user expectation.

**If most users are L0 but not L1:** Emotion taxonomy or analysis prompt is fundamentally misaligned with user language.

## Calibration Focus Areas

After Ignition, prompt iteration should target:

1. **Emotion resonance** — Does the analysis feel accurate in Chinese, casual, everyday language?
2. **Recommendation tone** — Is it gentle, not pushy? Does it feel like a friend's suggestion?
3. **Archetype relevance** — Do the activity types match what real users actually want to do?
4. **Motivation language** — Does the push message feel supportive, not preachy?
5. **Decision pressure** — Is the presentation low-pressure enough to reduce, not increase, anxiety?

---

## ADDED (behavioral-reality-e2e-testing)

## ADDED Requirements

### Requirement: Automated L0-L4 measurement
The reality validation system SHALL provide automated measurement of behavioral success levels L0-L3 for testing purposes. L4 (real-world action) remains manual/self-report.

#### Scenario: L0 automated check
- **WHEN** a test session completes with a successful API response
- **THEN** L0 SHALL be automatically validated (recommendation delivered, decision_integrity present)

#### Scenario: L1 simulated check
- **WHEN** a test session's emotion analysis is compared against the ground-truth emotional profile
- **THEN** L1 SHALL be scored using the emotional alignment assertion (emotional-integrity-testing spec)

#### Scenario: L2 automated check
- **WHEN** a test session completes without regeneration events
- **THEN** L2 SHALL be validated (no "换一个" clicks in the test event log)

#### Scenario: L3 automated check
- **WHEN** a test session includes departure_clicked, route_viewed, or recommendation_saved events
- **THEN** L3 SHALL be validated as achieved

### Requirement: Measurement protocol assertion contract
Each L0-L3 level SHALL have a machine-readable assertion contract that maps the qualitative success level to quantitative test assertions.

#### Scenario: L1 contract definition
- **WHEN** the L1 measurement contract is loaded
- **THEN** it SHALL define: emotion_alignment_threshold (≥ 0.6), intensity_tolerance (±0.3), compatible_emotions list

#### Scenario: L2 contract definition
- **WHEN** the L2 measurement contract is loaded
- **THEN** it SHALL define: max_regeneration_count (0), min_dwell_time_seconds (30), no_independent_search (true)

#### Scenario: L3 contract definition
- **WHEN** the L3 measurement contract is loaded
- **THEN** it SHALL define: required_events list (departure_clicked OR route_viewed OR recommendation_saved)

### Requirement: Calibration scenario coverage
The reality validation system SHALL provide a set of standardized calibration scenarios that test emotional resonance across common user states.

#### Scenario: Standard scenario set
- **WHEN** the calibration scenario set is loaded
- **THEN** it SHALL contain at least 10 scenarios covering: sadness, anxiety, fatigue, loneliness, excitement, confusion, stress, boredom, happiness, and mixed emotions

#### Scenario: Each scenario has ground truth
- **WHEN** a calibration scenario is loaded
- **THEN** it SHALL include: input_text, expected_emotion_compatibility, expected_archetype_category, expected_pressure_ceiling (≤ 0.3), expected_warmth_floor (≥ 0.7)
