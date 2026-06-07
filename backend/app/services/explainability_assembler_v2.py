"""ExplainabilityAssembler — 构建推荐推理链。

Builds structured reasoning chains from scene resolution + place match results.
Connects emotion → need → scene → place for every recommendation.
"""

from __future__ import annotations

import structlog

from app.db.rationale_templates import (
    EMOTION_LABEL_MAP,
    render_rationale,
)
from app.schemas.emotion_scene_rule import SceneResolutionResult
from app.schemas.explainability import ReasoningChain
from app.schemas.place_scene import PlaceMatchResult

logger = structlog.get_logger(__name__)


def _build_rationale_key(emotion_tag: str, scene_id: str) -> str:
    """Build rationale key from emotion tag and scene_id.

    E.g., ("疲劳", "quiet_recovery") → "fatigue_to_quiet_recovery"
    """
    tag_map = {
        "疲劳": "fatigue",
        "压力": "stress",
        "压力大": "stress",
        "无聊": "boredom",
        "孤独": "loneliness",
        "低落": "down",
        "焦虑": "anxiety",
        "好奇心": "curiosity",
        "想要活动": "want_activity",
        "想要专注": "want_focus",
        "想要逃离": "want_escape",
        "需要安慰": "need_comfort",
        "想要社交感": "want_social",
        "疲惫": "exhausted",
        "轻度疲劳": "fatigue",
    }
    scene_map = {
        "quiet_recovery": "quiet_recovery",
        "gentle_walk": "gentle_walk",
        "photo_exploration": "photo_exploration",
        "people_watching": "people_watching",
        "comfort_food": "comfort_food",
        "focus_session": "focus_session",
        "urban_escape": "urban_escape",
    }
    en_tag = tag_map.get(emotion_tag, "default")
    en_scene = scene_map.get(scene_id, "unknown")
    return f"{en_tag}_to_{en_scene}"


class ExplainabilityAssembler:
    """Build reasoning chains for recommendations."""

    def build_reasoning_chain(
        self,
        *,
        emotion_tags: list[str],
        emotion_intensity: float | None = None,
        scene_resolution: SceneResolutionResult | None = None,
        place_match: PlaceMatchResult | None = None,
        scene_name: str | None = None,
    ) -> ReasoningChain:
        """Build a reasoning chain from resolution and match data.

        Args:
            emotion_tags: Input emotion tags.
            emotion_intensity: Overall intensity.
            scene_resolution: Scene resolution result.
            place_match: Place match result.
            scene_name: Scene display name.

        Returns:
            ReasoningChain with full trace.
        """
        scene_id = None
        match_score = None
        rationale_key = None
        emotion_rationale = None

        if scene_resolution and scene_resolution.candidates:
            top = scene_resolution.candidates[0]
            scene_id = top.scene_id
            match_score = top.score

        if place_match:
            scene_id = place_match.scene_id
            match_score = place_match.match_score

        if emotion_tags and scene_id:
            rationale_key = _build_rationale_key(emotion_tags[0], scene_id)
            emotion_label = EMOTION_LABEL_MAP.get(emotion_tags[0], emotion_tags[0])
            display_scene = scene_name or scene_id
            emotion_rationale = render_rationale(
                rationale_key=rationale_key,
                emotion_label=emotion_label,
                scene_name=display_scene,
            )

        chain = ReasoningChain(
            emotion_tags=emotion_tags,
            emotion_intensity=emotion_intensity,
            scene_id=scene_id,
            scene_name=scene_name,
            match_score=match_score,
            rationale_key=rationale_key,
            emotion_rationale=emotion_rationale,
        )

        logger.debug(
            "explainability.chain_built",
            scene_id=scene_id,
            rationale_key=rationale_key,
        )

        return chain
