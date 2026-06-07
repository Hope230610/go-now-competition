"""VisualConfig — emotion-driven visual parameters for Emotion Space Portal.

Maps emotion analysis + scenario + place type to CSS-consumable visual config.
All float fields use Field(ge=..., le=...) validation per project convention.
"""

from pydantic import BaseModel, Field


class VisualConfig(BaseModel):
    """Visual configuration for the Emotion Space Portal.

    Produced by EmotionVisualMapper, consumed by frontend EmotionSpacePortal.
    All parameters are CSS-consumable (filter, gradient, opacity, etc.).
    """

    image_url: str = Field(
        default="/images/emotion-spaces/default_gradient.jpg",
        description="Relative path to the selected background image",
    )

    # --- Filter parameters (applied as CSS filter on base image) ---

    filter_intensity: float = Field(
        ge=0.0,
        le=0.6,
        default=0.3,
        description="Overall emotional filter strength (0.0-0.6, hard ceiling)",
    )

    color_temperature: float = Field(
        ge=0.0,
        le=1.0,
        default=0.5,
        description="0.0=cool blue, 0.5=neutral, 1.0=warm amber",
    )

    saturation: float = Field(
        ge=0.6,
        le=1.2,
        default=1.0,
        description="CSS saturate() multiplier",
    )

    blur_radius: float = Field(
        ge=0.0,
        le=4.0,
        default=0.0,
        description="CSS blur() in pixels — soft focus for calm moods",
    )

    brightness: float = Field(
        ge=0.8,
        le=1.2,
        default=1.0,
        description="CSS brightness() multiplier",
    )

    contrast: float = Field(
        ge=0.8,
        le=1.1,
        default=1.0,
        description="CSS contrast() multiplier",
    )

    # --- Overlay layer (gradient on top of image) ---

    overlay_colors: list[str] = Field(
        default_factory=lambda: ["#E3F2FD", "#BBDEFB"],
        description="2-3 hex color strings for gradient overlay",
        min_length=2,
        max_length=3,
    )

    overlay_opacity: float = Field(
        ge=0.1,
        le=0.5,
        default=0.2,
        description="Opacity of the gradient overlay layer",
    )

    # --- Overlay direction ---

    overlay_direction: str = Field(
        default="full",
        description="'full' = 135deg diagonal gradient, 'bottom-up' = bottom-to-top gradient",
        pattern=r"^(full|bottom-up)$",
    )

    # --- Grain / texture layer ---

    grain_intensity: float = Field(
        ge=0.0,
        le=0.3,
        default=0.0,
        description="Noise/grain texture strength (0.0=none, 0.3=heavy)",
    )

    # --- Fallback indicator ---

    use_gradient_fallback: bool = Field(
        default=False,
        description="True when no curated image was found — frontend should render gradient-only",
    )
