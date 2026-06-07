"""Visual Mapping Registry — static configuration for emotion → visual mapping.

Contains all lookup tables, color palettes, and fallback defaults
used by EmotionVisualMapper. Separated for testability and maintainability.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# Emotion → Mood Category mapping
# ---------------------------------------------------------------------------

EMOTION_MOOD_MAP: dict[str, str] = {
    "fatigue": "warm_calm",
    "stress": "open_relief",
    "boredom": "curious_wander",
    "sadness": "gentle_comfort",
    "excitement": "vibrant_energy",
    "loneliness": "warm_connect",
    "restlessness": "quiet_release",
}

DEFAULT_MOOD = "neutral"


# ---------------------------------------------------------------------------
# Mood → Overlay Colors (from EmotionLegend color system)
# ---------------------------------------------------------------------------

MOOD_OVERLAY_COLORS: dict[str, list[str]] = {
    "warm_calm":      ["#FFF3E0", "#FFCC02"],       # fatigue → amber/warm
    "open_relief":    ["#E3F2FD", "#81D4FA"],       # stress → sky blue
    "curious_wander": ["#E8F5E9", "#A5D6A7"],       # boredom → soft green
    "gentle_comfort": ["#F3E5F5", "#CE93D8"],       # sadness → lavender
    "vibrant_energy": ["#FFF8E1", "#FF8A65"],       # excitement → warm orange
    "warm_connect":   ["#FBE9E7", "#FFAB91"],       # loneliness → soft coral
    "quiet_release":  ["#E0F7FA", "#80DEEA"],       # restlessness → cyan
    "neutral":        ["#ECEFF1", "#B0BEC5"],       # fallback → cool grey
}


# ---------------------------------------------------------------------------
# Place Type → Image Category mapping
# ---------------------------------------------------------------------------

PLACE_TYPE_IMAGE_CATEGORY: dict[str, str] = {
    "cafe": "cafe",
    "coffee": "cafe",
    "park": "park",
    "garden": "park",
    "bookstore": "bookstore",
    "library": "bookstore",
    "cinema": "cinema",
    "theater": "cinema",
    "gym": "fitness",
    "fitness": "fitness",
    "restaurant": "restaurant",
    "bar": "restaurant",
    "lake": "waterfront",
    "river": "waterfront",
    "waterfront": "waterfront",
    "beach": "waterfront",
    "mountain": "nature",
    "nature": "nature",
    "trail": "nature",
    "mall": "shopping",
    "shopping": "shopping",
    "museum": "museum",
    "gallery": "museum",
    "temple": "temple",
    "church": "temple",
}

DEFAULT_IMAGE_CATEGORY = "outdoor_generic"

OUTDOOR_GENERIC_CATEGORY = "outdoor_generic"


# ---------------------------------------------------------------------------
# Curated Image Library index
# ---------------------------------------------------------------------------

# Format: (image_category, mood_category) → image filename
# MVP: 5 place types × 4 moods = 20 curated images
IMAGE_LIBRARY: dict[tuple[str, str], str] = {
    # --- cafe ---
    ("cafe", "warm_calm"):      "cafe_warm_01.jpg",
    ("cafe", "open_relief"):    "cafe_open_01.jpg",
    ("cafe", "gentle_comfort"): "cafe_comfort_01.jpg",
    ("cafe", "neutral"):        "cafe_neutral_01.jpg",
    # --- park ---
    ("park", "warm_calm"):      "park_warm_01.jpg",
    ("park", "open_relief"):    "park_open_01.jpg",
    ("park", "curious_wander"): "park_wander_01.jpg",
    ("park", "neutral"):        "park_neutral_01.jpg",
    # --- bookstore ---
    ("bookstore", "warm_calm"):      "bookstore_warm_01.jpg",
    ("bookstore", "gentle_comfort"): "bookstore_comfort_01.jpg",
    ("bookstore", "curious_wander"): "bookstore_wander_01.jpg",
    ("bookstore", "neutral"):        "bookstore_neutral_01.jpg",
    # --- nature ---
    ("nature", "open_relief"):    "nature_open_01.jpg",
    ("nature", "quiet_release"):  "nature_release_01.jpg",
    ("nature", "curious_wander"): "nature_wander_01.jpg",
    ("nature", "neutral"):        "nature_neutral_01.jpg",
    # --- waterfront ---
    ("waterfront", "open_relief"):    "waterfront_open_01.jpg",
    ("waterfront", "gentle_comfort"): "waterfront_comfort_01.jpg",
    ("waterfront", "quiet_release"):  "waterfront_release_01.jpg",
    ("waterfront", "neutral"):        "waterfront_neutral_01.jpg",
    # --- outdoor_generic (Tier 3 fallback for unmapped place types) ---
    ("outdoor_generic", "warm_calm"):      "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "open_relief"):    "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "curious_wander"): "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "gentle_comfort"): "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "vibrant_energy"): "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "warm_connect"):   "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "quiet_release"):  "outdoor_generic_neutral_01.jpg",
    ("outdoor_generic", "neutral"):        "outdoor_generic_neutral_01.jpg",
}

IMAGE_BASE_PATH = "/images/emotion-spaces"

DEFAULT_GRADIENT_IMAGE = f"{IMAGE_BASE_PATH}/default_gradient.jpg"


# ---------------------------------------------------------------------------
# Valence → Color Temperature mapping
# ---------------------------------------------------------------------------

# Negative valence → warmer (compensation), positive → neutral-to-cool
def valence_to_color_temperature(valence: float) -> float:
    """Map valence [-1.0, 1.0] to color temperature [0.0, 1.0].

    Negative valence (unpleasant) → warm (high temp, compensation).
    Positive valence (pleasant) → neutral-to-cool (low-mid temp).
    """
    # Clamp valence
    v = max(-1.0, min(1.0, valence))
    # Linear map: valence -1.0 → temp 0.85, valence 0.0 → 0.5, valence 1.0 → 0.3
    temperature = 0.5 - (v * 0.35)
    return round(max(0.0, min(1.0, temperature)), 2)


# ---------------------------------------------------------------------------
# Arousal → Blur + Contrast mapping
# ---------------------------------------------------------------------------

def arousal_to_blur(arousal: float) -> float:
    """Low arousal → more blur (calm/soft), high arousal → less blur."""
    a = max(0.0, min(1.0, arousal))
    # Low arousal (0.0) → 3.0px blur, high arousal (1.0) → 0.0px blur
    return round(max(0.0, min(4.0, 3.0 * (1.0 - a))), 2)


def arousal_to_contrast(arousal: float) -> float:
    """Low arousal → lower contrast (soft), high arousal → higher contrast (sharp)."""
    a = max(0.0, min(1.0, arousal))
    # Low arousal (0.0) → 0.85, high arousal (1.0) → 1.05
    return round(max(0.8, min(1.1, 0.85 + (a * 0.20))), 2)


# ---------------------------------------------------------------------------
# Intensity → Filter Intensity (logarithmic ceiling)
# ---------------------------------------------------------------------------

def intensity_to_filter_intensity(intensity: float) -> float:
    """Map emotion intensity to filter intensity with hard ceiling at 0.6.

    Uses logarithmic scaling: 0.6 * (1 - exp(-2 * intensity))
    Ensures filter never exceeds 0.6 regardless of input intensity.
    """
    import math

    i = max(0.0, min(1.0, intensity))
    raw = 0.6 * (1.0 - math.exp(-2.0 * i))
    return round(max(0.0, min(0.6, raw)), 2)


# ---------------------------------------------------------------------------
# Place Type → Saturation + Brightness
# ---------------------------------------------------------------------------

INDOOR_PLACE_TYPES = {"cafe", "bookstore", "cinema", "restaurant", "bar", "mall", "museum", "gallery", "temple"}


def place_type_to_saturation(place_type: str, base_mood: str = "neutral") -> float:
    """Indoor places slightly warmer/brighter, outdoor places slightly more saturated."""
    is_indoor = place_type in INDOOR_PLACE_TYPES
    if is_indoor:
        return 0.95  # slightly desaturated for indoor warmth
    return 1.05  # slightly more saturated for outdoor vibrancy


def place_type_to_brightness(place_type: str) -> float:
    """Indoor places slightly brighter, outdoor places natural."""
    is_indoor = place_type in INDOOR_PLACE_TYPES
    if is_indoor:
        return 1.05  # warm indoor lighting
    return 1.0  # natural light


# ---------------------------------------------------------------------------
# Fallback defaults
# ---------------------------------------------------------------------------

VISUAL_DEFAULTS = {
    "filter_intensity": 0.3,
    "color_temperature": 0.5,
    "saturation": 1.0,
    "blur_radius": 0.0,
    "brightness": 1.0,
    "contrast": 1.0,
    "overlay_colors": ["#ECEFF1", "#B0BEC5"],
    "overlay_opacity": 0.2,
    "grain_intensity": 0.05,
}
