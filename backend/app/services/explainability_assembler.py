"""ExplainabilityAssembler — constructs explainability data from pipeline outputs.

Reads existing pipeline computation (CognitiveResolution, SpaceMatchingOutput,
ConstraintGate results, EmotionAnalysisOutput) and maps them to the 5-field
explainability contract. No LLM calls — pure mapping from internal traces.
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ExplainabilityData:
    """The 5-field explainability contract for a single recommendation item."""

    psychological_need: str
    behavior_goal: str
    why_this_scene: str
    why_low_pressure: str
    expected_emotional_shift: str


@dataclass
class ExplainabilityAssembler:
    """Assembles explainability data from pipeline context outputs.

    Reads from:
    - CognitiveResolution → psychological_need, behavior_goal
    - SpaceMatchingOutput → why_this_scene
    - ConstraintGate soft violations → why_low_pressure
    - EmotionAnalysisOutput → expected_emotional_shift

    All data comes from existing pipeline computation. No additional LLM calls.
    """

    def assemble(
        self,
        *,
        cognitive_resolution=None,
        space_matching=None,
        constraint_violations: list[dict] | None = None,
        emotion_analysis=None,
    ) -> ExplainabilityData | None:
        """Build explainability from pipeline outputs.

        Returns None if critical data is missing (fallback path).
        """
        if cognitive_resolution is None or emotion_analysis is None:
            logger.debug("explainability.assemble.skip", reason="missing_critical_data")
            return None

        try:
            psychological_need = self._build_psychological_need(cognitive_resolution)
            behavior_goal = self._build_behavior_goal(cognitive_resolution)
            why_this_scene = self._build_why_this_scene(space_matching)
            why_low_pressure = self._build_why_low_pressure(constraint_violations or [])
            expected_emotional_shift = self._build_expected_shift(emotion_analysis)

            return ExplainabilityData(
                psychological_need=psychological_need,
                behavior_goal=behavior_goal,
                why_this_scene=why_this_scene,
                why_low_pressure=why_low_pressure,
                expected_emotional_shift=expected_emotional_shift,
            )
        except Exception:
            logger.warning("explainability.assemble.error", exc_info=True)
            return None

    def to_record_fields(self, data: ExplainabilityData) -> dict:
        """Convert ExplainabilityData to ExplainabilityRecord constructor kwargs."""
        return {
            "emotion_reasoning": data.psychological_need,
            "scenario_reasoning": data.why_this_scene,
            "emotion_match_detail": {
                "psychological_need": data.psychological_need,
                "behavior_goal": data.behavior_goal,
                "expected_emotional_shift": data.expected_emotional_shift,
            },
            "scenario_match_detail": {
                "why_this_scene": data.why_this_scene,
                "why_low_pressure": data.why_low_pressure,
            },
            "distance_factor": None,
            "historical_reference": None,
        }

    def to_response_dict(self, data: ExplainabilityData) -> dict:
        """Convert ExplainabilityData to API response dict."""
        return {
            "psychological_need": data.psychological_need,
            "behavior_goal": data.behavior_goal,
            "why_this_scene": data.why_this_scene,
            "why_low_pressure": data.why_low_pressure,
            "expected_emotional_shift": data.expected_emotional_shift,
        }

    # --- Private mapping methods ---

    def _build_psychological_need(self, cr) -> str:
        """Map CognitiveResolution.psychological_need to user-facing text."""
        need = cr.psychological_need
        primary = need.primary if hasattr(need, "primary") else "recovery"
        reasoning = need.reasoning if hasattr(need, "reasoning") else ""

        need_map = {
            "recovery": "你现在可能需要一个安静的空间来恢复能量",
            "connection": "你现在可能需要一些温暖的陪伴感",
            "exploration": "你现在可能需要一个新的场景来转换心情",
            "comfort": "你现在可能需要一个熟悉、安全的环境",
            "action": "你现在可能需要一个简单的行动来打破停滞",
        }

        base = need_map.get(primary, "你现在需要一个适合当下状态的空间")
        if reasoning:
            return f"{base}。{reasoning}"
        return base

    def _build_behavior_goal(self, cr) -> str:
        """Map CognitiveResolution.intervention_strategy.behavior_goal to user-facing text."""
        strategy = cr.intervention_strategy
        goal = strategy.behavior_goal if hasattr(strategy, "behavior_goal") else ""

        if goal:
            return goal

        strategy_id = strategy.strategy_id if hasattr(strategy, "strategy_id") else ""
        strategy_map = {
            "low_pressure_activation": "在不增加压力的前提下，帮助你迈出一小步",
            "gentle_accompaniment": "陪你待在当下的情绪里，不催促你行动",
            "exploration_push": "鼓励你尝试一个新的、低风险的场景",
            "social_connection": "帮你在熟悉的环境里找到一些温暖的连接",
        }
        return strategy_map.get(strategy_id, "帮助你从当前状态逐渐过渡到更好的状态")

    def _build_why_this_scene(self, space_matching) -> str:
        """Map SpaceMatchingOutput.top archetype dimension scores to rationale."""
        if space_matching is None:
            return "这个场景匹配了你当前的空间需求"

        archetypes = space_matching.ranked_archetypes if hasattr(space_matching, "ranked_archetypes") else []
        if not archetypes:
            return "这个场景匹配了你当前的空间需求"

        top = archetypes[0]
        name = top.archetype_name_zh if hasattr(top, "archetype_name_zh") else "推荐场景"
        dims = top.dimension_scores if hasattr(top, "dimension_scores") else []

        exact_matches = [d for d in dims if hasattr(d, "match_type") and d.match_type == "exact"]
        if exact_matches:
            match_desc = "、".join(d.dimension for d in exact_matches[:2])
            return f"{name}在{match_desc}维度上与你的需求完全匹配"

        partial = [d for d in dims if hasattr(d, "match_type") and d.match_type == "partial"]
        if partial:
            match_desc = "、".join(d.dimension for d in partial[:2])
            return f"{name}在{match_desc}维度上部分满足你的需求"

        return f"{name}综合评分最高，适合你当前的状态"

    def _build_why_low_pressure(self, constraint_violations: list[dict]) -> str:
        """Build low-pressure rationale from soft constraint reasoning."""
        soft_violations = [
            v for v in constraint_violations
            if v.get("constraint_type") == "soft"
        ]

        if not soft_violations:
            return "这个选择不会给你带来额外的压力"

        reasons = []
        for v in soft_violations[:2]:
            reasons.append(v.get("reason", ""))

        if reasons:
            return "已排除高压力选项，" + "；".join(reasons)
        return "已排除高压力选项，确保这个选择适合你当前的状态"

    def _build_expected_shift(self, emotion_analysis) -> str:
        """Map EmotionAnalysisOutput to expected emotional transition."""
        valence = getattr(emotion_analysis, "valence", None)
        intensity = getattr(emotion_analysis, "intensity", 5)
        primary = getattr(emotion_analysis, "primary_emotion", "restlessness")

        if valence is not None and valence < -0.5:
            return "希望帮助你从低落中逐渐恢复平静"
        if valence is not None and valence < -0.2:
            return "希望帮助你从疲惫逐渐过渡到放松"
        if valence is not None and valence > 0.3:
            return "希望帮助你保持当前的好心情，并延续这种积极状态"

        if intensity >= 7:
            return "希望帮助你缓解当前的强烈情绪，逐渐恢复平衡"

        return "希望帮助你从当前状态自然过渡到更舒适的状态"
