## 1. Emotion Ontology Foundation (Year 1, Q1)

- [ ] 1.1 Define emotion hierarchy YAML (`openspec/emotion/emotion_hierarchy.yaml`): 7 Level 1 base emotions, 20-30 Level 2 sub-emotions with cognitive profile inheritance and override rules. Each sub-emotion specifies: id, parent_id, labels (zh/en), prompt_vocabulary, overrides (list of {dimension, value}).
- [ ] 1.2 Define compound emotion discovery rules (`openspec/emotion/compound_emotion_rules.yaml`): co-occurrence threshold (N≥100, rate≥0.15), blending weights, shadow period duration (90 days), validation criteria (outcome improvement ≥ baseline).
- [ ] 1.3 Define 4-tier intensity modulation model (`openspec/emotion/intensity_modulation.yaml`): 4 tiers with linear interpolation within each tier, modulation factors per cognitive dimension, continuous transition formulas.
- [ ] 1.4 Define temporal emotion variants (`openspec/emotion/temporal_variants.yaml`): time-of-day modification rules for each base emotion, morning/afternoon/evening/night profiles, seasonal modifiers.
- [ ] 1.5 Update `primary_emotions.yaml` schema_version to `cognitive_v2` and add references to hierarchy, modulation, and temporal variant files.
- [ ] 1.6 Validate hierarchy consistency: every Level 2 emotion has a valid parent, no circular inheritance, all 7 cognitive dimensions are either inherited or explicitly overridden.

## 2. Need Graph Foundation (Year 1, Q1)

- [ ] 2.1 Define need dependency graph YAML (`openspec/emotion/need_graph.yaml`): 4 base needs with directed edges of 3 types (enables, conflicts, requires), edge weights, and resolution strategies.
- [ ] 2.2 Define compound need expressions (`openspec/emotion/compound_needs.yaml`): 5-8 initial compound expressions (quiet_social, active_solitude, gentle_stimulation, grounded_excitement, etc.) with component needs, weights, and resolution strategies (compromise/sequence/hybrid).
- [ ] 2.3 Define need tension detection rules: conflict threshold (both needs > 0.4), tension explanation templates, compromise space scoring adjustments.
- [ ] 2.4 Validate need graph: no orphan needs, all edges have valid source/target, compound expressions reference valid needs only.

## 3. Atmosphere Ontology Upgrade (Year 1, Q1)

- [ ] 3.1 Define atmosphere taxonomy YAML (`openspec/emotion_space/atmosphere_taxonomy.yaml`): 5 Level 1 groups (existing) with 20-30 Level 2 atmospheres, each specifying: spatial properties, temporal modifiers, weather impact profiles, composite support flag.
- [ ] 3.2 Define temporal atmosphere modifiers: per-atmosphere time-of-day and seasonal adjustment rules.
- [ ] 3.3 Define weather atmosphere modifiers: per-atmosphere weather impact profiles (rain, extreme_heat, extreme_cold, wind, humidity).
- [ ] 3.4 Define composite atmosphere schema: multi-zone place support with primary + secondary atmosphere declarations, zone-level atmosphere matching rules.
- [ ] 3.5 Define atmosphere confidence model: data_source weights (manual=0.95, feedback=0.85, inferred=0.70, default=0.50), observation_count scaling, agreement bonus formula.

## 4. City Emotion Map Schema (Year 1, Q2)

- [ ] 4.1 Design Zone entity schema: zone_id, city_id, zone_name, boundary (GeoJSON polygon or centroid + radius), zone_character (dominant atmosphere group), atmosphere_signature (JSONB: atmosphere_id → weight), emotional_rhythm (JSONB: time_slot → emotion distribution).
- [ ] 4.2 Design zone-level flow schema: (zone_id, time_of_day_bucket, emotion_tag, need_type) → {scene_distribution: {scene_id → frequency}, outcome_stats: {positive_rate, avg_emotion_delta}, sample_size}.
- [ ] 4.3 Design city-level emotional rhythm schema: (city_id, time_bucket, day_type) → {emotion_distribution: {emotion_tag → frequency}, need_distribution: {need_type → weight}, dominant_scene_type, outcome_benchmark}.
- [ ] 4.4 Define zone discovery algorithm: atmosphere clustering rules (≥60% same group, ≥0.7 similarity), minimum 10 places per zone, boundary refinement triggers.
- [ ] 4.5 Define privacy aggregation rules: minimum 50 sessions per cell, 7-day rolling window, differential noise injection parameters for small samples.
- [ ] 4.6 Create Alembic migration for `city_emotion_zones` table and `zone_emotion_flows` table.

## 5. Scene Evolution Framework (Year 1, Q2)

