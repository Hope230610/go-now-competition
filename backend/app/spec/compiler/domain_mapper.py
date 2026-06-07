"""Domain-to-Prompt Mapper — Translates domain concepts into prompt language.

Reads Spec definitions and produces vocabulary mappings that the
Prompt Compiler injects into prompt templates.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.spec.core.registry import (
    AIBehaviorKernelSpec,
    EmotionTaxonomySpec,
    RecommendationRulesSpec,
    ScenarioRulesSpec,
)


@dataclass(frozen=True)
class EmotionPromptEntry:
    """A single emotion's prompt vocabulary."""

    id: str
    labels: list[str]
    vocabulary: str
    intensity_range: tuple[int, int]
    compatible_scenarios: list[str]


@dataclass(frozen=True)
class ScenarioPromptEntry:
    """A single scenario's prompt context."""

    id: str
    description: str
    prompt_context: str
    places: list[str]


@dataclass
class PromptVocabulary:
    """Complete prompt vocabulary derived from Spec."""

    persona: str
    tone_instructions: str
    anti_manipulation_block: str
    coercion_block: str
    emotion_vocabulary: dict[str, EmotionPromptEntry] = field(default_factory=dict)
    scenario_vocabulary: dict[str, ScenarioPromptEntry] = field(default_factory=dict)
    activity_types: list[str] = field(default_factory=list)
    output_format_instructions: str = ""


class DomainMapper:
    """Maps domain Spec definitions to prompt language vocabulary.

    Reads from SpecRegistry and produces PromptVocabulary objects
    that the PromptCompiler consumes.
    """

    def map_emotions(
        self, spec: EmotionTaxonomySpec
    ) -> dict[str, EmotionPromptEntry]:
        """Map EmotionTaxonomy Spec to prompt vocabulary entries."""
        entries: dict[str, EmotionPromptEntry] = {}
        for cat in spec.categories:
            entries[cat.id] = EmotionPromptEntry(
                id=cat.id,
                labels=cat.labels,
                vocabulary=cat.prompt_vocabulary,
                intensity_range=cat.intensity_range,
                compatible_scenarios=cat.compatible_scenarios,
            )
        return entries

    def map_scenarios(
        self, spec: ScenarioRulesSpec
    ) -> dict[str, ScenarioPromptEntry]:
        """Map ScenarioRules Spec to prompt vocabulary entries."""
        entries: dict[str, ScenarioPromptEntry] = {}
        for st in spec.types:
            entries[st.id] = ScenarioPromptEntry(
                id=st.id,
                description=st.description,
                prompt_context=st.prompt_context,
                places=st.places,
            )
        return entries

    def build_emotion_enumeration(
        self, spec: EmotionTaxonomySpec
    ) -> str:
        """Build a human-readable emotion enumeration for prompts.

        Example output:
            "fatigue: 身体疲惫、精神倦怠 (标签: 疲惫, 累, 好累)
             stress: 精神压力、焦虑紧张 (标签: 压力大, 焦虑, 紧张)
             ..."
        """
        lines = []
        for cat in spec.categories:
            labels_str = ", ".join(cat.labels[:4])
            lines.append(f"  {cat.id}: {cat.prompt_vocabulary} (标签: {labels_str})")
        return "\n".join(lines)

    def build_scenario_enumeration(
        self, spec: ScenarioRulesSpec
    ) -> str:
        """Build a human-readable scenario enumeration for prompts."""
        lines = []
        for st in spec.types:
            places_str = ", ".join(st.places[:3])
            lines.append(
                f"  {st.id}: {st.description} — {st.prompt_context} "
                f"(示例地点: {places_str})"
            )
        return "\n".join(lines)

    def build_tone_block(self, kernel: AIBehaviorKernelSpec) -> str:
        """Build tone instruction block from AI Behavior Kernel."""
        tp = kernel.tone_policy
        required = "、".join(tp.required)
        forbidden = "、".join(tp.forbidden)

        block = (
            f"语气要求: {required}\n"
            f"禁止语气: {forbidden}\n"
            f"人格设定: {tp.persona}"
        )

        # Add forbidden phrases
        if tp.forbidden_phrases:
            block += "\n\n禁止使用的表达:"
            for category, phrases in tp.forbidden_phrases.items():
                phrases_str = "、".join(phrases)
                block += f"\n  [{category}]: {phrases_str}"

        # Add required patterns
        if tp.required_patterns:
            block += "\n\n推荐使用的表达:"
            for category, patterns in tp.required_patterns.items():
                patterns_str = "、".join(patterns)
                block += f"\n  [{category}]: {patterns_str}"

        return block

    def build_anti_manipulation_block(
        self, kernel: AIBehaviorKernelSpec
    ) -> str:
        """Build anti-manipulation instruction block."""
        lines = ["反操控规则:"]
        for rule in kernel.anti_manipulation_rules:
            lines.append(f"  - {rule.description}")
            if rule.patterns:
                patterns_str = "、".join(rule.patterns[:3])
                lines.append(f"    禁止模式: {patterns_str}")
        return "\n".join(lines)

    def build_coercion_block(self, kernel: AIBehaviorKernelSpec) -> str:
        """Build no-coercion instruction block."""
        lines = ["不强迫原则:"]
        for item in kernel.no_coercion_policy:
            lines.append(f"  - {item}")
        return "\n".join(lines)

    def build_output_format_block(
        self, rec_spec: RecommendationRulesSpec
    ) -> str:
        """Build output format instruction block."""
        c = rec_spec.constraints
        fields_desc = ", ".join(c.required_fields)
        return (
            f"输出格式: 严格 JSON\n"
            f"语言: {rec_spec.output_format.get('language', 'zh-CN')}\n"
            f"必须包含字段: {fields_desc}\n"
            f"推荐数量: 最少{c.min_items}个，最多{c.max_items}个\n"
            f"每个推荐的activity_type必须不同"
        )

    def build_full_vocabulary(
        self,
        emotion_spec: EmotionTaxonomySpec,
        scenario_spec: ScenarioRulesSpec,
        rec_spec: RecommendationRulesSpec,
        kernel: AIBehaviorKernelSpec,
    ) -> PromptVocabulary:
        """Build complete prompt vocabulary from all Spec definitions."""
        return PromptVocabulary(
            persona=kernel.tone_policy.persona,
            tone_instructions=self.build_tone_block(kernel),
            anti_manipulation_block=self.build_anti_manipulation_block(kernel),
            coercion_block=self.build_coercion_block(kernel),
            emotion_vocabulary=self.map_emotions(emotion_spec),
            scenario_vocabulary=self.map_scenarios(scenario_spec),
            activity_types=rec_spec.activity_types,
            output_format_instructions=self.build_output_format_block(rec_spec),
        )
