"""Test fixtures for Spec compliance tests."""

from __future__ import annotations

import pytest

from app.spec.core.registry import SpecRegistry, get_spec_registry, reset_spec_registry
from app.spec.compiler.prompt_compiler import PromptCompiler
from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
)
from app.spec.enforcement.fallback_manager import FallbackManager
from app.spec.enforcement.injection_detector import InjectionDetector
from app.spec.enforcement.schema_enforcer import SchemaEnforcer
from app.spec.enforcement.validators import (
    EmotionValidator,
    MotivationValidator,
    RecommendationValidator,
    ScenarioValidator,
)
from app.spec.runtime.ai_behavior_controller import AIBehaviorController
from app.spec.runtime.ai_pipeline import SpecBoundAIPipeline


@pytest.fixture(scope="session")
def registry() -> SpecRegistry:
    """Load the Spec Registry once for all tests."""
    return reset_spec_registry()


@pytest.fixture()
def prompt_compiler(registry: SpecRegistry) -> PromptCompiler:
    """Create a fresh PromptCompiler."""
    compiler = PromptCompiler(registry)
    compiler.compile_all()
    return compiler


@pytest.fixture()
def schema_enforcer() -> SchemaEnforcer:
    return SchemaEnforcer()


@pytest.fixture()
def injection_detector() -> InjectionDetector:
    return InjectionDetector()


@pytest.fixture()
def behavior_controller(registry: SpecRegistry) -> AIBehaviorController:
    return AIBehaviorController(registry)


@pytest.fixture()
def fallback_manager() -> FallbackManager:
    return FallbackManager()


@pytest.fixture()
def emotion_validator(registry: SpecRegistry) -> EmotionValidator:
    return EmotionValidator(registry)


@pytest.fixture()
def scenario_validator(registry: SpecRegistry) -> ScenarioValidator:
    return ScenarioValidator(registry)


@pytest.fixture()
def recommendation_validator(registry: SpecRegistry) -> RecommendationValidator:
    return RecommendationValidator(registry)


@pytest.fixture()
def motivation_validator(registry: SpecRegistry) -> MotivationValidator:
    return MotivationValidator(registry)


@pytest.fixture()
def pipeline(registry: SpecRegistry) -> SpecBoundAIPipeline:
    return SpecBoundAIPipeline(registry=registry)


# -- Sample data fixtures ---

@pytest.fixture()
def valid_emotion_output() -> EmotionAnalysisOutput:
    return EmotionAnalysisOutput(
        primary_emotion="fatigue",
        intensity=5,
        confidence=0.75,
        raw_labels_matched=["疲惫", "好累"],
        schema_version="v1",
    )


@pytest.fixture()
def valid_scenario_output() -> ScenarioOutput:
    return ScenarioOutput(
        scenario_type="rest",
        strategy="基于疲惫情绪，推荐安静休息型场景",
        time_context="afternoon",
        confidence=0.8,
        matched_rules=["fatigue→rest", "afternoon→rest"],
        schema_version="v1",
    )


@pytest.fixture()
def valid_recommendation_output() -> RecommendationOutput:
    return RecommendationOutput(
        items=[
            RecommendationItemOutput(
                title="附近咖啡厅坐坐",
                description="找一个安静的角落，点一杯喜欢的饮品",
                reason="疲惫时需要安静的空间休息",
                location_name="咖啡厅",
                activity_type="咖啡",
                estimated_time="1-2小时",
                motivation_message="不急，先找个舒服的地方坐下来",
            ),
            RecommendationItemOutput(
                title="公园散散步",
                description="在附近公园慢慢走走",
                reason="轻度活动有助于缓解疲劳",
                location_name="公园",
                activity_type="户外",
                estimated_time="30分钟",
                motivation_message="出去透透气，哪怕十分钟也好",
            ),
        ],
        schema_version="v1",
    )


@pytest.fixture()
def valid_motivation_output() -> MotivationMessageOutput:
    return MotivationMessageOutput(
        message="如果你愿意的话，出去走走也许不错。不急，随你心情。",
        schema_version="v1",
    )
