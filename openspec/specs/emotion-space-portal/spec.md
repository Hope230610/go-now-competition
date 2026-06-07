## ADDED Requirements

### Requirement: EmotionSpacePortal SHALL render multi-layer visual composition

The `EmotionSpacePortal` component SHALL render a visual area composed of exactly 3 layers stacked via CSS positioning:

1. **Base layer**: An `<img>` element displaying the location image from `VisualConfig.image_url`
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
- **THEN** the CSS filter string SHALL NOT include `sepia()` or SHALL use `sepia(0)`

### Requirement: EmotionSpacePortal SHALL render gradient overlay with emotion-appropriate colors

The overlay layer SHALL render a CSS `linear-gradient` using colors from `VisualConfig.overlay_colors`. The gradient direction is controlled by `VisualConfig.overlay_direction`:

- `overlay_direction="full"` (default): `linear-gradient(135deg, color1, color2)` — diagonal top-left to bottom-right
- `overlay_direction="bottom-up"`: `linear-gradient(to top, last_color 0%, transparent 60%)` — bottom-up fade for image-forward display
- Opacity: controlled by `overlay_opacity` via CSS `opacity` on the overlay element

#### Scenario: Fatigue emotion renders warm amber overlay
- **WHEN** `overlay_colors=["#FFF3E0", "#FF6D00"]` (warm amber palette)
- **THEN** the overlay SHALL render as a diagonal warm gradient from light amber to deep orange

#### Scenario: Overlay does not obscure the base image
- **WHEN** `overlay_opacity=0.2` (default range)
- **THEN** the base image SHALL remain clearly visible through the overlay
- **AND** the overlay SHALL enhance mood without hiding location details

#### Scenario: Bottom-up overlay keeps top of image clear
- **WHEN** `overlay_direction="bottom-up"`
- **THEN** the gradient SHALL start transparent at 60% height and deepen toward the bottom
- **AND** the top 60% of the image SHALL remain unobscured

### Requirement: EmotionSpacePortal SHALL support graceful image loading and fallback

The component SHALL handle image loading states:

1. **Loading state**: Show a solid background color derived from the first `overlay_colors` value, with a subtle pulse animation
2. **Loaded state**: Fade in the image over 300ms using Framer Motion `animate` prop
3. **Error state**: If image fails to load, render the gradient-only fallback (overlay + grain, no base image) and log a console warning

#### Scenario: Slow image load shows loading state
- **WHEN** the image at `VisualConfig.image_url` takes > 200ms to load
- **THEN** the component SHALL display a solid background with the first overlay color
- **AND** SHALL transition to the full image with a 300ms fade when loaded

#### Scenario: Broken image URL triggers fallback
- **WHEN** the image at `VisualConfig.image_url` returns a 404 or network error
- **THEN** the component SHALL render gradient-only mode (overlay + grain, no base image)
- **AND** the visual SHALL still convey the intended emotion through color and texture

### Requirement: EmotionSpacePortal SHALL animate visual transitions between recommendations

When the user switches between recommendation cards (via horizontal scroll), the EmotionSpacePortal SHALL transition its visual parameters smoothly:

- Color/opacity changes: CSS `transition: all 400ms ease-out`
- Image changes: Cross-fade using Framer Motion `AnimatePresence` with `exitBeforeEnter` mode
- Filter parameter changes: Interpolated over 400ms

#### Scenario: Switching between recommendations with different emotions
- **WHEN** user scrolls from a "fatigue" recommendation to a "stress" recommendation
- **THEN** the visual SHALL smoothly transition from warm tones to cool tones over ~400ms
- **AND** the base image SHALL cross-fade without a jarring cut

#### Scenario: Rapid switching does not cause visual glitches
- **WHEN** user quickly swipes through multiple recommendations
- **THEN** intermediate transitions SHALL not accumulate or cause flickering
- **AND** only the final selected recommendation's visual SHALL be fully rendered

### Requirement: EmotionSpacePortal SHALL preserve overlay action buttons

The existing Heart (save) and Share action buttons (`absolute top-6 right-6` with `bg-white/50 backdrop-blur`) SHALL remain functional and visually consistent when placed inside EmotionSpacePortal.

#### Scenario: Action buttons remain visible over all visual combinations
- **WHEN** any valid VisualConfig is rendered
- **THEN** the Heart and Share buttons SHALL remain visible with sufficient contrast
- **AND** buttons SHALL use `backdrop-blur` to ensure readability over varied backgrounds

### Requirement: EmotionSpacePortal SHALL maintain accessibility

The component SHALL not rely solely on color to convey information. The visual area is decorative (the actual recommendation text is below it), so no `alt` text is required for the emotion-filtered image. However:

- The base image SHALL include an empty `alt=""` to mark it as decorative
- The component SHALL not trap keyboard focus
- Filter effects SHALL not reduce text contrast below 4.5:1 for any overlaid text elements

#### Scenario: Screen reader skips decorative visual area
- **WHEN** a screen reader encounters EmotionSpacePortal
- **THEN** it SHALL skip the image (decorative, `alt=""`)
- **AND** focus SHALL proceed to the recommendation title and action buttons
