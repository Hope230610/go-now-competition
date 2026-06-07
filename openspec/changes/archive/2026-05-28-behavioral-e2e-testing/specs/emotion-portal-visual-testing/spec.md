## ADDED Requirements

### Requirement: Visual regression testing for EmotionSpacePortal
The testing system SHALL capture visual snapshots of the EmotionSpacePortal component and compare them against baselines to detect unintended visual changes.

#### Scenario: Snapshot capture
- **WHEN** the EmotionSpacePortal renders with a known emotional state input
- **THEN** a Playwright screenshot SHALL be captured and compared against the stored baseline
- **THEN** pixel差异超过 0.1% SHALL cause the test to fail

#### Scenario: Baseline update workflow
- **WHEN** a developer intentionally changes the EmotionSpacePortal visual output
- **THEN** they SHALL run `pytest --update-snapshots` to regenerate baselines
- **THEN** the new baselines SHALL be committed alongside the code change

### Requirement: Visual-emotion consistency rules
The EmotionSpacePortal visual output SHALL be consistent with the emotional state it represents.

#### Scenario: Color-emotion mapping
- **WHEN** the emotional state has negative valence (sadness, anxiety)
- **THEN** the portal's dominant color palette SHALL be in cool/muted tones (blues, grays, soft purples)
- **THEN** the portal SHALL NOT display bright, saturated warm colors (hot pink, bright orange)

#### Scenario: Animation intensity mapping
- **WHEN** the emotional state has low arousal (fatigue, calm)
- **THEN** portal animations SHALL be slow and gentle (transition duration ≥ 500ms)
- **THEN** the portal SHALL NOT display rapid, energetic animations

#### Scenario: Spatial density mapping
- **WHEN** the emotional state indicates overwhelm (anxiety, high intensity)
- **THEN** the portal SHALL display sparse, open visual elements
- **THEN** the portal SHALL NOT display dense, cluttered visual arrangements

### Requirement: Snapshot strategy
The testing system SHALL use a tiered snapshot strategy to balance coverage with maintenance cost.

#### Scenario: Critical path snapshots
- **WHEN** the test suite runs
- **THEN** snapshots SHALL be captured for: each primary emotion type, the transition animation between states, and the empty/loading state

#### Scenario: Snapshot versioning
- **WHEN** a snapshot baseline is updated
- **THEN** the old baseline SHALL be archived in `snapshots/archive/` with a timestamp
- **THEN** the new baseline SHALL be named with the commit hash that triggered the update

### Requirement: Perceptual testing validation
The testing system SHALL validate that the EmotionSpacePortal output is perceptually distinguishable across different emotional states.

#### Scenario: State distinguishability
- **WHEN** the portal renders for sadness vs. excitement
- **THEN** the visual outputs SHALL differ by more than 5% in structural similarity (SSIM)
- **THEN** a human reviewer would perceive them as different emotional representations

#### Scenario: Same-state consistency
- **WHEN** the portal renders twice for the same emotional state
- **THEN** the visual outputs SHALL be identical within 0.1% pixel difference
