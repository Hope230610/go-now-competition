## ADDED Requirements

### Requirement: EmotionVisualMapper SHALL map emotion data to VisualConfig

The system SHALL provide an `EmotionVisualMapper` service that accepts emotion analysis, scenario context, and place type data, and produces a deterministic `VisualConfig` output containing image selection and filter parameters.

**Inputs:**
- `primary_emotion: str` — canonical emotion ID (e.g., "fatigue", "stress", "boredom", "sadness", "excitement", "loneliness", "restlessness")
- `valence: float` — [-1.0, 1.0], negative = unpleasant, positive = pleasant
- `arousal: float` — [0.0, 1.0], low = calm, high = excited
- `intensity: float` — [0.0, 1.0], emotion intensity
- `scenario_type: str | None` — e.g., "solo_evening", "rainy_afternoon"
- `place_type: str` — e.g., "cafe", "park", "bookstore", "gym"

**Output:** `VisualConfig` (see schema below)

#### Scenario: Standard mapping for known emotion and place type
- **WHEN** EmotionVisualMapper receives `primary_emotion="fatigue"`, `valence=-0.3`, `arousal=0.2`, `intensity=0.6`, `place_type="cafe"`
- **THEN** it SHALL return a VisualConfig with:
  - `image_url` pointing to a fatigue-mood cafe image from the curated library
  - `color_temperature` in warm range (≥ 0.6)
  - `blur_radius` > 0 (soft focus for low arousal)
  - `overlay_colors` with warm tones
  - `filter_intensity` ≤ 0.6

#### Scenario: Unknown emotion falls back to valence-based mapping
- **WHEN** EmotionVisualMapper receives an `primary_emotion` not in the 7 canonical categories
- **THEN** it SHALL derive visual parameters from `valence` and `arousal` values directly, using the neutral-fallback mapping rules

#### Scenario: Unknown place type falls back to generic category
- **WHEN** EmotionVisualMapper receives a `place_type` not present in the curated image library
- **THEN** it SHALL select an image from the "outdoor_generic" fallback category and log a warning via structlog

### Requirement: VisualConfig schema SHALL contain image selection and filter parameters

The `VisualConfig` schema SHALL contain the following fields:

- `image_url: str` — relative path to the selected image (e.g., `/images/emotion-spaces/cafe_warm_01.jpg`)
- `filter_intensity: float` — [0.0, 0.6], overall strength of emotional filter treatment
- `color_temperature: float` — [0.0, 1.0], where 0.0 = cool blue, 0.5 = neutral, 1.0 = warm amber
- `saturation: float` — [0.6, 1.2], color saturation multiplier
- `blur_radius: float` — [0.0, 4.0], gaussian blur in pixels
- `brightness: float` — [0.8, 1.2], brightness multiplier
- `contrast: float` — [0.8, 1.1], contrast multiplier
- `overlay_colors: list[str]` — 2-3 hex color strings for gradient overlay
- `overlay_opacity: float` — [0.1, 0.4], opacity of the gradient overlay layer (default 0.2)
- `grain_intensity: float` — [0.0, 0.3], noise/grain texture strength
- `overlay_direction: str` — "full" (diagonal gradient) or "bottom-up" (bottom-to-top fade, default for image mode)

#### Scenario: VisualConfig is valid and consumable
- **WHEN** a VisualConfig is produced by EmotionVisualMapper
- **THEN** all float fields SHALL be within their specified ranges
- **AND** `image_url` SHALL be a non-empty string
- **AND** `overlay_colors` SHALL contain exactly 2-3 valid hex color strings

#### Scenario: VisualConfig serializes to JSON for API transport
- **WHEN** VisualConfig is included in an API response
- **THEN** it SHALL serialize as a JSON object with all fields present (no omitted optionals)

### Requirement: Filter intensity SHALL have a hard ceiling of 0.6

The `filter_intensity` field SHALL NOT exceed 0.6 regardless of input emotion intensity. When `intensity > 0.7`, the mapper SHALL use logarithmic scaling: `filter_intensity = 0.6 * (1 - exp(-2 * intensity))`, which asymptotically approaches but never reaches 0.6.

