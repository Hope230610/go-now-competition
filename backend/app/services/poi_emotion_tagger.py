"""POIEmotionTagger — LLM-driven emotion tag generation for places.

Generates 8-dimension emotion profiles from POI metadata (type, tags,
rating, price, atmosphere), replacing manual YAML rules with AI-powered
tagging that scales to all POI types.
"""

from __future__ import annotations

import time
from pathlib import Path

import structlog

from app.ai.client import GeminiClient
from app.ai.parser import _extract_json

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "poi_emotion_tagging.txt"

# Expected tag dimensions
EMOTION_TAGS = [
    "quiet", "social", "recovery", "exploration",
    "creative", "nature", "foodie", "romantic",
]


def _load_prompt_template() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_prompt(
    place_type: str,
    tags: list[str],
    rating: float | None,
    price_level: str | None,
    atmosphere_summary: str | None,
) -> str:
    template = _load_prompt_template()
    return template.replace("{{place_type}}", place_type or "未知") \
        .replace("{{tags}}", ", ".join(tags) if tags else "无") \
        .replace("{{rating}}", str(rating) if rating else "未知") \
        .replace("{{price_level}}", price_level or "未知") \
        .replace("{{atmosphere_summary}}", atmosphere_summary or "无描述")


def _validate_output(raw: dict) -> dict[str, float]:
    """Validate and clamp tag values to [0.0, 1.0]."""
    result = {}
    for tag in EMOTION_TAGS:
        val = raw.get(tag, 0.5)
        try:
            val = float(val)
        except (ValueError, TypeError):
            val = 0.5
        result[tag] = round(max(0.0, min(1.0, val)), 2)
    return result


class POIEmotionTagger:
    """Generate emotion tags for POIs using LLM."""

    def __init__(self):
        self._gemini: GeminiClient | None = None

    def _get_client(self) -> GeminiClient:
        if self._gemini is None:
            self._gemini = GeminiClient()
        return self._gemini

    async def tag_single(
        self,
        place_type: str,
        tags: list[str] | None = None,
        rating: float | None = None,
        price_level: str | None = None,
        atmosphere_summary: str | None = None,
    ) -> dict[str, float] | None:
        """Generate emotion tags for a single POI.

        Returns dict of tag→weight, or None on failure.
        """
        start = time.monotonic()
        try:
            client = self._get_client()
            prompt = _build_prompt(
                place_type, tags or [], rating, price_level, atmosphere_summary,
            )
            raw_text = await client.generate_raw(prompt)
            raw_json = _extract_json(raw_text)
            result = _validate_output(raw_json)

            elapsed = int((time.monotonic() - start) * 1000)
            logger.info(
                "poi_tagger.success",
                place_type=place_type,
                elapsed_ms=elapsed,
                tags=result,
            )
            return result

        except Exception as e:
            elapsed = int((time.monotonic() - start) * 1000)
            logger.warning(
                "poi_tagger.failed",
                place_type=place_type,
                error=str(e),
                elapsed_ms=elapsed,
            )
            return None
