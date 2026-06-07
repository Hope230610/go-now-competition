# Emotion Intelligence Layer — Design Document

## 1. Architecture Decision: Knowledge Layer vs Runtime Layer

**Decision**: The Emotion Intelligence Layer is a pure knowledge layer. It defines ontologies, graph schemas, learning signal contracts, and confidence models. It does NOT introduce new services, pipelines, or runtime components.

**Rationale**: The existing runtime (13-stage pipeline, 9-state machine, governance subsystem) is mature and frozen. Adding intelligence should happen by deepening the knowledge that feeds the runtime, not by adding more runtime complexity.

**Consequence**: All 10 deliverables are expressed as:
- YAML taxonomy definitions (loaded by existing services at startup)
- Graph schema extensions (new edge types or attributes on existing edge tables)
- Learning signal specifications (new signals that flow through existing CirculationJob pipeline)
- Confidence model definitions (mathematical specifications, not code)

## 2. Ontology Design Philosophy

### 2.1 Hierarchical, Not Flat

Current state: 7 emotions, 4 needs, 6 archetypes — all flat lists with no structure.

Target: Every ontology has at least 2 levels of hierarchy. This enables:
- Partial matching (user is "somewhat tired" matches both fatigue and low-energy-stress)
- Compound states ("lonely but drained" = recovery ∩ connection in tension)
- Graceful degradation (if sub-emotion is unknown, fall back to base emotion)

### 2.2 Data-Evolved, Not Static

Current state: All taxonomy is hand-authored YAML that never changes.

Target: Ontologies have a **core** (hand-authored, stable) and a **periphery** (data-discovered, evolving). The core ensures stability; the periphery ensures the system gets smarter with usage.

Evolution mechanism:
```
Observed pattern (N≥threshold, confidence≥θ)
  → Candidate addition to periphery
  → Shadow period (observe but don't act)
  → Validation (outcome quality ≥ baseline)
  → Promotion to active periphery
  → Optional: promotion to core (requires human review)
```

### 2.3 City-Adaptive, Not Universal

Current state: Same emotion→space mapping for all cities.

Target: Ontologies have a **universal core** (same everywhere) and **city-local adaptations** (learned from city-specific data). Example: "excitement" maps to "vibrant social spaces" universally, but in Chengdu it might also map to "tea house culture" due to local behavioral patterns.

## 3. Emotion Ontology Design

### 3.1 Three-Level Hierarchy

```
Level 1: Base Emotions (7, stable, from primary_emotions.yaml)
  fatigue, stress, boredom, sadness, excitement, loneliness, restlessness

Level 2: Sub-Emotions (20-30, semi-stable)
  fatigue → physical_fatigue, mental_fatigue, social_fatigue
  stress → work_stress, social_stress, existential_stress
  boredom → passive_boredom, active_boredom, creative_boredom
  sadness → melancholy, grief, disappointment, homesickness
  excitement → anticipation, thrill, joy
  loneliness → social_loneliness, emotional_loneliness, situational_loneliness
  restlessness → physical_restlessness, mental_restlessness, wanderlust

Level 3: Compound Emotions (data-discovered, evolving)
  fatigue + loneliness → drained_connection (needs quiet social space)
  stress + excitement → anxious_anticipation (needs grounding exploration)
  boredom + sadness → flatness (needs gentle stimulation)
```

### 3.2 Cognitive Profile Inheritance

- Level 2 emotions inherit all 7 cognitive dimensions from their Level 1 parent
- Level 2 can override specific dimensions (e.g., social_fatigue overrides social_tolerance to "none" even if base fatigue allows "minimal")
- Level 3 compound emotions blend parent profiles using configurable weights

### 3.3 Intensity Modulation (Enhanced)

Current: 2-tier (low/high) with simple rule adjustments.

