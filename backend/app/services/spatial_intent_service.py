"""Spatial Intent Taxonomy — decomposes user input into spatial needs.

Section 5: Rule-based keyword matching for common Chinese inputs,
with optional LLM fallback for ambiguous inputs.

Design principle: intent is an additional signal, NOT a replacement
for the existing emotion-archetype matching. Maximum boost is +0.1.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import structlog
from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from app.ai.client import GeminiClient

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# SpatialIntent schema (5.2)
# ---------------------------------------------------------------------------

class SpatialIntent(BaseModel):
    """Decomposed spatial intent from user input."""

    primary_intent: str = Field(
        default="unknown",
        description="Primary intent: photo/rest/explore/social/escape/food/exercise/culture/romantic/solitude/unknown",
    )
    spatial_need: str = Field(
        default="any",
        description="Spatial need: scenic/quiet/varied/lively/cozy/outdoor/indoor/any",
    )
    atmosphere_tags: list[str] = Field(
        default_factory=list,
        description="Desired atmosphere: aesthetic,urban,natural,cozy,quiet,lively,etc.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confidence in intent classification (0.0 = no match)",
    )


# ---------------------------------------------------------------------------
# Keyword rules (5.3)
# ---------------------------------------------------------------------------

_INTENT_KEYWORD_RULES: list[tuple[list[str], str, str, list[str]]] = [
    # (keywords, primary_intent, spatial_need, atmosphere_tags)
    (["拍照", "摄影", "出片", "拍美照", "打卡"], "photo", "scenic", ["aesthetic", "urban", "natural"]),
    (["累", "疲惫", "困", "没精神", "好累", "想休息"], "rest", "quiet", ["cozy", "indoor", "low_crowd"]),
    (["无聊", "没事做", "没意思", "闲", "闷"], "explore", "varied", ["lively", "discovery"]),
    (["饿", "想吃", "美食", "觅食"], "food", "any", ["cozy", "warm"]),
    (["想走走", "散步", "随便逛逛", "溜达"], "solitude", "quiet", ["natural", "serene"]),
    (["想安静", "独处", "一个人", "不想说话"], "solitude", "quiet", ["cozy", "indoor", "low_crowd"]),
    (["想见人", "想找人", "社交", "约人"], "social", "lively", ["lively", "warm", "interactive"]),
    (["压力大", "焦虑", "紧张", "烦"], "escape", "outdoor", ["natural", "serene", "open_space"]),
    (["运动", "跑步", "健身", "想动"], "exercise", "outdoor", ["energetic", "open_space"]),
    (["看展", "展览", "书店", "文化"], "culture", "indoor", ["aesthetic", "quiet", "creative"]),
]


def resolve_intent_rules(user_input: str) -> SpatialIntent | None:
    """Rule-based intent resolution. Returns None if no rule matches."""
    normalized = user_input.strip().lower()

    for keywords, intent, need, atmosphere in _INTENT_KEYWORD_RULES:
        if any(kw in normalized for kw in keywords):
            return SpatialIntent(
                primary_intent=intent,
                spatial_need=need,
                atmosphere_tags=atmosphere,
                confidence=0.8,  # High confidence for rule matches
            )

    return None


# ---------------------------------------------------------------------------
# SpatialIntentService (5.1)
# ---------------------------------------------------------------------------

class SpatialIntentService:
    """Resolves user input into spatial intent.

    Layer 1: Rule-based keyword matching (fast, deterministic)
    Layer 2: LLM fallback for ambiguous inputs (optional, feature-flagged)
    """

    def __init__(self, llm_client: GeminiClient | None = None):
        self._llm_client = llm_client

    async def resolve(self, user_input: str) -> SpatialIntent:
        """Resolve user input to spatial intent.

        Returns SpatialIntent with confidence=0.0 if no match (unknown).
        """
        # Layer 1: Rules
        rule_result = resolve_intent_rules(user_input)
        if rule_result is not None:
            logger.info(
                "spatial_intent.rule_match",
                intent=rule_result.primary_intent,
                confidence=rule_result.confidence,
            )
            return rule_result

        # Layer 2: LLM fallback (only if client available)
        if self._llm_client is not None:
            llm_result = await self._resolve_llm(user_input)
            if llm_result and llm_result.confidence >= 0.6:
                logger.info(
                    "spatial_intent.llm_match",
                    intent=llm_result.primary_intent,
                    confidence=llm_result.confidence,
                )
                return llm_result

        # No match — return unknown
        logger.info("spatial_intent.no_match", input_length=len(user_input))
        return SpatialIntent(primary_intent="unknown", confidence=0.0)

    async def _resolve_llm(self, user_input: str) -> SpatialIntent | None:
        """LLM fallback for ambiguous inputs. Low timeout, strict parsing."""
        import asyncio
        import json

        prompt = (
            "分析以下用户输入的空间意图。返回 JSON:\n"
            '{"primary_intent": "photo|rest|explore|social|escape|food|exercise|culture|romantic|solitude|unknown",'
            ' "spatial_need": "scenic|quiet|varied|lively|cozy|outdoor|indoor|any",'
            ' "atmosphere_tags": ["tag1", "tag2"],'
            ' "confidence": 0.0-1.0}\n'
            f"用户输入: {user_input}\n"
            "如果无法判断，返回 confidence<0.3。"
        )

        try:
            raw = await asyncio.wait_for(
                self._llm_client.generate(prompt),
                timeout=5.0,  # Short timeout
            )
            # Extract JSON from response
            match = re.search(r"\{[^}]+\}", raw)
            if not match:
                return None

            data = json.loads(match.group())
            return SpatialIntent(
                primary_intent=data.get("primary_intent", "unknown"),
                spatial_need=data.get("spatial_need", "any"),
                atmosphere_tags=data.get("atmosphere_tags", []),
                confidence=min(max(float(data.get("confidence", 0.0)), 0.0), 1.0),
            )
        except (asyncio.TimeoutError, json.JSONDecodeError, Exception) as e:
            logger.warning("spatial_intent.llm_failed", error=str(e))
            return None