#### Scenario: High emotion intensity does not produce over-filtered visuals
- **WHEN** `intensity=1.0` (maximum)
- **THEN** `filter_intensity` SHALL be ≤ 0.6 (approximately 0.52)

#### Scenario: Low emotion intensity produces subtle filtering
- **WHEN** `intensity=0.2`
- **THEN** `filter_intensity` SHALL be ≤ 0.25

### Requirement: EmotionVisualMapper SHALL derive visual parameters from emotion dimensions

The mapper SHALL translate emotion data to visual parameters using these dimension mappings:

- **valence → color_temperature**: negative valence maps to warmer temperatures (compensation), positive valence maps to neutral-to-slightly-cool
- **arousal → blur_radius + contrast**: low arousal = more blur + lower contrast (calm/soft), high arousal = less blur + higher contrast (sharp/energetic)
- **primary_emotion → overlay_colors**: each of the 7 emotion categories maps to a distinct color palette (from EmotionLegend color system)
- **place_type → saturation + brightness**: indoor places slightly warmer/brighter, outdoor places slightly more saturated

#### Scenario: Fatigue emotion produces warm, soft visual parameters
- **WHEN** `primary_emotion="fatigue"`, `arousal=0.2`
- **THEN** `color_temperature` SHALL be ≥ 0.65
- **AND** `blur_radius` SHALL be ≥ 1.0
- **AND** `contrast` SHALL be ≤ 0.95

#### Scenario: Stress emotion produces cool, open visual parameters
- **WHEN** `primary_emotion="stress"`, `valence=-0.5`
- **THEN** `overlay_colors` SHALL include at least one cool-tone color (blue/green hue)
- **AND** `blur_radius` SHALL be ≤ 2.0 (less blur — representing openness/clarity)

### Requirement: EmotionVisualMapper SHALL use deterministic image selection

The mapper SHALL select images using a deterministic hash of `(place_type, mood_category)` where `mood_category` is derived from `primary_emotion`. The same inputs SHALL always produce the same `image_url`.

#### Scenario: Same inputs produce same image
- **WHEN** EmotionVisualMapper is called twice with identical `primary_emotion="fatigue"` and `place_type="cafe"`
- **THEN** both calls SHALL return the same `image_url`

#### Scenario: Different mood categories select different images for same place type
- **WHEN** EmotionVisualMapper is called with `place_type="cafe"` but different `primary_emotion` values ("fatigue" vs "stress")
- **THEN** the two calls MAY return different `image_url` values

### Requirement: EmotionVisualMapper SHALL provide fallback for missing image matches

When no curated image exists for the given `(place_type, mood_category)` combination, the mapper SHALL:
1. First attempt fallback to `(place_type, "neutral")` — a default mood image for that place type
2. If still no match, fallback to `("outdoor_generic", mood_category)` — a generic outdoor image for the mood
3. If still no match, fallback to `("outdoor_generic", "neutral")` — a generic outdoor image with neutral mood
4. If still no match, fallback to `image_url="/images/emotion-spaces/default_gradient.jpg"` and set `use_gradient_fallback=true` in the config
5. Log the fallback path via `structlog.get_logger(__name__).warning()`

#### Scenario: Unmapped place type triggers outdoor_generic fallback
- **WHEN** `place_type="yoga_studio"` has no curated images
- **THEN** the mapper SHALL attempt `yoga_studio_neutral`, then `outdoor_generic + mood`, then `outdoor_generic_neutral`
- **AND** the response SHALL include `use_gradient_fallback=false` if outdoor_generic image was found

#### Scenario: Gradient fallback only when all image tiers exhausted
- **WHEN** all 4 image tiers fail (exact → neutral → outdoor_generic_mood → outdoor_generic_neutral)
- **THEN** the mapper SHALL fallback to `default_gradient`
- **AND** the response SHALL include `use_gradient_fallback=true`

#### Scenario: Gradient fallback still produces emotion-appropriate colors
- **WHEN** `use_gradient_fallback=true`
- **THEN** `overlay_colors` SHALL still reflect the emotion category's color palette
- **AND** `overlay_opacity` SHALL be increased to 0.4 (from normal 0.2) to compensate for missing imagery
- **AND** `overlay_direction` SHALL be `"full"` (diagonal gradient for gradient-only mode)
