## Why

The Go Now system can understand emotion and generate recommendations, but it cannot reliably connect emotion to real-world places. Two critical gaps exist:

1. **Discovery feed cards are category templates** — they reference archetypes ("quiet cafe", "park") without binding to specific real places, making the feed feel generic and low-credibility.
2. **Emotion → Place mapping is prompt-driven** — the recommendation engine relies on LLM reasoning to match emotions to places, producing inconsistent, non-deterministic results that cannot be audited or tuned.

Without a structured intermediate layer, the system cannot answer the most basic product question: *"Given how you feel, where should you actually go?"* with reliable, explainable, real-place answers.

## What Changes

- **New Scene Model** — introduces a structured, deterministic layer between emotion analysis and place selection. Scenes are emotional-need archetypes (e.g., "Quiet Recovery", "Gentle Walk") with fixed attributes: energy requirement, social pressure, expected duration, weather suitability, indoor/outdoor.
- **Deterministic Emotion → Scene mapping** — replaces prompt-driven scene inference with rule-based mapping that produces ranked scene candidates with confidence scores.
- **Scene → Place matching engine** — scores real places against scene requirements using emotion tags, atmosphere tags, and behavior affordances, producing explainable place recommendations.
- **Discovery Feed refactor** — every feed card is now bound to a real `place_id`, `coordinates`, `scene_id`, and includes an emotion rationale string.
- **Recommendation Explainability** — recommendations include a reasoning chain: Emotion → Need → Scene → Place, replacing opaque "AI thinks you may like this" with structured reasoning.
- **Data model additions** — new `Scene`, `PlaceScene`, `BehaviorAffordance` entities; extensions to existing `PlaceEmotion`.

## Capabilities

### New Capabilities
- `scene-model`: Structured scene definitions, scene repository, scene registry — the core intermediate layer between emotion and place
- `emotion-scene-mapping`: Deterministic rules that map emotion analysis output to ranked scene candidates with confidence scores
- `scene-place-matching`: Engine that scores real places against scene requirements using place tags and context, producing ranked results
- `reality-layer-explainability`: Structured reasoning chain attached to every recommendation and discovery feed card
- `reality-layer-integration`: Wiring of the Reality Layer into existing pipeline stages (intake, signal extraction, recommendation generation) without breaking current flow

### Modified Capabilities
- `discovery-feed`: Feed cards gain `scene_id`, `emotion_rationale` fields; card generation switches from archetype-lookup to scene-first place selection
- `place-data-system`: Place model gains `behavior_affordances` JSONB field; `PlaceScene` junction table added for scene-place associations
- `recommendation-feedback`: Feedback records include `scene_id` and `emotion_rationale` for downstream learning

## Impact

- **Models**: New `Scene`, `PlaceScene`, `BehaviorAffordance` entities; extension of `PlaceEmotion` and `Place` models
- **Services**: New `scene_registry`, `emotion_scene_mapper`, `scene_place_matcher` services; modifications to `scoring_service`, `discovery feed service`, `explainability_assembler`
- **APIs**: `GET /api/v1/scenes` (scene catalog); `GET /api/v1/discovery/feed` response schema gains `scene_id` and `emotion_rationale` on cards; recommendation response gains reasoning chain
- **Pipeline**: Scene resolution inserted between scenario reasoning and recommendation generation in the orchestration pipeline
- **No breaking changes**: Existing APIs remain backward-compatible; new fields are additive; scene model can be populated incrementally alongside existing archetype system