Target: 4-tier continuous modulation:
- Intensity 1-3: mild — cognitive profile shifts toward higher energy, higher decision tolerance
- Intensity 4-5: moderate — no modification
- Intensity 6-7: significant — energy decreases, recovery need increases
- Intensity 8-10: severe — energy drops 2 levels, recovery becomes critical, decision tolerance minimal

The modulation is continuous within each tier (linear interpolation), not stepwise.

## 4. Need Graph Design

### 4.1 From 4 Isolated Needs to Directed Need Dependencies

Current: recovery, exploration, connection, release — independent dimensions.

Target: A directed graph where needs can depend on, conflict with, or enable each other:

```
recovery → enables → exploration (after rest, user is ready to explore)
connection → enables → exploration (social energy fuels discovery)
exploration → enables → release (new experiences provide emotional release)
release → enables → recovery (emotional release makes rest possible)

recovery ← conflicts → exploration (need rest but also crave novelty)
connection ← conflicts → recovery (want people but too drained)
```

### 4.2 Compound Need Expressions

Users often have compound needs that cannot be expressed as a single dimension:

| Expression | Components | Resolution |
|-----------|-----------|-----------|
| "quiet social" | connection + recovery | Low-pressure social space (cafe with friend) |
| "active solitude" | exploration + recovery (solitude variant) | Solo outdoor walk |
| "gentle stimulation" | exploration + recovery | Museum, botanical garden |
| "grounded excitement" | release + recovery | Familiar but vibrant space |

The need graph enables the system to recognize these compound states and find places that satisfy multiple needs simultaneously.

### 4.3 Need Tension Detection

When two needs conflict (e.g., connection desire + recovery need), the system should:
1. Detect the tension explicitly
2. Explain it to the user ("你可能既想独处又想有人陪伴")
3. Find places that partially satisfy both (compromise spaces)
4. Track which compromise strategies work for the user over time

## 5. City Emotion Map Design

### 5.1 Three-Level Geographic Hierarchy

```
City (北京, 上海, 成都, ...)
  → Zone (朝阳公园周边, 三里屯, 南锣鼓巷, ...)
    → Place (具体咖啡馆, 公园, 书店, ...)
```

Each level has aggregate emotional intelligence:
- **City level**: dominant emotional patterns, seasonal rhythms, cultural emotion norms
- **Zone level**: atmosphere clusters, time-of-day emotional profiles, crowd density patterns
- **Place level**: individual place emotional signatures (existing, from PlaceAtmosphereEdge)

### 5.2 Aggregate Emotion-Need-Scene-Outcome Flows

At city/zone level, the system tracks aggregate flows:

```
Morning fatigue (6-9am, zone CBD)
  → Recovery need dominant (0.7)
  → Quiet cafe scene (0.8 match)
  → 65% positive outcome rate
  → Average emotion_delta: +0.3
```

These flows enable:
- **Discovery**: "People feeling like you in this area usually go to..." 
- **Prediction**: Anticipate emotional needs based on time + location patterns
- **City comparison**: "Beijing mornings are more stressful than Chengdu mornings"

### 5.3 Scoring Strategy

Zone-level scores are computed from place-level aggregation with privacy guarantees:
- Minimum aggregation threshold: 50 data points per zone-time-emotion cell
- Differential privacy: noise injection on small samples
- Temporal smoothing: 7-day rolling average to prevent single-day spikes

### 5.4 Evolution Strategy

City Emotion Map evolves through three cycles:
- **Daily**: Update time-of-day emotional distributions
- **Weekly**: Recalibrate zone atmosphere clusters from behavioral data
- **Monthly**: Detect seasonal shifts, new zone emergence, zone decline

## 6. Learning Architecture

### 6.1 Current State: Signal-Level Learning

The existing longitudinal preference system learns at the signal level:
- EMA aggregation of preference signals (outdoor_affinity, quiet_preference, etc.)
- 4 timescales (session/short/medium/long)
- Cross-timescale consistency checks

This is effective for individual user preference tracking but cannot discover new knowledge structures.

### 6.2 Target: Concept-Level Learning

