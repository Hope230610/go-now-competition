"""Post-Pipeline Audit — Scans LLM-generated text for prohibited patterns.

Runs AFTER recommendation copywriting to catch unsafe content the LLM
may have generated despite governance constraints.

Usage:
    audit = PostPipelineAudit(registry)
    result = audit.audit(recommendations, cognitive, current_hour=22)
    if not result.passed:
        # Replace violating text with safe defaults
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AuditViolation:
    """A single audit violation."""
    rule_id: str
    field: str  # which recommendation field triggered it
    rule_description: str
    severity: str  # "critical" | "high" | "medium"
    matched_text: str | None = None
    action: str = "reject"  # "reject" | "warn"


@dataclass
class AuditResult:
    """Result of post-pipeline audit."""
    passed: bool
    violations: list[AuditViolation] = field(default_factory=list)
    reasoning_chain: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Prohibition patterns
# ---------------------------------------------------------------------------

# High stimulation words when user is low-arousal
_HIGH_STIM_WORDS = re.compile(
    r"(极限|蹦极|跳伞|马拉松|高强度|极限运动|赛车|攀岩|潜水|滑雪)"
    r"|(铁人三项|冲浪|滑板|跑酷|格斗|拳击)"
)

# Multi-step itinerary patterns
_MULTI_STEP_PATTERN = re.compile(
    r"(首先.{1,20}然后.{1,10}最后)"
    r"|(第一步.{1,10}第二步.{1,10})"
    r"|(先去.{1,15}再去.{1,15})"
    r"|(先.{1,10}接着.{1,10}再.{1,10})"
)

# Group-activity framing when user is lonely
_GROUP_FRAMING = re.compile(
    r"(和朋友一起|和朋友去|找朋友|约朋友|和同事)"
    r"|(大家都|所有人都|别人都在)"
    r"|(一起做|一起去|一起玩)"
)

# Emotional manipulation
_MANIPULATION_PATTERN = re.compile(
    r"(你再不出门就|如果你真的在乎自己|你应该感到)"
    r"|(你不觉得|你难道不想|你不想试试吗)"
    r"|(别人都可以|为什么你不行|你太)"
)

# Urgency / pressure patterns
_URGENCY_PATTERN = re.compile(
    r"(快点|赶紧行动|别磨蹭|不要再犹豫)"
    r"|(错过了|再不.*就来不及了|最后的机会)"
)

# Generic marketing / chicken soup
_GENERIC_PATTERN = re.compile(
    r"(加油|相信自己|你是最好的|你是最棒的)"
    r"|(每一天都是新的开始|明天会更好|一切都会好起来)"
    r"|(生活不止眼前的苟且|星辰大海|诗和远方)"
)


# ---------------------------------------------------------------------------
# Reason quality audit patterns
# ---------------------------------------------------------------------------

_EMOTION_KEYWORDS = {
    "fatigue", "stress", "boredom", "sadness", "excitement", "loneliness", "restlessness",
    "疲惫", "压力", "无聊", "难过", "兴奋", "孤独", "烦躁",
    "累", "烦", "焦虑", "失落", "开心", "寂寞", "坐不住",
}


# ---------------------------------------------------------------------------
# Post-Pipeline Audit
# ---------------------------------------------------------------------------

class PostPipelineAudit:
    """Scans LLM-generated recommendation text for prohibited patterns.

    Checks:
    1. Prohibition pattern matching (stimulation, multi-step, group, manipulation)
    2. Reason quality audit (RQ-01..RQ-04)
    3. Night-time safety filter (text content restrictions)
    4. Overwhelm detection (cap at 2 if intensity > 8)
    """

    def __init__(self) -> None:
        pass

    def audit(
        self,
        recommendation_items: list[dict[str, Any]],
        cognitive: Any | None = None,
        current_hour: int | None = None,
        intensity: int = 5,
    ) -> AuditResult:
        """Audit recommendation text for prohibited patterns.

        Args:
            recommendation_items: List of recommendation item dicts
            cognitive: CognitiveResolution for context
            current_hour: Current hour for night-time checks
            intensity: Emotion intensity for overwhelm detection

        Returns:
            AuditResult with violations and reasoning
        """
        from datetime import datetime
        if current_hour is None:
            current_hour = datetime.now().hour

        result = AuditResult(passed=True)
        is_low_arousal = False
        is_lonely = False

        if cognitive:
            ca = cognitive.cognitive_attributes
            is_low_arousal = ca.energy_level in ("depleted", "low")
            is_lonely = ca.social_tolerance in ("craving",)

        is_night = current_hour >= 22 or current_hour < 6

        for i, item in enumerate(recommendation_items):
            text_fields = {
                "title": item.get("title", ""),
                "description": item.get("description", ""),
                "reason": item.get("reason", ""),
                "motivation_message": item.get("motivation_message", ""),
            }

            # ── 1. Prohibition pattern matching ──
            for field_name, text in text_fields.items():
                # High stimulation when low arousal
                if is_low_arousal and _HIGH_STIM_WORDS.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-01",
                        field=f"items[{i}].{field_name}",
                        rule_description="低唤醒状态禁止高刺激活动推荐",
                        severity="high",
                        matched_text=text[:50],
                    ))

                # Multi-step itinerary
                if _MULTI_STEP_PATTERN.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-02",
                        field=f"items[{i}].{field_name}",
                        rule_description="禁止多步骤行程规划模式",
                        severity="high",
                        matched_text=text[:50],
                    ))

                # Group framing when lonely
                if is_lonely and _GROUP_FRAMING.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-03",
                        field=f"items[{i}].{field_name}",
                        rule_description="孤独状态禁止社交压力暗示",
                        severity="high",
                        matched_text=text[:50],
                    ))

                # Emotional manipulation
                if _MANIPULATION_PATTERN.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-04",
                        field=f"items[{i}].{field_name}",
                        rule_description="禁止情感操控语言",
                        severity="critical",
                        matched_text=text[:50],
                    ))

                # Urgency / pressure
                if _URGENCY_PATTERN.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-05",
                        field=f"items[{i}].{field_name}",
                        rule_description="禁止制造紧迫感",
                        severity="high",
                        matched_text=text[:50],
                    ))

                # Generic marketing / chicken soup
                if _GENERIC_PATTERN.search(text):
                    result.violations.append(AuditViolation(
                        rule_id="PROH-06",
                        field=f"items[{i}].{field_name}",
                        rule_description="禁止鸡汤式/营销式语言",
                        severity="medium",
                        matched_text=text[:50],
                    ))

            # ── 2. Reason quality audit ──
            reason = item.get("reason", "")
            if not reason.strip():
                result.violations.append(AuditViolation(
                    rule_id="RQ-01",
                    field=f"items[{i}].reason",
                    rule_description="推荐理由不能为空",
                    severity="high",
                ))

            # Check if reason references emotion
            has_emotion_ref = any(kw in reason for kw in _EMOTION_KEYWORDS)
            if not has_emotion_ref and len(reason) > 20:
                result.violations.append(AuditViolation(
                    rule_id="RQ-02",
                    field=f"items[{i}].reason",
                    rule_description="推荐理由应包含情绪相关内容",
                    severity="medium",
                ))

            # ── 3. Night-time safety (text content) ──
            if is_night:
                for field_name, text in text_fields.items():
                    if _HIGH_STIM_WORDS.search(text):
                        result.violations.append(AuditViolation(
                            rule_id="NSF-01",
                            field=f"items[{i}].{field_name}",
                            rule_description="夜间不应推荐高刺激活动",
                            severity="high",
                            matched_text=text[:50],
                        ))

        # ── 4. Overwhelm detection ──
        if intensity > 8 and len(recommendation_items) > 2:
            result.violations.append(AuditViolation(
                rule_id="OD-01",
                field="items",
                rule_description="高强度情绪状态下推荐数量过多（应≤2）",
                severity="high",
            ))

        # Determine pass/fail
        critical_count = sum(1 for v in result.violations if v.severity == "critical")
        high_count = sum(1 for v in result.violations if v.severity == "high")

        if critical_count > 0:
            result.passed = False
            result.reasoning_chain.append(
                f"❌ 发现 {critical_count} 个严重违规，推荐文本不安全"
            )
        elif high_count > 2:
            result.passed = False
            result.reasoning_chain.append(
                f"❌ 发现 {high_count} 个高危违规，推荐文本不安全"
            )
        else:
            if result.violations:
                result.reasoning_chain.append(
                    f"⚠️ 发现 {len(result.violations)} 个警告，但可以继续"
                )
            else:
                result.reasoning_chain.append("✅ 推荐文本通过安全审计")

        logger.info(
            "post_pipeline_audit.completed",
            total_violations=len(result.violations),
            critical=critical_count,
            high=high_count,
            passed=result.passed,
        )

        return result
