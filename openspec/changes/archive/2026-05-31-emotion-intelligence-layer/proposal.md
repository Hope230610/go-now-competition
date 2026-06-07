## Why

Go Now's runtime infrastructure is mature — 13-stage orchestration pipeline, 9-state behavioral state machine, governance, experiment, and observability subsystems are all operational. 35 changes have been archived. The engine works.

But the knowledge that feeds the engine is thin. The current emotion system has 7 flat emotions, 4 need dimensions, 6 space archetypes, and a static edge graph. This means:

- Recommendations can execute complex scoring but lack the knowledge depth to differentiate between "I'm tired" at intensity 3 vs intensity 8 beyond a few rule adjustments
- The system cannot express compound states like "lonely but too drained for socializing" (recovery + connection in tension)
- Place matching relies on 18 POI-to-emotion category mappings — there is no city-level understanding of how spaces actually affect emotions
- Every user shares the same emotion→space mapping; there is no personalization
- Learning happens at the signal level (EMA preference weights) but not at the concept level (the system cannot discover new emotion-space relationships from data)

The core question: **Why will users trust AI to decide where they should go?** The answer is not better algorithms — it is deeper knowledge. Knowledge that accumulates, compounds, and cannot be easily replicated.

## What Changes

This change designs (does NOT implement) the Emotion Intelligence Layer — a set of 10 interconnected knowledge structures that sit above the existing runtime:

1. **Emotion Ontology** — upgrade from 7 flat emotions to a 3-level hierarchy (base → sub → compound), with temporal and intensity variants
2. **Need Graph** — upgrade from 4 isolated need dimensions to a directed need dependency graph with compound need expressions
3. **Atmosphere Ontology** — formalize Atmosphere from a flat entity into a structured taxonomy with temporal, weather, and composite modifiers
4. **Scene Evolution** — add lifecycle and adaptation mechanisms to the static 7-scene system
5. **Place Intelligence Graph** — evolve the static Place→Atmosphere→Emotion→Need→Scene edge graph into an adaptive, feedback-driven, temporally-decaying intelligence graph
6. **User Behavior Graph** — introduce cross-user (anonymized) behavioral pattern aggregation and population-level archetype discovery
7. **City Emotion Map** — design a city-scale emotional intelligence graph connecting zones, atmospheres, emotions, needs, and outcomes
8. **Longitudinal Intelligence** — upgrade from signal-level learning (EMA weights) to concept-level learning (ontology evolution from usage data)
9. **Explainability Narrative** — upgrade from 5-field static contract to temporal narrative generation with cross-session continuity
10. **Personalization Surface** — design per-user ontology weighting, adaptive emotion interpretation, and personal space preference models

## Capabilities

### New Capabilities
- `emotion-ontology`: 3-level emotion hierarchy with sub-emotions, compound emotions, temporal variants, and intensity-modulated profiles
- `need-graph`: Directed need dependency graph with compound need expressions and tension detection between competing needs
- `scene-evolution`: Scene lifecycle management, cross-city adaptation, seasonal variants, and data-driven scene discovery
- `place-intelligence-graph`: Adaptive graph schema with feedback-driven edge weights, temporal decay, confidence scoring, and cross-user aggregation
- `user-behavior-graph`: Anonymized cross-user behavioral pattern aggregation, population-level need distributions, and behavioral archetype discovery
- `city-emotion-map`: City→zone→place hierarchy with aggregate emotion-need-scene-outcome flows and temporal pattern detection
- `longitudinal-intelligence`: Concept-level learning that evolves ontology structures from usage data, discovers new emotion-space relationships
- `explainability-narrative`: Temporal narrative generation from graph paths with cross-session continuity and counterfactual reasoning
- `personalization-surface`: Per-user ontology weighting, adaptive emotion-space interpretation, and cold-start personalization strategy

### Modified Capabilities
- `atmosphere-ontology`: Formalize existing Atmosphere entity into structured taxonomy with temporal/weather/composite modifiers (extends atmosphere-classification)

## Impact

- **Knowledge assets**: 9 new ontological knowledge structures, 1 extended ontology
- **No new infrastructure**: All structures are expressed as YAML taxonomy definitions, graph schemas, and learning signal specifications — they feed into existing runtime services
- **Data flywheel**: Every structure is designed to improve with usage — the more users interact, the richer the knowledge graph becomes
- **Defensibility**: City Emotion Map and cross-user Behavior Graph are the core moat — they require scale to build and cannot be derived from public data
- **3-year horizon**: Year 1 = ontology foundations + city map MVP; Year 2 = learning layers + personalization; Year 3 = cross-city transfer + predictive intelligence

## Design-Only Scope

This change produces design artifacts only. No code is written. The deliverables are:
- 10 capability spec documents defining the knowledge structures
- 1 design document recording key architectural decisions
- 1 tasks document breaking the 3-year roadmap into implementable work packages
