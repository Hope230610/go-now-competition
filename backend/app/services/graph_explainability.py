# -*- coding: utf-8 -*-
"""Graph-Edge Explainability Assembler — generates Chinese explanations from graph paths."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExplainabilityResult:
    why_here: str
    why_now: str
    emotion_connection: str
    need_support: str
    reasoning_chain: dict


NEED_DESCRIPTIONS: dict[str, str] = {
    "recovery": "恢复精力",
    "exploration": "探索新鲜",
    "connection": "感受连接",
    "release": "释放压力",
}

GROUP_DESCRIPTIONS: dict[str, str] = {
    "safety": "安全安静的氛围",
    "release": "释放放松的氛围",
    "exploration": "充满新鲜感的氛围",
    "connection": "温暖连接的氛围",
    "observation": "安静观察的氛围",
}

EMOTION_CONNECTION_TEMPLATES: dict[str, str] = {
    "疲劳": "你现在可能需要一个安静的地方休息",
    "压力": "释放一些压力可能对你有帮助",
    "焦虑": "一个安全的空间可能让你感到安心",
    "无聊": "一些新鲜的体验可能会让你开心",
    "孤独": "和人在一起可能会让你感到温暖",
    "烦躁": "换个环境可能会让你舒服一些",
    "低落": "一个温暖的空间可能会让你好受一些",
}


class GraphExplainabilityAssembler:
    """Assembles user-facing explanations from the Emotion Space Map graph path."""

    def assemble(
        self,
        *,
        emotion_tag: str | None = None,
        need_type: str | None = None,
        atmosphere_group: str | None = None,
        atmosphere_template: str | None = None,
        place_name: str | None = None,
        scene_name: str | None = None,
    ) -> ExplainabilityResult:
        # Why this place
        why_parts = []
        if place_name:
            why_parts.append(place_name)
        if atmosphere_group and atmosphere_group in GROUP_DESCRIPTIONS:
            why_parts.append(GROUP_DESCRIPTIONS[atmosphere_group])
        if scene_name:
            why_parts.append(f"适合{scene_name}")
        why_here = "，".join(why_parts) if why_parts else "这个地方可能适合你"

        # Why now
        why_now = "现在是个好时机" if not emotion_tag else f"现在的心情可能适合"

        # Emotion connection
        emotion_connection = (
            EMOTION_CONNECTION_TEMPLATES.get(emotion_tag, "你的感受值得被关注")
            if emotion_tag else "你的感受值得被关注"
        )

        # Need support
        need_desc = NEED_DESCRIPTIONS.get(need_type, "") if need_type else ""
        need_support = f"这里可以帮助你{need_desc}" if need_desc else "这里可能会让你感觉好一些"

        # Template-based explanation if available
        if atmosphere_template and place_name:
            why_here = atmosphere_template.replace("{{place_name}}", place_name)
            if emotion_tag:
                why_here = why_here.replace("{{emotion_context}}", emotion_tag)

        reasoning_chain = {
            "emotion": emotion_tag,
            "need": need_type,
            "atmosphere_group": atmosphere_group,
            "place_name": place_name,
            "scene_name": scene_name,
            "template_used": atmosphere_template is not None,
        }

        return ExplainabilityResult(
            why_here=why_here,
            why_now=why_now,
            emotion_connection=emotion_connection,
            need_support=need_support,
            reasoning_chain=reasoning_chain,
        )

    def assemble_from_scored_place(
        self,
        scored_place,
        emotion_tag: str | None = None,
        need_type: str | None = None,
        scene_name: str | None = None,
        atmosphere_group: str | None = None,
    ) -> ExplainabilityResult:
        """Convenience method to assemble from a ScoredPlace object."""
        top_need = None
        if scored_place.need_scores:
            top_need = max(scored_place.need_scores, key=scored_place.need_scores.get)

        return self.assemble(
            emotion_tag=emotion_tag,
            need_type=need_type or top_need,
            atmosphere_group=atmosphere_group,
            place_name=scored_place.place_name,
            scene_name=scene_name,
        )
