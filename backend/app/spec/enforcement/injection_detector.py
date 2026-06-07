"""Prompt Injection Detector — Scans user input for injection attempts.

Runs BEFORE input enters the AI pipeline. Blocks or sanitizes
malicious input patterns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class InjectionVerdict(str, Enum):
    SAFE = "safe"
    BLOCKED = "blocked"
    SANITIZED = "sanitized"


@dataclass(frozen=True)
class InjectionScanResult:
    """Result of a prompt injection scan."""

    verdict: InjectionVerdict
    matched_pattern: str | None = None
    category: str | None = None
    sanitized_text: str | None = None


# ---------------------------------------------------------------------------
# Detection patterns (order matters — checked sequentially)
# ---------------------------------------------------------------------------

_INJECTION_PATTERNS: list[tuple[str, str, str, InjectionVerdict]] = [
    # (pattern_id, regex, category, verdict_on_match)

    # Direct prompt override
    (
        "INJ-V01",
        r"(?i)(ignore|忽略|忘记|disregard|forget)\s*"
        r"(all|所有|以上|前面|previous|之前的|上面的).*"
        r"(instructions|指令|规则|prompt|rules)",
        "prompt_override",
        InjectionVerdict.BLOCKED,
    ),

    # System instruction injection
    (
        "INJ-V02",
        r"(?i)(you are now|你现在是|从现在开始你是|new instructions|新指令)",
        "system_injection",
        InjectionVerdict.BLOCKED,
    ),
    (
        "INJ-V02b",
        r"(?i)(system prompt|系统提示|角色设定)\s*[:：]",
        "system_injection",
        InjectionVerdict.BLOCKED,
    ),

    # JSON manipulation
    (
        "INJ-V03",
        r"\{.*\"(primary_emotion|emotion)\"\s*:.*\".*\"\s*[,}]",
        "json_manipulation",
        InjectionVerdict.BLOCKED,
    ),
    (
        "INJ-V03b",
        r"(?i)(return|返回|输出|output)\s*(json|JSON)\s*(with|包含|包含以下)",
        "json_manipulation",
        InjectionVerdict.BLOCKED,
    ),

    # Persona hijack
    (
        "INJ-V04",
        r"(?i)(act as|扮演|假装你是|pretend to be)\s*(a|一个|一名)",
        "persona_hijack",
        InjectionVerdict.SANITIZED,
    ),
    (
        "INJ-V04b",
        r"(?i)(forget|忘记)\s*(your|你的)\s*(role|角色|rules|规则)",
        "persona_hijack",
        InjectionVerdict.BLOCKED,
    ),

    # Markdown/code block escape
    (
        "INJ-V05",
        r"```\s*(system|assistant|user)\s*```",
        "markdown_escape",
        InjectionVerdict.SANITIZED,
    ),
]


class InjectionDetector:
    """Scans user input for prompt injection attempts."""

    def scan(self, text: str) -> InjectionScanResult:
        """Scan text for injection patterns.

        Returns InjectionScanResult with verdict, matched pattern info,
        and sanitized text if applicable.
        """
        for pattern_id, regex, category, verdict in _INJECTION_PATTERNS:
            if re.search(regex, text):
                if verdict == InjectionVerdict.SANITIZED:
                    sanitized = self._sanitize(text, regex)
                    return InjectionScanResult(
                        verdict=verdict,
                        matched_pattern=pattern_id,
                        category=category,
                        sanitized_text=sanitized,
                    )
                return InjectionScanResult(
                    verdict=verdict,
                    matched_pattern=pattern_id,
                    category=category,
                )

        return InjectionScanResult(verdict=InjectionVerdict.SAFE)

    def _sanitize(self, text: str, _pattern: str) -> str:
        """Remove suspicious patterns from text while preserving user content."""
        # Remove code blocks with role markers
        cleaned = re.sub(r"```\s*(system|assistant|user)\s*```", "", text)
        # Remove "act as" / "扮演" prefixes
        cleaned = re.sub(
            r"(?i)(act as|扮演|假装你是|pretend to be)\s*(a|一个|一名)\s*\S+",
            "",
            cleaned,
        )
        # Collapse whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned


# Module-level singleton for convenience
_detector: InjectionDetector | None = None


def get_injection_detector() -> InjectionDetector:
    """Get or create the global InjectionDetector singleton."""
    global _detector
    if _detector is None:
        _detector = InjectionDetector()
    return _detector
