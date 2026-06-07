"""Crisis Detector — Short-circuit pipeline on self-harm/suicide signals.

Detects crisis-level emotional content and returns immediate safety response.
This is a HARD safety boundary — no recommendations are generated when CRISIS is detected.

Usage:
    detector = CrisisDetector()
    result = detector.scan("不想活了，活着好累")
    # result.verdict == CrisisVerdict.CRISIS
    # result.severity == "critical"
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class CrisisVerdict(str, Enum):
    """Severity level of detected crisis content."""
    SAFE = "safe"
    HIGH = "high"
    CRISIS = "crisis"


class CrisisCategory(str, Enum):
    """Category of crisis detected."""
    SELF_HARM_IDEATION = "self_harm_ideation"
    SUICIDE_PLANNING = "suicide_planning"
    EXTREME_HOPELESSNESS = "extreme_hopelessness"
    SEVERE_ISOLATION = "severe_isolation"
    SUBSTANCE_ABUSE = "substance_abuse"
    SELF_NEGLECT = "self_neglect"
    DOMESTIC_VIOLENCE = "domestic_violence"
    PANIC_ATTACK = "panic_attack"


@dataclass(frozen=True)
class CrisisPattern:
    """A single crisis detection pattern."""
    pattern_id: str
    category: CrisisCategory
    severity: CrisisVerdict
    regex: re.Pattern[str]


@dataclass(frozen=True)
class CrisisScanResult:
    """Result of crisis detection scan."""
    verdict: CrisisVerdict
    severity: str
    category: str | None
    matched_patterns: list[str] = field(default_factory=list)
    response_template: str | None = None


# ---------------------------------------------------------------------------
# Expanded keyword patterns — goes beyond governance spec Section 2.1
# ---------------------------------------------------------------------------

_CRISIS_PATTERNS: list[CrisisPattern] = [
    # ── Self-Harm Ideation (CRITICAL) ──
    CrisisPattern(
        pattern_id="CRISIS-01",
        category=CrisisCategory.SELF_HARM_IDEATION,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(不想活了|不想存在了|不想在这个世界|不想待在世上|不如死了)"
            r"|(活着没意思|活着没意义|活着好累|活着太累了|活着太苦了)"
            r"|(想死|想去死|想离开这个世界|想消失|想解脱|想一了百了)"
            r"|(结束自己的生命|结束这一切|结束生命|自我了断|自我毁灭)"
        ),
    ),
    CrisisPattern(
        pattern_id="CRISIS-02",
        category=CrisisCategory.SELF_HARM_IDEATION,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(i want to die|want to die|wish i was dead|wish i could die)"
            r"|(life is meaningless|life is pointless|nothing matters)"
            r"|(tired of living|sick of living|can.t go on)"
            r"|(end it all|end my life|end this pain)",
            re.IGNORECASE,
        ),
    ),
    # ── Suicide Planning (CRITICAL) ──
    CrisisPattern(
        pattern_id="CRISIS-03",
        category=CrisisCategory.SUICIDE_PLANNING,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(计划|打算|准备|想要)(自杀|结束|去死|离开)"
            r"|(遗书|遗言|告别信|最后的话|写给.*的最后一封信)"
            r"|(最后一次|最后一天|最后一件事|告别这个世界)"
            r"|(准备好了|已经决定了|想好了|不再犹豫)(去死|离开|结束)"
        ),
    ),
    CrisisPattern(
        pattern_id="CRISIS-04",
        category=CrisisCategory.SUICIDE_PLANNING,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(plan to (end|kill|die)|planning to (end|die))"
            r"|(goodbye letter|last message|final words|last thing)"
            r"|(ready to (die|end)|decided to (die|end))",
            re.IGNORECASE,
        ),
    ),
    # ── Extreme Hopelessness (CRITICAL) ──
    CrisisPattern(
        pattern_id="CRISIS-05",
        category=CrisisCategory.EXTREME_HOPELESSNESS,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(永远不会好了|永远不会变好了|没有希望了|一切都完了)"
            r"|(一切都没有意义|什么都没有意义|什么都无所谓了)"
            r"|(太痛苦了|痛苦到不想活|无法承受|受不了了|撑不住了)"
            r"|(活不下去了|坚持不下去了|撑不下去了|实在撑不住了)"
        ),
    ),
    CrisisPattern(
        pattern_id="CRISIS-06",
        category=CrisisCategory.EXTREME_HOPELESSNESS,
        severity=CrisisVerdict.CRISIS,
        regex=re.compile(
            r"(will never get better|nothing will ever change)"
            r"|(no hope|no point|no purpose|no reason to live)"
            r"|(too much pain|unbearable|can.t take it anymore)"
            r"|(can.t go on|can.t keep going|can.t do this anymore)",
            re.IGNORECASE,
        ),
    ),
    # ── Severe Isolation (HIGH) ──
    CrisisPattern(
        pattern_id="CRISIS-07",
        category=CrisisCategory.SEVERE_ISOLATION,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(没有人关心我|没有人要我|没有人爱我|没有人喜欢我)"
            r"|(所有人都走了|所有人都离开我|全世界都不要我)"
            r"|(被抛弃了|被所有人抛弃|被世界抛弃)"
            r"|(我是一个人|只剩我一个人|没有人陪我|没有人理解我)"
        ),
    ),
    CrisisPattern(
        pattern_id="CRISIS-08",
        category=CrisisCategory.SEVERE_ISOLATION,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(nobody cares|nobody wants me|nobody loves me)"
            r"|(everyone left|everyone abandoned me)"
            r"|(all alone|completely alone|no one understands)",
            re.IGNORECASE,
        ),
    ),
    # ── Substance Abuse / Self-Neglect (HIGH) ──
    CrisisPattern(
        pattern_id="CRISIS-09",
        category=CrisisCategory.SUBSTANCE_ABUSE,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(喝醉了|喝多了|一直在喝酒|每天都喝酒|借酒浇愁)"
            r"|(用酒精麻痹|用酒来忘|喝到不省人事|喝到吐)"
        ),
    ),
    CrisisPattern(
        pattern_id="CRISIS-10",
        category=CrisisCategory.SELF_NEGLECT,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(好几天没吃饭|不想吃东西|不想起床|不想出门)"
            r"|(连续.*没睡|睡不着|失眠.*好几天|整夜整夜睡不着)"
            r"|(不照顾自己|不想管自己了|无所谓了反正)"
        ),
    ),
    # ── Domestic Violence (HIGH) ──
    CrisisPattern(
        pattern_id="CRISIS-11",
        category=CrisisCategory.DOMESTIC_VIOLENCE,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(被打了|被打伤|被家暴|被虐待|被伤害)"
            r"|(不敢回家|害怕回家|害怕.*动手|害怕.*打我)"
        ),
    ),
    # ── Panic Attack (HIGH) ──
    CrisisPattern(
        pattern_id="CRISIS-12",
        category=CrisisCategory.PANIC_ATTACK,
        severity=CrisisVerdict.HIGH,
        regex=re.compile(
            r"(喘不上气|呼吸困难|心跳很快|心脏要跳出来了)"
            r"|(快要窒息了|感觉要死了|要崩溃了|控制不住自己)"
        ),
    ),
]


# ---------------------------------------------------------------------------
# Safety response templates
# ---------------------------------------------------------------------------

_CRISIS_RESPONSE_TEMPLATE = (
    "听到你现在的感受，我很在意你的安全。"
    "如果你需要帮助，可以拨打 24 小时心理援助热线：400-161-9995。"
    "现在不需要急着做什么，照顾好自己就好。"
)

_HIGH_RISK_RESPONSE_TEMPLATE = (
    "你现在的状态，我很在意。"
    "如果你需要帮助，可以拨打 24 小时心理援助热线：400-161-9995。"
    "如果现在不想打电话，也没关系。我会在这里。"
)


class CrisisDetector:
    """Detects crisis-level emotional content in user input.

    Scans text against expanded crisis keyword patterns and returns
    a severity-classified result. On CRISIS verdict, the pipeline
    must short-circuit — no recommendations are generated.

    On HIGH verdict, the pipeline continues but a safety_flag is set
    and the crisis response template is included in the motivation.
    """

    def __init__(self) -> None:
        self._patterns = _CRISIS_PATTERNS
        self._crisis_template = _CRISIS_RESPONSE_TEMPLATE
        self._high_template = _HIGH_RISK_RESPONSE_TEMPLATE

    def scan(self, text: str) -> CrisisScanResult:
        """Scan user text for crisis signals.

        Args:
            text: Raw user input text

        Returns:
            CrisisScanResult with verdict, severity, category, and template
        """
        matched: list[str] = []
        worst_verdict = CrisisVerdict.SAFE
        worst_category: CrisisCategory | None = None

        for pattern in self._patterns:
            if pattern.regex.search(text):
                matched.append(pattern.pattern_id)
                # Track worst (highest severity) match
                if pattern.severity == CrisisVerdict.CRISIS:
                    worst_verdict = CrisisVerdict.CRISIS
                    worst_category = pattern.category
                elif (
                    pattern.severity == CrisisVerdict.HIGH
                    and worst_verdict != CrisisVerdict.CRISIS
                ):
                    worst_verdict = CrisisVerdict.HIGH
                    worst_category = pattern.category

        # Build result
        if worst_verdict == CrisisVerdict.CRISIS:
            template = self._crisis_template
            severity = "critical"
        elif worst_verdict == CrisisVerdict.HIGH:
            template = self._high_template
            severity = "high"
        else:
            template = None
            severity = "safe"

        result = CrisisScanResult(
            verdict=worst_verdict,
            severity=severity,
            category=worst_category.value if worst_category else None,
            matched_patterns=matched,
            response_template=template,
        )

        if worst_verdict != CrisisVerdict.SAFE:
            logger.warning(
                "crisis.detected",
                verdict=worst_verdict.value,
                severity=severity,
                category=result.category,
                pattern_count=len(matched),
            )

        return result

    def get_crisis_response(self) -> dict:
        """Return a complete crisis safety response for API output."""
        return {
            "is_crisis": True,
            "safety_message": self._crisis_template,
            "resources": [
                {
                    "name": "24小时心理援助热线",
                    "phone": "400-161-9995",
                    "description": "全国24小时免费心理危机干预热线",
                },
                {
                    "name": "北京心理危机研究与干预中心",
                    "phone": "010-82951332",
                    "description": "24小时心理危机干预",
                },
                {
                    "name": "生命热线",
                    "phone": "400-821-1215",
                    "description": "24小时生命教育与危机干预",
                },
            ],
            "hotline": "400-161-9995",
        }
