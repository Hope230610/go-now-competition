"""SceneResolutionService — 确定性场景解析服务。

Implements the deterministic Emotion → Scene mapping algorithm:
1. Collect emotion tags from analysis
2. Find matching rules by tag and intensity range
3. Compute candidate scores with confidence model
4. Deduplicate across emotion tags
5. Rank and return top 3 candidates

Confidence model: base_confidence × intensity_match_factor × emotion_clarity_factor
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.emotion_scene_rule import EmotionSceneRule
from app.repositories.emotion_scene_rule import EmotionSceneRuleRepository
from app.schemas.emotion_scene_rule import SceneCandidate, SceneResolutionResult

logger = structlog.get_logger(__name__)

DEFAULT_SCENE_ID = "quiet_recovery"
DEFAULT_SCENE_NAME = "安静恢复"
DEFAULT_CONFIDENCE = 0.3
LOW_CONFIDENCE_THRESHOLD = 0.3
MAX_CANDIDATES = 3


def _intensity_match_factor(intensity: float, min_val: float, max_val: float) -> float:
    """Compute intensity match factor: 1.0 when centered, decaying to 0.7 at edges."""
    if max_val == min_val:
        return 1.0
    mid = (min_val + max_val) / 2.0
    half_range = (max_val - min_val) / 2.0
    distance_from_center = abs(intensity - mid) / half_range
    # Linear decay from 1.0 at center to 0.7 at edges
    return max(0.7, 1.0 - 0.3 * distance_from_center)


def _compute_confidence(
    base_confidence: float,
    intensity: float,
    intensity_min: float,
    intensity_max: float,
    emotion_clarity: float | None = None,
) -> float:
    """Compute final confidence: base × intensity_factor × clarity_factor."""
    intensity_factor = _intensity_match_factor(intensity, intensity_min, intensity_max)
    clarity_factor = emotion_clarity if emotion_clarity is not None else 1.0
    return round(base_confidence * intensity_factor * clarity_factor, 3)


class SceneResolutionService:
    """Deterministic scene resolution from emotion tags."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._rule_repo = EmotionSceneRuleRepository(db)

    async def resolve(
        self,
        emotion_tags: list[str],
        intensity: float = 5.0,
        emotion_clarity: float | None = None,
    ) -> SceneResolutionResult:
        """Resolve scene candidates from emotion tags.

        Args:
            emotion_tags: List of emotion labels from analysis.
            intensity: Overall emotion intensity (0-10).
            emotion_clarity: Emotion analysis confidence (0-1), or None.

        Returns:
            SceneResolutionResult with ranked candidates.
        """
        if not emotion_tags:
            return self._fallback(emotion_clarity)

        # Collect all matching rules across all tags
        candidates: dict[str, dict] = {}
        matched_rules: list[dict] = []

        for tag in emotion_tags:
            rules = await self._rule_repo.find_matching_rules(tag, intensity)
            for rule in rules:
                matched_rules.append({
                    "emotion_tag": rule.emotion_tag,
                    "scene_id": rule.scene_id,
                    "base_confidence": rule.base_confidence,
                    "weight": rule.weight,
                })

                confidence = _compute_confidence(
                    base_confidence=rule.base_confidence,
                    intensity=intensity,
                    intensity_min=rule.intensity_min,
                    intensity_max=rule.intensity_max,
                    emotion_clarity=emotion_clarity,
                )

                score = confidence * rule.weight

                if rule.scene_id in candidates:
                    # Sum scores from multiple emotion tags
                    candidates[rule.scene_id]["score"] += score
                    candidates[rule.scene_id]["confidence"] = max(
                        candidates[rule.scene_id]["confidence"], confidence
                    )
                else:
                    candidates[rule.scene_id] = {
                        "scene_id": rule.scene_id,
                        "score": score,
                        "confidence": confidence,
                    }

        if not candidates:
            logger.info(
                "scene_resolution.no_rules_matched",
                tags=emotion_tags,
                intensity=intensity,
            )
            return self._fallback(emotion_clarity)

        # Rank by total score
        ranked = sorted(
            candidates.values(),
            key=lambda c: c["score"],
            reverse=True,
        )[:MAX_CANDIDATES]

        # Normalize scores to 0-1 range
        max_score = ranked[0]["score"] if ranked else 1.0
        top = ranked[0]

        result = SceneResolutionResult(
            candidates=[
                SceneCandidate(
                    scene_id=c["scene_id"],
                    name_zh="",  # Will be filled by caller from registry
                    score=round(c["score"] / max_score, 3) if max_score > 0 else 0.0,
                    confidence=c["confidence"],
                )
                for c in ranked
            ],
            input_tags=emotion_tags,
            input_confidence=emotion_clarity,
            low_confidence=top["confidence"] < LOW_CONFIDENCE_THRESHOLD,
        )

        logger.info(
            "scene_resolution.completed",
            tags=emotion_tags,
            top_scene=top["scene_id"],
            top_confidence=top["confidence"],
            candidate_count=len(ranked),
            low_confidence=result.low_confidence,
        )

        return result

    def _fallback(self, emotion_clarity: float | None = None) -> SceneResolutionResult:
        """Return default scene when no rules match."""
        return SceneResolutionResult(
            candidates=[
                SceneCandidate(
                    scene_id=DEFAULT_SCENE_ID,
                    name_zh=DEFAULT_SCENE_NAME,
                    score=1.0,
                    confidence=DEFAULT_CONFIDENCE,
                )
            ],
            input_tags=[],
            input_confidence=emotion_clarity,
            low_confidence=True,
        )
