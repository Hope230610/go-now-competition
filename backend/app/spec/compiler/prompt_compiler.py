"""Prompt Compiler — Generates prompts from Spec definitions.

Compiles YAML Spec files into structured prompt templates at startup.
Prompts are NOT hardcoded — they are derived from the Spec Layer.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.spec.compiler.domain_mapper import DomainMapper, PromptVocabulary
from app.spec.core.registry import SpecRegistry


@dataclass(frozen=True)
class CompiledPrompt:
    """A compiled prompt template ready for runtime rendering."""

    name: str
    version: str
    template: str
    required_variables: list[str]
    constraints: dict[str, Any]
    compiled_at: str
    spec_hash: str


class PromptCompiler:
    """Compiles Spec definitions into prompt templates.

    All prompts are generated from the Spec Layer — no hardcoded prompts.
    Deterministic: same Spec → same compiled prompt.
    """

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._mapper = DomainMapper()
        self._compiled: dict[str, CompiledPrompt] = {}
        self._vocabulary: PromptVocabulary | None = None

    def compile_all(self) -> dict[str, CompiledPrompt]:
        """Compile all prompts from Spec. Call at startup."""
        self._vocabulary = self._mapper.build_full_vocabulary(
            self._registry.emotion_taxonomy,
            self._registry.scenario_rules,
            self._registry.recommendation_rules,
            self._registry.ai_behavior_kernel,
        )

        self._compiled = {
            "emotion_analysis": self._compile_emotion_analysis(),
            "recommendation_generation": self._compile_recommendation(),
            "motivation_message": self._compile_motivation(),
            "expression_generation": self._compile_expression(),  # 6B-Core: expression-only
        }
        return self._compiled

    def get(self, name: str) -> CompiledPrompt:
        """Get a compiled prompt by name."""
        if not self._compiled:
            self.compile_all()
        return self._compiled[name]

    @property
    def vocabulary(self) -> PromptVocabulary:
        if self._vocabulary is None:
            raise RuntimeError("PromptCompiler not initialized. Call compile_all() first.")
        return self._vocabulary

    # -- Emotion Analysis Prompt -------------------------------------------

    def _compile_emotion_analysis(self) -> CompiledPrompt:
        """Compile the emotion analysis prompt from Spec."""
        v = self.vocabulary
        emotion_enum = self._mapper.build_emotion_enumeration(
            self._registry.emotion_taxonomy
        )
        intensity = self._registry.emotion_taxonomy.intensity

        template = (
            f"{v.persona}\n\n"
            f"你的任务是分析用户输入中的情绪状态。\n\n"
            f"## 可选情绪标签\n"
            f"{emotion_enum}\n\n"
            f"## 强度范围\n"
            f"强度 scale: {intensity.scale[0]}-{intensity.scale[1]}\n"
            f"  低 (low): {intensity.semantics.get('low', (1, 3))}\n"
            f"  中 (medium): {intensity.semantics.get('medium', (4, 6))}\n"
            f"  高 (high): {intensity.semantics.get('high', (7, 8))}\n"
            f"  极端 (extreme): {intensity.semantics.get('extreme', (9, 10))}\n\n"
            f"## 用户输入\n"
            f"{{{{user_input}}}}\n\n"
            f"## 输出要求\n"
            f"返回严格的 JSON 格式:\n"
            f'{{"primary_emotion": "情绪ID", "intensity": 数字, '
            f'"confidence": 0.0-1.0, "raw_labels_matched": ["匹配的标签"]}}\n'
            f"schema_version=v1"
        )

        return CompiledPrompt(
            name="emotion_analysis",
            version=self._registry.emotion_taxonomy.schema_version,
            template=template,
            required_variables=["user_input"],
            constraints={
                "emotion_ids": self._registry.get_emotion_ids(),
                "intensity_range": (intensity.scale[0], intensity.scale[1]),
            },
            compiled_at=self._now(),
            spec_hash=self._registry.get_spec_hash("emotion_taxonomy.yaml"),
        )

    # -- Recommendation Prompt ---------------------------------------------

    def _compile_recommendation(self) -> CompiledPrompt:
        """Compile the recommendation generation prompt from Spec."""
        v = self.vocabulary
        scenario_enum = self._mapper.build_scenario_enumeration(
            self._registry.scenario_rules
        )
        activity_types_str = "、".join(v.activity_types)
        c = self._registry.get_recommendation_constraints()

        anti_block = v.anti_manipulation_block
        coercion_block = v.coercion_block
        tone_block = v.tone_instructions

        template = (
            f"{v.persona}\n\n"
            f"你的任务是根据用户的情绪分析和场景推理，生成个性化的出行推荐。\n\n"
            f"## 情绪分析结果\n"
            f"{{{{emotion_analysis}}}}\n\n"
            f"## 场景推理结果\n"
            f"{{{{scenario}}}}\n\n"
            f"## 地点数据\n"
            f"{{{{has_place_data}}}}\n\n"
            f"## 可选场景类型\n"
            f"{scenario_enum}\n\n"
            f"## 推荐活动类型\n"
            f"{activity_types_str}\n\n"
            f"## 推荐约束\n"
            f"- 最多{c.max_items}个推荐\n"
            f"- 每个推荐必须是不同的activity_type\n"
            f"- 每个推荐必须包含reason，说明为什么适合用户当前情绪\n"
            f"- motivation_message 必须是温和鼓励的语气\n"
            f"- estimated_time 格式: \"1-2小时\" 或 \"30分钟\"\n\n"
            f"{tone_block}\n\n"
            f"{anti_block}\n\n"
            f"{coercion_block}\n\n"
            f"## 输出要求\n"
            f"返回严格的 JSON 数组格式:\n"
            f'[{{"title": "推荐名称", "description": "简述", '
            f'"reason": "为什么适合", "location_name": "地点类型", '
            f'"activity_type": "活动类型", "estimated_time": "时间", '
            f'"motivation_message": "温和鼓励语"}}]\n'
            f"schema_version=v1"
        )

        return CompiledPrompt(
            name="recommendation_generation",
            version=self._registry.recommendation_rules.schema_version,
            template=template,
            required_variables=["emotion_analysis", "scenario", "has_place_data"],
            constraints={
                "max_items": c.max_items,
                "required_fields": c.required_fields,
                "activity_types": v.activity_types,
            },
            compiled_at=self._now(),
            spec_hash=self._registry.get_spec_hash("recommendation_rules.yaml"),
        )

    # -- Expression Generation Prompt (6B-Core: LLM = narrator only) --------

    def _compile_expression(self) -> CompiledPrompt:
        """Compile the expression generation prompt for 6B-Core deterministic selection.

        6B-Core: LLM receives selected archetype + constraints
        LLM does NOT choose alternatives - it describes the selected archetype.
        """
        v = self.vocabulary
        anti_block = v.anti_manipulation_block
        coercion_block = v.coercion_block
        tone_block = v.tone_instructions

        template = (
            f"{v.persona}\n\n"
            f"你的任务是描述一个已经被系统选定的行动方案。\n\n"
            f"## 重要约束（必须遵守）\n"
            f"❗ 你不能选择其他活动\n"
            f"❗ 你不能建议替代方案\n"
            f"❗ 你只能描述下面指定的行动方案\n"
            f"❗ place_name 必须使用下方提供的真实地点名称，禁止编造地名\n\n"
            f"## 用户情绪状态\n"
            f"{{{{emotion_analysis}}}}\n\n"
            f"## 系统选定的行动方案\n"
            f"{{{{archetype}}}}\n\n"
            f"{{{{poi_context}}}}\n\n"
            f"{tone_block}\n\n"
            f"{anti_block}\n\n"
            f"{coercion_block}\n\n"
            f"## 输出要求\n"
            f"基于系统选定的行动方案，生成一个具体的、可执行的推荐。\n"
            f"如果提供了真实地点数据，必须使用真实的地点名称作为 place_name。\n"
            f"禁止输出「想去的地方」「户外」「某个地方」等抽象词语。\n"
            f"emotion_rationale 需要解释为什么这个地点适合用户当前的情绪状态（1-2句话）。\n"
            f"返回严格的 JSON 格式:\n"
            f'[{{"title": "行动标题", "description": "具体描述", '
            f'"reason": "为什么适合", "location_name": "真实地点名称", '
            f'"activity_type": "活动类型", "estimated_time": "时间", '
            f'"motivation_message": "温和鼓励语", '
            f'"place_name": "真实地点名", "place_area": "区域", '
            f'"atmosphere_tags": ["氛围标签"], '
            f'"emotion_rationale": "情绪匹配理由", '
            f'"map_search_query": "地图搜索词"}}]\n'
            f"schema_version=v1"
        )

        return CompiledPrompt(
            name="expression_generation",
            version="6b-core-v2",
            template=template,
            required_variables=["emotion_analysis", "archetype", "poi_context"],
            constraints={
                "max_items": 1,  # 6B-Core: single selection
                "required_fields": ["title", "description", "reason", "location_name", "activity_type", "estimated_time", "motivation_message"],
            },
            compiled_at=self._now(),
            spec_hash=hashlib.sha256(template.encode()).hexdigest(),
        )

    # -- Motivation Message Prompt -----------------------------------------

    def _compile_motivation(self) -> CompiledPrompt:
        """Compile the motivation message prompt from Spec."""
        v = self.vocabulary
        tone_block = v.tone_instructions
        anti_block = v.anti_manipulation_block
        coercion_block = v.coercion_block

        template = (
            f"{v.persona}\n\n"
            f"你的任务是生成一条温暖、克制的出发鼓励语。\n\n"
            f"## 用户情绪状态\n"
            f"{{{{emotion_analysis}}}}\n\n"
            f"## 场景推理\n"
            f"{{{{scenario}}}}\n\n"
            f"## 推荐内容\n"
            f"{{{{recommendations}}}}\n\n"
            f"## 行为上下文\n"
            f"{{{{behavioral_context}}}}\n\n"
            f"{tone_block}\n\n"
            f"{anti_block}\n\n"
            f"{coercion_block}\n\n"
            f"## 关键要求\n"
            f"- 长度不超过60字\n"
            f"- 温和鼓励，不是命令\n"
            f"- 尊重用户选择\n"
            f"- 如果用户情绪低落，表达理解而非催促\n"
            f"- 如果有行为上下文，自然地融入鼓励语中（不要直接提及数据）\n"
            f"- 如果有 [Memory] 记忆片段，用它决定说话的语气和温度，但不要让它影响情感强度判断\n"
            f"- 行为统计数据（momentum、success_rate）决定情感强度：数据差就温柔一些，数据好就稍微积极一些\n"
            f"- 记忆片段决定叙事基调：有记忆就像老朋友说话，没记忆就像正常关心\n\n"
            f"## 输出要求\n"
            f'返回严格的 JSON 格式:\n'
            f'{{"message": "鼓励语"}}\n'
            f"schema_version=v1"
        )

        return CompiledPrompt(
            name="motivation_message",
            version=self._registry.ai_behavior_kernel.schema_version,
            template=template,
            required_variables=["emotion_analysis", "scenario", "recommendations", "behavioral_context"],
            constraints={
                "max_length": 60,
                "tone": "warm",
            },
            compiled_at=self._now(),
            spec_hash=self._registry.get_spec_hash("ai_behavior_kernel.yaml"),
        )

    # -- Rendering ---------------------------------------------------------

    @staticmethod
    def render(template: CompiledPrompt, **variables: Any) -> str:
        """Render a compiled prompt with runtime variables.

        Uses {{variable_name}} placeholder syntax.
        """
        result = template.template
        for key, value in variables.items():
            placeholder = "{{" + key + "}}"
            if isinstance(value, str):
                replacement = value
            else:
                import json
                replacement = json.dumps(value, ensure_ascii=False, indent=2)
            result = result.replace(placeholder, replacement)
        return result

    # -- Helpers -----------------------------------------------------------

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()
