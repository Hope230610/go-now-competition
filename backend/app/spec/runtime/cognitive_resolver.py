"""Cognitive Resolver — 将情绪标签解析为结构化认知属性

认知架构的核心模块，实现了：
emotion → cognitive_state → psychological_need → behavior_tendency → intervention_strategy

全部采用规则驱动，不依赖 LLM。

Architecture:
    SpecRegistry (YAML specs) → CognitiveResolver → CognitiveResolution

Usage:
    resolver = CognitiveResolver(registry)
    resolution = resolver.resolve("fatigue", intensity=7)
    # resolution.cognitive_attributes.energy_level == "low"
    # resolution.psychological_need.primary == "recovery"
    # resolution.intervention_strategy.strategy_id == "low_pressure_activation"
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass

from app.spec.compiler.schema_compiler import (
    CognitiveAttributes,
    CognitiveResolution,
    InterventionStrategy,
    PsychologicalNeed,
    BehaviorTendency,
    RecommendationConstraints,
)
from app.spec.core.registry import SpecRegistry

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Energy Level Ordering (for adjustments)
# ---------------------------------------------------------------------------

ENERGY_ORDERING = ["depleted", "low", "moderate", "high", "vibrant"]
DECISION_ORDERING = ["none", "minimal", "low", "moderate", "high"]
RECOVERY_ORDERING = ["none", "mild", "moderate", "high", "critical"]


def _decrease_level(ordering: list[str], current: str, steps: int = 1) -> str:
    """Decrease a level in the ordering."""
    try:
        idx = ordering.index(current)
        new_idx = max(0, idx - steps)
        return ordering[new_idx]
    except ValueError:
        return current


def _increase_level(ordering: list[str], current: str, steps: int = 1) -> str:
    """Increase a level in the ordering."""
    try:
        idx = ordering.index(current)
        new_idx = min(len(ordering) - 1, idx + steps)
        return ordering[new_idx]
    except ValueError:
        return current


# ---------------------------------------------------------------------------
# Cognitive Resolver
# ---------------------------------------------------------------------------

class CognitiveResolver:
    """情绪认知属性解析器

    从 SpecRegistry 加载认知规格，将情绪标签解析为：
    - 认知属性 (CognitiveAttributes)
    - 心理需求 (PsychologicalNeed)
    - 行为倾向 (BehaviorTendency)
    - 干预策略 (InterventionStrategy)
    - 推荐约束 (RecommendationConstraints)
    """

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._cognitive_profiles: dict[str, dict] = {}
        self._intervention_strategies: list[dict] = []
        self._activity_types: list[dict] = []
        self._load_specs()

    def _load_specs(self) -> None:
        """加载认知规格，优先从 YAML 加载"""
        try:
            # Try loading from primary_emotions.yaml via openspec
            from pathlib import Path
            openspec_dir = Path(__file__).parent.parent.parent.parent / "openspec" / "emotion"
            primary_path = openspec_dir / "primary_emotions.yaml"
            if primary_path.exists():
                import yaml
                raw = yaml.safe_load(primary_path.read_text(encoding="utf-8"))
                self._load_cognitive_profiles_from_spec(raw)
                logger.info("cognitive.resolver.specs_loaded_from_yaml")
                return
        except Exception as e:
            logger.warning("cognitive.resolver.yaml_load_failed", error=str(e))

        self._init_default_profiles()

    def _load_cognitive_profiles_from_spec(self, spec: dict) -> None:
        """从 primary_emotions.yaml 格式加载认知档案"""
        emotions = spec.get("emotions", [])
        for emotion_data in emotions:
            emotion_id = emotion_data.get("id", "")
            profile = emotion_data.get("cognitive_profile", {})
            if emotion_id and profile:
                self._cognitive_profiles[emotion_id] = profile

    def _init_default_profiles(self) -> None:
        """初始化默认认知档案（基于 primary_emotions.yaml）"""
        self._cognitive_profiles = {
            "fatigue": {
                "energy_level": "low",
                "social_tolerance": "minimal",
                "movement_capacity": "mild",
                "stimulation_tolerance": "low",
                "recovery_need": "high",
                "decision_tolerance": "minimal",
                "preferred_environment": ["quiet", "familiar"],
            },
            "stress": {
                "energy_level": "moderate",
                "social_tolerance": "minimal",
                "movement_capacity": "moderate",
                "stimulation_tolerance": "low",
                "recovery_need": "moderate",
                "decision_tolerance": "low",
                "preferred_environment": ["quiet", "structured"],
            },
            "boredom": {
                "energy_level": "moderate",
                "social_tolerance": "moderate",
                "movement_capacity": "active",
                "stimulation_tolerance": "high",
                "recovery_need": "none",
                "decision_tolerance": "high",
                "preferred_environment": ["dynamic", "bright"],
            },
            "sadness": {
                "energy_level": "low",
                "social_tolerance": "minimal",
                "movement_capacity": "mild",
                "stimulation_tolerance": "low",
                "recovery_need": "high",
                "decision_tolerance": "minimal",
                "preferred_environment": ["quiet", "familiar"],
            },
            "excitement": {
                "energy_level": "vibrant",
                "social_tolerance": "high",
                "movement_capacity": "active",
                "stimulation_tolerance": "high",
                "recovery_need": "none",
                "decision_tolerance": "high",
                "preferred_environment": ["dynamic", "bright", "social"],
            },
            "loneliness": {
                "energy_level": "moderate",
                "social_tolerance": "craving",
                "movement_capacity": "moderate",
                "stimulation_tolerance": "moderate",
                "recovery_need": "none",
                "decision_tolerance": "moderate",
                "preferred_environment": ["social", "familiar"],
            },
            "restlessness": {
                "energy_level": "high",
                "social_tolerance": "moderate",
                "movement_capacity": "active",
                "stimulation_tolerance": "high",
                "recovery_need": "none",
                "decision_tolerance": "moderate",
                "preferred_environment": ["dynamic", "free"],
            },
        }

    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def resolve(
        self,
        primary_emotion: str,
        intensity: int,
        secondary_emotion: str | None = None,
    ) -> CognitiveResolution:
        """解析情绪 → 完整认知状态

        Args:
            primary_emotion: 主要情绪 ID
            intensity: 强度 1-10
            secondary_emotion: 次要情绪 ID (可选)

        Returns:
            CognitiveResolution: 完整认知解析结果
        """
        logger.info(
            "cognitive.resolution.start",
            emotion=primary_emotion,
            intensity=intensity,
            secondary=secondary_emotion,
        )

        # 1. 获取情绪的认知档案
        cognitive_attrs = self._resolve_cognitive_attributes(
            primary_emotion, intensity
        )

        # 2. 推断心理需求
        psych_need = self._infer_psychological_need(
            cognitive_attrs, intensity
        )

        # 3. 确定行为倾向
        behavior = self._determine_behavior_tendency(
            cognitive_attrs, intensity
        )

        # 4. 选择干预策略
        intervention = self._select_intervention_strategy(
            cognitive_attrs, psych_need, behavior, intensity
        )

        # 5. 生成推荐约束
        constraints = self._generate_recommendation_constraints(
            cognitive_attrs, intervention, intensity
        )

        resolution = CognitiveResolution(
            cognitive_attributes=cognitive_attrs,
            psychological_need=psych_need,
            behavior_tendency=behavior,
            intervention_strategy=intervention,
            recommendation_constraints=constraints,
        )

        logger.info(
            "cognitive.resolution.complete",
            energy=cognitive_attrs.energy_level,
            recovery=cognitive_attrs.recovery_need,
            need=psych_need.primary,
            strategy=intervention.strategy_id,
        )

        return resolution

    # -----------------------------------------------------------------------
    # Internal: Cognitive Attributes Resolution
    # -----------------------------------------------------------------------

    def _resolve_cognitive_attributes(
        self, emotion: str, intensity: int
    ) -> CognitiveAttributes:
        """从认知档案获取属性，并应用强度调整"""
        # 获取基础档案
        base_profile = self._cognitive_profiles.get(emotion, {})
        if not base_profile:
            logger.warning("cognitive.profile.not_found", emotion=emotion)
            # 默认中等状态
            base_profile = {
                "energy_level": "moderate",
                "social_tolerance": "moderate",
                "movement_capacity": "moderate",
                "stimulation_tolerance": "moderate",
                "recovery_need": "none",
                "decision_tolerance": "moderate",
                "preferred_environment": ["quiet", "familiar"],
            }

        # 复制并应用强度调整
        attrs = CognitiveAttributes(
            energy_level=base_profile["energy_level"],
            social_tolerance=base_profile["social_tolerance"],
            movement_capacity=base_profile["movement_capacity"],
            stimulation_tolerance=base_profile["stimulation_tolerance"],
            recovery_need=base_profile["recovery_need"],
            decision_tolerance=base_profile["decision_tolerance"],
            preferred_environment=list(base_profile["preferred_environment"]),
        )

        # 应用强度调整规则
        if intensity >= 8:
            attrs.energy_level = _decrease_level(ENERGY_ORDERING, attrs.energy_level)
            attrs.decision_tolerance = _decrease_level(DECISION_ORDERING, attrs.decision_tolerance)
            attrs.recovery_need = _increase_level(RECOVERY_ORDERING, attrs.recovery_need)
        elif intensity <= 3:
            attrs.energy_level = _increase_level(ENERGY_ORDERING, attrs.energy_level)
            attrs.recovery_need = _decrease_level(RECOVERY_ORDERING, attrs.recovery_need)

        return attrs

    # -----------------------------------------------------------------------
    # Internal: Psychological Need Inference
    # -----------------------------------------------------------------------

    def _infer_psychological_need(
        self, cognitive: CognitiveAttributes, intensity: int
    ) -> PsychologicalNeed:
        """推断心理需求"""
        needs: list[tuple[str, str]] = []

        # 恢复需求
        if cognitive.recovery_need in ["high", "critical"]:
            needs.append(("recovery", "energy recovery needed"))

        # 连接需求
        if cognitive.social_tolerance in ["high", "craving"]:
            needs.append(("connection", "social connection desired"))

        # 探索需求
        if (cognitive.stimulation_tolerance == "high" and
            cognitive.energy_level in ["moderate", "high", "vibrant"]):
            needs.append(("exploration", "novelty seeking"))

        # 舒适需求
        if intensity >= 7 and cognitive.energy_level in ["depleted", "low"]:
            needs.append(("comfort", "emotional comfort needed"))

        # 默认行动需求
        if not needs:
            needs.append(("action", "general activity"))

        primary = needs[0]
        secondary = needs[1][0] if len(needs) > 1 else None

        return PsychologicalNeed(
            primary=primary[0],
            secondary=secondary,
            reasoning=primary[1],
        )

    # -----------------------------------------------------------------------
    # Internal: Behavior Tendency Determination
    # -----------------------------------------------------------------------

    def _determine_behavior_tendency(
        self, cognitive: CognitiveAttributes, intensity: int
    ) -> BehaviorTendency:
        """确定行为倾向"""
        if cognitive.energy_level in ["depleted", "low"]:
            return BehaviorTendency(
                type="withdrawal",
                reasoning="low energy favors withdrawal"
            )
        elif cognitive.stimulation_tolerance == "high":
            return BehaviorTendency(
                type="seeking",
                reasoning="high stimulation tolerance favors exploration"
            )
        elif cognitive.social_tolerance in ["high", "craving"]:
            return BehaviorTendency(
                type="approach",
                reasoning="social craving favors approach behavior"
            )
        elif cognitive.energy_level in ["high", "vibrant"]:
            return BehaviorTendency(
                type="approach",
                reasoning="high energy favors approach behavior"
            )
        else:
            return BehaviorTendency(
                type="passive",
                reasoning="moderate state, neutral tendency"
            )

    # -----------------------------------------------------------------------
    # Internal: Intervention Strategy Selection
    # -----------------------------------------------------------------------

    def _select_intervention_strategy(
        self,
        cognitive: CognitiveAttributes,
        psych_need: PsychologicalNeed,
        behavior: BehaviorTendency,
        intensity: int,
    ) -> InterventionStrategy:
        """选择干预策略"""
        # 优先级：恢复需求 > 连接需求 > 探索需求 > 默认

        if psych_need.primary == "recovery":
            return InterventionStrategy(
                strategy_id="low_pressure_activation",
                description="低压力激活策略",
                behavior_goal="最小行动启动",
                constraints={
                    "max_duration_minutes": 60,
                    "max_decision_points": 1,
                    "requires_external_motivation": False,
                    "allowed_scene_types": ["rest", "cafe", "nature"],
                    "forbidden_scene_types": ["exercise", "adventure", "social"],
                },
            )
        elif psych_need.primary == "connection":
            return InterventionStrategy(
                strategy_id="social_connection",
                description="社交连接策略",
                behavior_goal="人际连接",
                constraints={
                    "max_duration_minutes": 120,
                    "max_decision_points": 2,
                    "social_interaction_level": "high",
                    "allowed_scene_types": ["social", "cafe", "comfort"],
                    "forbidden_scene_types": [],
                },
            )
        elif psych_need.primary == "exploration":
            return InterventionStrategy(
                strategy_id="exploration_push",
                description="探索推动策略",
                behavior_goal="新鲜体验",
                constraints={
                    "max_duration_minutes": 180,
                    "max_decision_points": 3,
                    "allows_adventure": True,
                    "allows_high_stimulation": True,
                    "allowed_scene_types": ["adventure", "social", "exercise", "creative", "nature"],
                    "forbidden_scene_types": [],
                },
            )
        elif psych_need.primary == "comfort":
            return InterventionStrategy(
                strategy_id="gentle_accompaniment",
                description="温和陪伴策略",
                behavior_goal="舒适陪伴",
                constraints={
                    "max_duration_minutes": 90,
                    "max_decision_points": 2,
                    "social_interaction_level": "low",
                    "allowed_scene_types": ["cafe", "rest", "nature", "comfort"],
                    "forbidden_scene_types": ["exercise", "adventure"],
                },
            )
        else:
            return InterventionStrategy(
                strategy_id="default_accompaniment",
                description="默认陪伴策略",
                behavior_goal="温和陪伴",
                constraints={
                    "max_duration_minutes": 120,
                    "max_decision_points": 2,
                    "allowed_scene_types": ["rest", "cafe", "nature", "comfort", "creative"],
                    "forbidden_scene_types": [],
                },
            )

    # -----------------------------------------------------------------------
    # Internal: Recommendation Constraints Generation
    # -----------------------------------------------------------------------

    def _generate_recommendation_constraints(
        self,
        cognitive: CognitiveAttributes,
        intervention: InterventionStrategy,
        intensity: int,
    ) -> RecommendationConstraints:
        """从认知状态 + 干预策略生成推荐约束"""
        # 时长约束
        max_duration = intervention.constraints.get("max_duration_minutes", 120)
        if cognitive.energy_level in ["depleted", "low"]:
            max_duration = min(max_duration, 45)

        # 决策点约束
        max_decision = intervention.constraints.get("max_decision_points", 3)
        if cognitive.decision_tolerance in ["none", "minimal"]:
            max_decision = 1

        # 社交约束
        social_level = intervention.constraints.get(
            "social_interaction_level", "moderate"
        )
        if cognitive.social_tolerance == "none":
            social_level = "none"
        elif cognitive.social_tolerance == "minimal":
            social_level = "minimal"

        # 活动类型
        allowed = intervention.constraints.get(
            "allowed_scene_types",
            ["rest", "cafe", "nature", "comfort", "creative"]
        )
        forbidden = intervention.constraints.get("forbidden_scene_types", [])

        # 刺激约束
        max_stim = cognitive.stimulation_tolerance

        return RecommendationConstraints(
            max_duration_minutes=max_duration,
            max_decision_points=max_decision,
            max_social_interaction=social_level,
            allowed_activity_types=allowed,
            forbidden_activity_types=forbidden,
            max_stimulation=max_stim,
        )