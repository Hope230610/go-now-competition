## ADDED Requirements

### Requirement: Per-user ontology weighting
The system SHALL maintain per-user weights for each ontology dimension, learned from behavioral feedback. Weights adjust how the shared ontology is interpreted for each individual user.

#### Scenario: User-specific need priority
- **WHEN** a user consistently chooses connection-oriented spaces (8 out of 10 sessions)
- **THEN** their per-user need weights shift: connection=0.40, recovery=0.25, exploration=0.20, release=0.15 (vs population default 0.25 each)

#### Scenario: User-specific emotion calibration
- **WHEN** a user describes "tired" but their behavior pattern matches the "stress" archetype more than "fatigue"
- **THEN** the system adjusts their personal emotion calibration: "tired" → stress (weight 0.6), fatigue (weight 0.4)

#### Scenario: Cold-start user gets population defaults
- **WHEN** a user has <5 sessions
- **THEN** per-user weights default to population averages from City Emotion Map

### Requirement: Adaptive space preference model
The system SHALL maintain a per-user space preference model that learns which specific space attributes the user prefers within each scene type. This goes beyond the existing preference signals to capture individual spatial preferences.

#### Scenario: User prefers specific cafe atmosphere
- **WHEN** a user has positive outcomes at cafes with "warm lighting" and "bookshelf" attributes but neutral outcomes at cafes with "modern minimalist" attributes
- **THEN** the space preference model learns: within quiet_cafe scene, prefer warm_atmosphere + literary_decor over modern_minimalist

#### Scenario: Preference applied to scoring
- **WHEN** two cafes score equally on the base formula
- **THEN** the space preference model breaks the tie in favor of the user's preferred atmosphere variant

### Requirement: Personalization confidence and fallback
Each personalization signal SHALL carry confidence based on observation count. Low-confidence signals (<10 observations) fall back to population defaults; medium (10-50) blend personal and population; high (>50) use personal model.

#### Scenario: High confidence personalization
- **WHEN** a user has 60 sessions showing strong preference for outdoor spaces
- **THEN** outdoor_affinity personal weight has confidence 0.85 and is fully applied in scoring

#### Scenario: Medium confidence blend
- **WHEN** a user has 25 sessions showing mild preference for mornings
- **THEN** morning preference has confidence 0.5 and is blended 50/50 with population default

#### Scenario: Low confidence fallback
- **WHEN** a user has 3 sessions
- **THEN** all personalization signals have confidence <0.3 and population defaults are used entirely

### Requirement: Personalization boundary — no manipulation
Personalization SHALL never be used to: increase engagement through emotional exploitation, create dependency on the system, or push users toward high-stimulation choices when they need recovery. Governance enforces these boundaries.

#### Scenario: Governance blocks manipulation
- **WHEN** personalization model suggests a user "prefers" high-stimulation spaces but their emotional state indicates recovery need
- **THEN** recovery need takes priority regardless of personalization signal; the manipulation guard prevents using preference data to override emotional safety

#### Scenario: Personalization respects autonomy
- **WHEN** a user consistently dismisses personalized recommendations
- **THEN** the system reduces personalization weight (not increase pushiness) and falls back to broader recommendation diversity

### Requirement: Personalization data portability and deletion
Per-user personalization data SHALL be exportable (for user inspection) and fully deletable (GDPR right to erasure). Deletion resets the user to cold-start state with no residual influence from learned models.

#### Scenario: User requests data export
- **WHEN** user requests personalization data export
- **THEN** the system produces a human-readable summary of: learned need weights, emotion calibrations, space preferences, and session count per model

#### Scenario: User requests deletion
- **WHEN** user requests personalization data deletion
- **THEN** all per-user weights are reset to population defaults, learned calibrations are deleted, and the user enters cold-start mode; aggregated population data is unaffected

### Requirement: Cold-start personalization strategy
New users (0-5 sessions) SHALL receive a 3-phase personalization ramp: Phase 1 (sessions 1-2) uses population defaults from City Emotion Map; Phase 2 (sessions 3-5) begins collecting signals but still uses population model; Phase 3 (sessions 6-10) blends personal signals with population priors; after session 10, personal model is primary.

#### Scenario: Phase 1 — pure population
- **WHEN** a new user's first session is stress at 08:00 in Beijing
- **THEN** recommendations use Beijing morning stress population distribution (recovery=0.55, exploration=0.15, etc.)

#### Scenario: Phase 3 — blended
- **WHEN** a user has 8 sessions showing consistent preference for exploration
- **THEN** the recommendation uses 60% personal exploration preference + 40% population default