Concept-level learning means the system can:
1. **Discover new sub-emotions** from behavioral clustering (if many users show a distinct pattern not in the taxonomy, flag it)
2. **Discover new compound needs** from outcome analysis (if places satisfying need A + need B simultaneously show higher outcomes, formalize the compound need)
3. **Discover new scene types** from place clustering (if a group of places doesn't match any existing scene but shows consistent emotional outcomes, propose a new scene)
4. **Evolve graph weights** from aggregate feedback (edge weights shift based on population-level outcome data)

### 6.3 Learning Safeguards

All concept-level learning operates under governance constraints:
- **Shadow period**: New concepts are observed but not used in recommendations for N sessions
- **Confidence threshold**: Concepts must reach minimum confidence before activation
- **Human review gate**: Core ontology changes require human approval; periphery changes are automatic
- **Reversibility**: Any auto-promoted concept can be demoted if outcome quality drops

## 7. Explainability Architecture

### 7.1 From Static Contract to Temporal Narrative

Current: 5-field explainability contract (psychological_need, behavior_goal, why_this_scene, why_low_pressure, expected_emotional_shift). Each field is a static Chinese string.

Target: Temporal narrative that connects past, present, and future:
- **Past**: "上周你去了朝阳公园散步后情绪好转了" (from cross-session memory)
- **Present**: "现在你看起来有些疲惫，需要安静的空间" (from current emotion analysis)
- **Future**: "这个咖啡馆能让你放松，之后或许可以试试附近的书店" (from graph path)

### 7.2 Counterfactual Reasoning

The explainability layer should be able to answer "why not X?":
- "为什么不推荐三里屯？" → "你现在需要恢复性空间，三里屯的刺激度太高"
- "为什么不去公园？" → "今天气温35°C，室内空间更适合"

This requires the scoring system to expose its rejection reasons, not just its acceptance reasons.

## 8. Personalization Architecture

### 8.1 Per-User Ontology Weighting

Not all users respond to the emotion taxonomy the same way. Personalization allows:
- **Emotion interpretation calibration**: Some users describe the same feeling differently; the system learns individual vocabulary
- **Need priority adjustment**: Some users consistently prioritize connection over recovery; the system adapts
- **Space preference learning**: Over time, the system learns that this specific user's "quiet cafe" archetype maps to a specific atmosphere variant

### 8.2 Cold-Start Strategy

For new users (no behavioral history):
1. Use population-level defaults (from City Emotion Map)
2. Rapidly narrow through 3-session behavioral observation
3. After 10 sessions, switch to individual model with population prior

### 8.3 Privacy Boundary

Personalization data is:
- Stored per-user, never shared
- Aggregated anonymously for population-level learning
- Deletable by user (GDPR compliance)
- Never used to manipulate (governance enforcement)

## 9. Key Trade-offs

| Decision | Alternative | Rationale |
|----------|------------|-----------|
| 3-level emotion hierarchy | Flat expansion (more emotions) | Hierarchy enables partial matching and graceful degradation |
| Directed need graph | Independent need dimensions | Captures real-world need tensions and enablement chains |
| City-local adaptations | Universal ontology only | Cultural emotional norms vary; city data captures this |
| Concept-level learning | Signal-level only | Signal learning tracks preferences; concept learning discovers new knowledge |
| Shadow period for new concepts | Immediate activation | Prevents bad discoveries from degrading recommendations |
| Per-user ontology weighting | Shared global model | Users are different; personalization improves trust |

## 10. Architecture Boundary Enforcement

This design explicitly does NOT include:
- New runtime services or pipelines
- New agent frameworks or multi-agent systems
- New database infrastructure
- New API endpoints (beyond what existing services expose)
- New governance frameworks

All knowledge structures feed into existing services through:
- YAML files loaded at startup (taxonomies)
- JSONB columns on existing tables (graph extensions)
- New edge types on existing graph tables (intelligence graph)
- New signals in existing CirculationJob pipeline (learning)