- [ ] 5.1 Define scene lifecycle state machine in `openspec/recommendation/archetypes/scene_lifecycle.yaml`: draft → validated → active → evolving → deprecated → removed, with transition conditions per state.
- [ ] 5.2 Define scene discovery rules: place clustering algorithm specification, minimum cluster size (20 places), outcome consistency threshold (std_dev < 0.3), shadow observation period (60 days).
- [ ] 5.3 Define cross-city adaptation schema: universal scene definition vs city-local overrides, adaptation learning rules, city-specific scene proposal criteria (≥30 places matching unique pattern).
- [ ] 5.4 Define seasonal scene modifier schema: per-scene seasonal adjustment rules for physical_demand, indoor_affinity, max_duration, and environmental factors.
- [ ] 5.5 Define scene evolution feedback loop: monthly analysis specification, atmosphere_requirements weight adjustment rules, evolution bounds (no orientation drift without human review).

## 6. Place Intelligence Graph Upgrade (Year 1, Q2)

- [ ] 6.1 Define edge weight update contract: 3 feedback sources (explicit, implicit, aggregate), per-cycle delta bounds (±0.1), absolute bounds ([0.0, 1.0]), update frequency (real-time for explicit, daily batch for aggregate).
- [ ] 6.2 Define temporal edge weight decay formula: exponential decay with half-life per edge type (place-atmosphere: 90 days, atmosphere-emotion: 180 days, emotion-need: 365 days, need-scene: 180 days), stale threshold (0.05), reactivation rules.
- [ ] 6.3 Define edge confidence model: observation_count scaling, source_agreement bonus, recency weighting, confidence → scoring weight mapping.
- [ ] 6.4 Define cross-user aggregation contract: anonymization rules, minimum cohort size (50 users), aggregation window (7 days), privacy threshold enforcement.
- [ ] 6.5 Define graph health metrics: edge coverage target (≥70%), weight distribution balance (no single atmosphere > 40%), stale edge ratio target (<10%), feedback coverage target (≥50% edges with feedback).

## 7. Explainability Narrative Upgrade (Year 1, Q3)

- [ ] 7.1 Define temporal narrative template schema: past-reference templates (with session_id, place_name, outcome variables), present-interpretation templates, future-expectation templates, confidence annotation per field.
- [ ] 7.2 Define counterfactual explanation contract: rejection reason categories (atmosphere_mismatch, distance_penalty, weather_unsuitable, time_restriction, repetition_penalty), template per category, integration with scoring rejection data.
- [ ] 7.3 Define graph path explainability template: per-edge-type template with variable substitution (emotion_context, need_description, scene_name, atmosphere_name, place_name), missing-edge fallback templates.
- [ ] 7.4 Define explanation personalization rules: dwell-time-based style adaptation (detailed vs brief), cross-session context inclusion threshold, multi-session trend narrative rules.

## 8. User Behavior Graph Design (Year 2, Q1)

- [ ] 8.1 Define anonymized pattern aggregation contract: user_id stripping rules, cohort_id assignment, pattern signature format (emotion → need → scene → outcome), minimum cohort size (50).
- [ ] 8.2 Define population need distribution schema: (city, time_of_day, day_of_week, emotion) → need_distribution, minimum sample size (30 sessions), cold-start integration rules.
- [ ] 8.3 Define behavioral archetype discovery specification: clustering algorithm requirements, minimum cluster size (20 users), archetype signature format, archetype → recommendation scoring integration.
- [ ] 8.4 Define population outcome benchmark schema: (emotion, scene, city) → outcome_stats, minimum sample (30), explainability citation format.

## 9. Longitudinal Intelligence Layer (Year 2, Q2)

- [ ] 9.1 Define concept-level learning signal contract: signal_type enum, source enum, confidence formula, supporting_evidence_count, observation_period_days, proposed_change_description format.
- [ ] 9.2 Define ontology evolution proposal pipeline: observation phase (90 days), shadow phase (60 days, influences logs only), validation phase (outcome improvement ≥ 0.15), promotion rules (≥500 supporting sessions), core promotion gate (human review).
- [ ] 9.3 Define learning rate governance: maximum 2 new concepts per ontology per quarter, maximum 10% entity reclassification per promotion, drift detection formulas.
- [ ] 9.4 Define reversibility contract: auto-demotion trigger (outcome quality below baseline for 30 days), quality recovery counter reset, demotion → observation transition rules.

## 10. Personalization Surface (Year 2, Q3)

- [ ] 10.1 Define per-user ontology weight schema: need weights (4-dim), emotion calibration mapping, space preference model, confidence per signal, cold-start defaults from City Emotion Map.
- [ ] 10.2 Define adaptive space preference model: per-scene attribute preferences, preference learning rules (from positive outcomes), tie-breaking integration with scoring.
- [ ] 10.3 Define personalization confidence tiers: low (<10 observations, use population), medium (10-50, blend), high (>50, use personal), blending formula.
- [ ] 10.4 Define cold-start personalization ramp: Phase 1 (sessions 1-2, population), Phase 2 (sessions 3-5, collect signals), Phase 3 (sessions 6-10, blend), Phase 4 (10+, personal primary).
- [ ] 10.5 Define personalization governance boundaries: no manipulation rules, autonomy respect rules, personalization data portability and deletion contract.
