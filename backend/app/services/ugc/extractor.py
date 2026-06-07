"""UGC Feature Extractor — uses LLM to extract structured features from reviews."""

from __future__ import annotations

import logging
from pathlib import Path

from app.ai.client import GeminiClient
from app.ai.parser import _extract_json
from app.services.ugc.models import UGCFeatureVector

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "ugc_extraction.txt"

# Default feature vectors by POI category when LLM extraction fails
_CATEGORY_DEFAULTS: dict[str, UGCFeatureVector] = {
    "cafe": UGCFeatureVector(
        quiet_score=0.7, crowd_score=0.4, wait_risk=0.3,
        solo_friendly=0.8, date_friendly=0.6, recovery_value=0.7,
        noise_level=0.3,
    ),
    "park": UGCFeatureVector(
        quiet_score=0.8, crowd_score=0.3, wait_risk=0.1,
        solo_friendly=0.9, date_friendly=0.5, recovery_value=0.8,
        noise_level=0.2,
    ),
    "restaurant": UGCFeatureVector(
        quiet_score=0.4, crowd_score=0.6, wait_risk=0.5,
        solo_friendly=0.4, date_friendly=0.7, recovery_value=0.4,
        noise_level=0.6,
    ),
    "bookstore": UGCFeatureVector(
        quiet_score=0.85, crowd_score=0.2, wait_risk=0.1,
        solo_friendly=0.9, date_friendly=0.4, recovery_value=0.7,
        noise_level=0.15,
    ),
    "museum": UGCFeatureVector(
        quiet_score=0.75, crowd_score=0.5, wait_risk=0.3,
        solo_friendly=0.8, date_friendly=0.5, recovery_value=0.6,
        noise_level=0.25,
    ),
    "spa": UGCFeatureVector(
        quiet_score=0.9, crowd_score=0.2, wait_risk=0.2,
        solo_friendly=0.8, date_friendly=0.6, recovery_value=0.9,
        noise_level=0.1,
    ),
}

_DEFAULT_FALLBACK = UGCFeatureVector()  # all 0.5


class UGCExtractor:
    """Extracts UGC feature vectors from review text using LLM."""

    def __init__(self) -> None:
        self._client: GeminiClient | None = None
        self._prompt_template: str | None = None

    def _get_client(self) -> GeminiClient:
        if self._client is None:
            self._client = GeminiClient()
        return self._client

    def _get_prompt_template(self) -> str:
        if self._prompt_template is None:
            self._prompt_template = _PROMPT_PATH.read_text(encoding="utf-8")
        return self._prompt_template

    async def extract(
        self,
        poi_name: str,
        poi_type: str,
        reviews: list[str],
    ) -> tuple[UGCFeatureVector, bool]:
        """Extract UGC features from review text.

        Returns (feature_vector, used_llm). On LLM failure, returns
        a category-based default vector with used_llm=False.
        """
        if not reviews:
            return self._get_default(poi_type), False

        reviews_text = "\n".join(f"- {r}" for r in reviews[:10])

        try:
            client = self._get_client()
            template = self._get_prompt_template()
            prompt = template.format(
                poi_name=poi_name,
                poi_type=poi_type,
                reviews_text=reviews_text,
            )

            raw = await client.generate_raw(prompt)
            data = _extract_json(raw)

            feature = UGCFeatureVector(
                quiet_score=float(data.get("quiet_score", 0.5)),
                crowd_score=float(data.get("crowd_score", 0.5)),
                wait_risk=float(data.get("wait_risk", 0.5)),
                solo_friendly=float(data.get("solo_friendly", 0.5)),
                date_friendly=float(data.get("date_friendly", 0.5)),
                recovery_value=float(data.get("recovery_value", 0.5)),
                noise_level=float(data.get("noise_level", 0.5)),
            )

            confidence = "low" if len(reviews) < 3 else "normal"
            logger.info(
                "UGC extraction for %s: %s (confidence=%s)",
                poi_name, feature.to_dict(), confidence,
            )
            return feature, True

        except Exception as e:
            logger.warning("UGC extraction failed for %s: %s", poi_name, e)
            return self._get_default(poi_type), False

    def _get_default(self, poi_type: str) -> UGCFeatureVector:
        """Get default feature vector based on POI type."""
        poi_type_lower = poi_type.lower()
        for key, default in _CATEGORY_DEFAULTS.items():
            if key in poi_type_lower:
                return default
        return _DEFAULT_FALLBACK
