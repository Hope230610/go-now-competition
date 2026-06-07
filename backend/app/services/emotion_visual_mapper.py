"""EmotionVisualMapper — maps emotion data to VisualConfig for Emotion Space Portal.

Stateless pure-function module. Takes emotion analysis + scenario + place type,
returns a deterministic VisualConfig for frontend rendering.

Governance: within Emotion Runtime boundary. No side effects, no DB access.
"""

from __future__ import annotations

import structlog

from app.schemas.visual_config import VisualConfig
from app.services.visual_mapping_registry import (
    DEFAULT_GRADIENT_IMAGE,
    DEFAULT_IMAGE_CATEGORY,
    DEFAULT_MOOD,
    EMOTION_MOOD_MAP,
    IMAGE_BASE_PATH,
    IMAGE_LIBRARY,
    MOOD_OVERLAY_COLORS,
    OUTDOOR_GENERIC_CATEGORY,
    PLACE_TYPE_IMAGE_CATEGORY,
    arousal_to_blur,
    arousal_to_contrast,
    intensity_to_filter_intensity,
    place_type_to_brightness,
    place_type_to_saturation,
    valence_to_color_temperature,
)

logger = structlog.get_logger(__name__)


def map_emotion_to_visual(
    *,
    primary_emotion: str,
    valence: float = 0.0,
    arousal: float = 0.5,
    intensity: float = 0.5,
    scenario_type: str | None = None,
    place_type: str = "park",
) -> VisualConfig:
    """Map emotion analysis data to a VisualConfig.

    Pure function — no side effects, deterministic output.

    Args:
        primary_emotion: canonical emotion ID (e.g., "fatigue", "stress")
        valence: [-1.0, 1.0], negative=unpleasant, positive=pleasant
        arousal: [0.0, 1.0], low=calm, high=excited
        intensity: [0.0, 1.0], emotion intensity
        scenario_type: optional scenario context (e.g., "solo_evening")
        place_type: place category (e.g., "cafe", "park")

    Returns:
        VisualConfig with image selection and all filter parameters.
    """
    # Step 1: Resolve mood category from emotion
    mood_category = EMOTION_MOOD_MAP.get(primary_emotion, DEFAULT_MOOD)

    # Step 2: Resolve image category from place type
    image_category = PLACE_TYPE_IMAGE_CATEGORY.get(
        place_type.lower(), DEFAULT_IMAGE_CATEGORY
    )

    # Step 3: Select image (deterministic, with fallback chain)
    image_url, use_gradient_fallback = _select_image(
        image_category, mood_category
    )

    # Step 4: Derive overlay colors from mood
    overlay_colors = MOOD_OVERLAY_COLORS.get(
        mood_category, MOOD_OVERLAY_COLORS[DEFAULT_MOOD]
    )

    # Step 5: Compute filter parameters
    color_temperature = valence_to_color_temperature(valence)
    blur_radius = arousal_to_blur(arousal)
    contrast = arousal_to_contrast(arousal)
    filter_intensity = intensity_to_filter_intensity(intensity)
    saturation = place_type_to_saturation(place_type, mood_category)
    brightness = place_type_to_brightness(place_type)

    # Step 6: Grain intensity — subtle for calm moods, slightly more for energetic
    grain_intensity = round(0.05 + (arousal * 0.10), 2)  # 0.05–0.15

    # Step 7: Overlay opacity — slightly higher when using gradient fallback
    overlay_opacity = 0.4 if use_gradient_fallback else 0.2

    # Step 8: Overlay direction — bottom-up for image mode, full for gradient fallback
    overlay_direction = "full" if use_gradient_fallback else "bottom-up"

    return VisualConfig(
        image_url=image_url,
        filter_intensity=filter_intensity,
        color_temperature=color_temperature,
        saturation=saturation,
        blur_radius=blur_radius,
        brightness=brightness,
        contrast=contrast,
        overlay_colors=overlay_colors,
        overlay_opacity=overlay_opacity,
        grain_intensity=grain_intensity,
        use_gradient_fallback=use_gradient_fallback,
        overlay_direction=overlay_direction,
    )


def _select_image(
    image_category: str,
    mood_category: str,
) -> tuple[str, bool]:
    """Select image URL using deterministic 4-tier fallback.

    Returns:
        (image_url, use_gradient_fallback)
    """
    # Tier 1: Exact match (place_type, mood)
    key = (image_category, mood_category)
    if key in IMAGE_LIBRARY:
        filename = IMAGE_LIBRARY[key]
        url = f"{IMAGE_BASE_PATH}/{filename}"
        return url, False

    # Tier 2: Neutral mood for this place type
    neutral_key = (image_category, DEFAULT_MOOD)
    if neutral_key in IMAGE_LIBRARY:
        filename = IMAGE_LIBRARY[neutral_key]
        url = f"{IMAGE_BASE_PATH}/{filename}"
        logger.warning(
            "visual_mapper.fallback_to_neutral_mood",
            image_category=image_category,
            mood_category=mood_category,
        )
        return url, False

    # Tier 3: outdoor_generic for this mood, then neutral
    generic_mood_key = (OUTDOOR_GENERIC_CATEGORY, mood_category)
    if generic_mood_key in IMAGE_LIBRARY:
        filename = IMAGE_LIBRARY[generic_mood_key]
        url = f"{IMAGE_BASE_PATH}/{filename}"
        logger.warning(
            "visual_mapper.fallback_to_outdoor_generic",
            image_category=image_category,
            mood_category=mood_category,
        )
        return url, False

    generic_neutral_key = (OUTDOOR_GENERIC_CATEGORY, DEFAULT_MOOD)
    if generic_neutral_key in IMAGE_LIBRARY:
        filename = IMAGE_LIBRARY[generic_neutral_key]
        url = f"{IMAGE_BASE_PATH}/{filename}"
        logger.warning(
            "visual_mapper.fallback_to_outdoor_generic_neutral",
            image_category=image_category,
            mood_category=mood_category,
        )
        return url, False

    # Tier 4: Default gradient
    logger.warning(
        "visual_mapper.fallback_to_gradient",
        image_category=image_category,
        mood_category=mood_category,
    )
    return DEFAULT_GRADIENT_IMAGE, True
