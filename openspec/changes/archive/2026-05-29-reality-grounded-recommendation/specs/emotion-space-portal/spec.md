## MODIFIED Requirements

### Requirement: EmotionSpacePortal SHALL render multi-layer visual composition
The `EmotionSpacePortal` component SHALL render a visual area composed of exactly 3 layers stacked via CSS positioning:

1. **Base layer**: An `<img>` element displaying the location image from `VisualConfig.image_url`. When a `real_place_image_url` prop is provided and non-null, it SHALL be used as the base layer instead.
2. **Filter layer**: CSS `filter` properties applied to the base image (blur, brightness, contrast, saturate)
3. **Overlay layer**: A `::after` pseudo-element with `background: linear-gradient(...)` using `VisualConfig.overlay_colors` at `VisualConfig.overlay_opacity`

Additionally, a **grain texture layer** SHALL be applied as a fixed CSS `background-image` with `background-blend-mode: overlay` at `VisualConfig.grain_intensity` opacity.

#### Scenario: All layers render for a complete VisualConfig
- **WHEN** EmotionSpacePortal receives a valid VisualConfig with all fields populated
- **THEN** the component SHALL render all 3 layers plus grain texture
- **AND** the total visual SHALL present as a cohesive, emotionally-toned image

#### Scenario: Component renders in the Result Card's aspect-square area
- **WHEN** EmotionSpacePortal is placed inside the Result Card container
- **THEN** it SHALL fill the parent container's dimensions (100% width and height)
- **AND** maintain the `aspect-square` (1:1) ratio inherited from the parent

#### Scenario: Real place image used when available
- **WHEN** `real_place_image_url` prop is provided with a valid URL
- **THEN** the base layer `<img>` uses `real_place_image_url` instead of `VisualConfig.image_url`
- **AND** the emotion filter layer is still applied to create an emotionally-toned effect on the real photo

#### Scenario: Real place image with null URL falls back to emotion visual
- **WHEN** `real_place_image_url` is `null` or undefined
- **THEN** the base layer `<img>` uses `VisualConfig.image_url` (current behavior)

#### Scenario: Real place image load failure
- **WHEN** `real_place_image_url` fails to load (onerror event)
- **THEN** the component seamlessly falls back to `VisualConfig.image_url` with a CSS opacity transition (300ms)

### Requirement: EmotionSpacePortal SHALL apply CSS filters derived from VisualConfig
The component SHALL translate VisualConfig fields to CSS properties as follows:

- `blur_radius` → `filter: blur(${blur_radius}px)`
- `brightness` → `filter: brightness(${brightness})`
- `contrast` → `filter: contrast(${contrast})`
- `saturation` → `filter: saturate(${saturation})`
- `color_temperature` → `filter: sepia(${sepia_amount}) hue-rotate(${hue_degrees}deg)` where warm temperatures increase sepia and shift hue toward amber

All filter functions SHALL be combined into a single `filter` CSS property string.

#### Scenario: Warm color temperature applies sepia and amber hue shift
- **WHEN** `color_temperature=0.8` (warm)
- **THEN** the CSS filter string SHALL include `sepia()` with value > 0 and `hue-rotate()` shifting toward warm tones

#### Scenario: Neutral color temperature applies no sepia
- **WHEN** `color_temperature=0.5` (neutral)
- **THEN** the CSS filter string SHALL NOT include `sepia()` or `hue-rotate()`

#### Scenario: Filters applied to real place image
- **WHEN** `real_place_image_url` is provided and the emotion context is "疲惫" (fatigue)
- **THEN** the emotion filters (warm tone, reduced brightness, slight blur) are applied to the real place photo, creating an emotionally resonant visual while preserving the real location's recognizability
