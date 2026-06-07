## Context

Go Now currently has a 4-step pipeline: Emotion Analysis → Scenario → Recommendation → Motivation. The gap is between Emotion/Scenario and Recommendation: there is no structured intermediate model that maps emotional state to real-world places. The existing `Scenario` model captures context (time, weather, location type) but not emotional need. The discovery feed uses space archetypes (`space_curation`) that may reference real places but are generated ad-hoc. Recommendation scoring uses `PlaceEmotion` weights but the mapping from emotion to place is largely prompt-driven via LLM.

The Reality Layer V1 introduces a deterministic Scene model as the bridge between emotion analysis and place selection, enabling auditable, explainable, and tunable emotion-to-place reasoning.

**Current state:**
- Emotion analysis: complete (rule-based emotion tags, intensity, needs)
- Scenario model: context snapshot (time, weather, location type) — immutable, per-session
- Place data: `places` table with `place_emotions` (emotion tags + weights), `contextual_attrs`
- Discovery feed: space archetype cards with optional real place binding
- Recommendation engine: scoring service combining emotion weights, distance decay, context boost

**Constraints:**
- Architecture frozen until Ignition (L4) per phase policy
- Must not break existing recommendation engine or APIs
- Must be incrementally deployable

## Goals / Non-Goals

**Goals:**
- Introduce a structured Scene model as the deterministic bridge between emotion and place
- Make every recommendation and discovery card traceable through Emotion → Need → Scene → Place
- Replace prompt-driven scene inference with rule-based mapping
- Enable per-scene tunability without LLM changes
- Support scene-aware place scoring that considers energy, social, weather, and duration fit

**Non-Goals:**
- Real-time location tracking or GPS-based recommendations
- Multi-city scene customization (V1 is single-city, Shanghai)
- ML-based scene classification (rules only for V1)
- User-customizable scenes
- Breaking existing API contracts or requiring frontend changes

## Decisions

### 1. Scene as a first-class entity, not a enum field

**Decision:** Scene is a database table with full attributes, not an enum on Scenario or Recommendation.

**Rationale:** Scenes need to be tunable (adjust energy thresholds, add new scenes) without code changes. A table allows:
- A/B testing different scene definitions
- Gradual scene catalog expansion
- Scene-specific analytics
- Future user-facing scene selection

**Alternatives considered:**
- Enum on Scenario: rejected — would require migration for every scene change
- Config file only: rejected — no runtime querying, no analytics

### 2. Deterministic mapping with confidence scoring, not LLM classification

**Decision:** Emotion → Scene mapping uses a static rule table with weighted scoring. Each rule maps an emotion tag + intensity range to one or more scene candidates with base confidence scores.

**Rationale:** Deterministic mapping is auditable, tunable, and fast. LLM classification adds latency, cost, and non-determinism for a mapping that can be expressed as rules. The confidence score allows the system to degrade gracefully when emotion analysis is uncertain.

**Rule structure:**
```
emotion_tag: "疲劳"
intensity_range: [5, 10]
scene_candidates:
  - scene_id: "quiet_recovery", base_confidence: 0.85
  - scene_id: "comfort_food", base_confidence: 0.45
```

**Alternatives considered:**
- Pure LLM classification: rejected — non-deterministic, expensive, not tunable
- ML model: overkill for V1, requires training data that doesn't exist yet

### 3. Scene → Place matching via tag intersection scoring

**Decision:** Each place has `scene_tags` (which scenes it fits) and `atmosphere_tags`. Matching computes a score based on: scene tag match (primary) × atmosphere compatibility × distance decay × preference adjustment.

**Rationale:** This keeps the matching transparent — every score component is inspectable. Tag-based matching is the simplest model that produces explainable results.

**Score formula:**
```
scene_score = scene_tag_match × atmosphere_fit × distance_decay × preference_adjustment
```

Where:
- `scene_tag_match`: 1.0 if place has the scene tag, 0.0 otherwise (with partial scoring for related scenes)
- `atmosphere_fit`: 0.0–1.0 based on contextual_attrs alignment with scene requirements
- `distance_decay`: existing PlaceEmotion distance_decay_factor
- `preference_adjustment`: multiplier from preference learning (0.5–1.5)

### 4. Scene resolution is a new pipeline stage between Scenario and Recommendation

**Decision:** Insert `scene_resolution` as a pipeline stage after `scenario_reasoning` and before `recommendation_generation`. The stage takes the emotion analysis + scenario context and outputs ranked scene candidates.

**Rationale:** This is a clean separation — the scenario captures "what's happening around you", scene resolution captures "what kind of space do you need right now". The recommendation engine then focuses solely on "which specific place satisfies this scene".

**Alternatives considered:**
- Modify existing scenario stage: rejected — Scenario is immutable by design
- Merge into recommendation: rejected — would make recommendation engine monolithic

### 5. Discovery feed uses scene-first card generation

**Decision:** Feed cards are generated by: (1) resolve scene from current emotion, (2) find top places matching scene, (3) bind card to real place_id. Fallback: if no user location, generate scene archetype card without place binding.

**Rationale:** This ensures every card is grounded in both emotional need and real place data when available, while remaining backward-compatible when location is unavailable.

### 6. Explainability as structured metadata, not natural language

**Decision:** Every recommendation and feed card includes a `reasoning_chain` JSON object with deterministic fields: `emotion_tags`, `scene_id`, `scene_name`, `match_score`, `rationale_key`. The rationale key maps to a template string for display.

**Rationale:** Structured reasoning is auditable, translatable, and consistent. Natural language generation would require LLM calls for every card and produce inconsistent explanations.

**Template example:**
```
rationale_key: "fatigue_to_quiet_recovery"
template: "你现在感到{emotion_label}，适合找一个{scene_name}的空间"
```

## Risks / Trade-offs

**[Risk] Scene catalog may be incomplete for edge cases** → Mitigation: Fallback to universal low-pressure scenes when no scene matches well enough (confidence < 0.3). Log low-confidence cases for manual rule tuning.

**[Risk] Tag data quality depends on manual tagging or LLM inference** → Mitigation: V1 uses existing PlaceEmotion tags + contextual_attrs. Scene tags are assigned during POI ingestion. Quality improves over time with feedback signals.

**[Risk] Deterministic rules may miss nuanced emotion-context combinations** → Mitigation: Confidence scoring allows LLM fallback for low-confidence cases in future versions. V1 logs all mapping decisions for analysis.

**[Risk] Pipeline stage insertion may affect latency** → Mitigation: Scene resolution is a pure rule lookup + score computation, no I/O beyond DB reads. Expected latency: <50ms for scene resolution, <100ms for place matching.
