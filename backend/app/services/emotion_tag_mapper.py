"""Emotion tag mapper — maps POI categories to emotion labels.

Uses rule-based YAML mapping for common categories,
with LLM fallback for unmapped ones.
"""

from __future__ import annotations

from pathlib import Path

import structlog
import yaml

logger = structlog.get_logger(__name__)

_SPEC_PATH = Path(__file__).parent.parent / "spec" / "emotion_space" / "poi_emotion_mapping.yaml"


class EmotionTagMapper:
    """Maps POI categories to emotion tags using rules + optional LLM fallback."""

    def __init__(self, mapping_path: str | Path | None = None):
        path = Path(mapping_path) if mapping_path else _SPEC_PATH
        with open(path, encoding="utf-8") as f:
            self._data = yaml.safe_load(f)
        self._mappings: dict = self._data.get("mappings", {})
        self._fallback = self._data.get("fallback", {})

    def map_category(self, category: str) -> list[dict]:
        """Map a POI category to emotion tags.

        Returns list of {label, weight, reason} dicts.
        Returns empty list if unmapped (caller should use LLM fallback).
        """
        # Direct match
        if category in self._mappings:
            entry = self._mappings[category]
            return [
                {"label": e["label"], "weight": e["weight"], "reason": e.get("reason", "")}
                for e in entry["emotions"]
            ]

        # Partial match — check if category contains a mapped keyword
        for mapped_key, entry in self._mappings.items():
            if mapped_key in category or category in mapped_key:
                return [
                    {"label": e["label"], "weight": e["weight"], "reason": e.get("reason", "")}
                    for e in entry["emotions"]
                ]

        return []

    def get_archetype_fit(self, category: str) -> str | None:
        """Get the space archetype that best fits this category."""
        if category in self._mappings:
            return self._mappings[category].get("archetype_fit")
        return None

    @property
    def needs_llm_fallback(self) -> bool:
        return self._fallback.get("use_llm", True)

    @property
    def confidence_threshold(self) -> float:
        return self._fallback.get("confidence_threshold", 0.7)

    @property
    def default_emotions(self) -> list[dict]:
        return self._fallback.get("default_emotions", [])

    @property
    def mapped_categories(self) -> list[str]:
        return list(self._mappings.keys())
