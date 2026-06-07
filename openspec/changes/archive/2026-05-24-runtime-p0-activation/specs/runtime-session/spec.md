## ADDED Requirements

### Requirement: Behavior control None-safety
The pipeline behavior control steps SHALL handle None values from partial emotion analysis without crashing. All arithmetic on emotion output fields SHALL use safe defaults when values are absent.

#### Scenario: Probability estimation survives None intensity
- **WHEN** `emotion_out.intensity` is None and `emotion_out.valence` is 0.3
- **THEN** the pipeline SHALL use a neutral default intensity (0.5) for behavior probability estimation and continue without fallback

#### Scenario: Intervention dial survives None emotion fields
- **WHEN** `emotion_out.intensity` is None and `emotion_out.valence` is None
- **THEN** the pipeline SHALL pass safe default values (intensity=0.5, valence=0.0) to `intervention_dial.calibrate()` and produce a valid `InterventionProfile`

#### Scenario: Behavior state None does not crash pipeline
- **WHEN** `context.user_behavior_state` is None (cold-start user)
- **THEN** the pipeline SHALL use cold-start defaults for behavior probability and intervention, and continue to recommendation generation

### Requirement: Intervention dial defense-in-depth
The `calibrate()` function in `intervention_dial.py` SHALL treat None parameter values as their neutral defaults at function entry, regardless of what the caller provides.

#### Scenario: None strength defaults to moderate
- **WHEN** `calibrate()` is called with `policy.strength=None`
- **THEN** the function SHALL use strength=0.5 as the baseline before applying policy-specific adjustments

#### Scenario: None emotion parameters use neutral defaults
- **WHEN** `calibrate()` is called with `emotion_intensity=None` and `emotion_valence=None`
- **THEN** the function SHALL use emotion_intensity=0.5 and emotion_valence=0.0 as defaults
