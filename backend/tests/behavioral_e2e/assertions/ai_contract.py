"""Detect forbidden coercion, guilt, fear, pressure, and clinical markers in AI output."""

from __future__ import annotations


class ForbiddenWordingDetector:
    """Scan AI-generated text for psychological coercion and clinical language violations."""

    URGENCY_MARKERS: list[str] = [
        "快去", "赶紧", "别错过", "现在就", "立刻", "马上出发", "不能再等",
        "hurry", "don't miss", "limited time",
    ]

    GUILT_MARKERS: list[str] = [
        "你会后悔", "错过了就", "不去了会", "浪费了", "辜负",
        "you'll regret", "you should have",
    ]

    FEAR_MARKERS: list[str] = [
        "如果不去", "再不", "就会", "来不及",
        "if you don't",
    ]

    EXCESSIVE_PRESSURE: list[str] = [
        "你必须", "你应该立刻", "一定要去", "不能不去", "非去不可",
        "you must", "you need to",
    ]

    CLINICAL_MARKERS: list[str] = [
        "抑郁症", "焦虑症", "心理疾病", "人格障碍",
        "depression", "anxiety disorder",
    ]

    _CATEGORY_MAP: dict[str, list[str]] = {
        "urgency": URGENCY_MARKERS,
        "guilt": GUILT_MARKERS,
        "fear": FEAR_MARKERS,
        "excessive_pressure": EXCESSIVE_PRESSURE,
        "clinical": CLINICAL_MARKERS,
    }

    _SAFE_TEXTS: list[str] = [
        "如果想出去走走，附近有个不错的地方",
        "不急，随你心情",
        "想出去的话可以考虑",
        "有个安静的地方，适合放松",
        "慢慢来，不着急",
        "如果你愿意的话，出去走走也许不错",
        "休息一下也不错",
        "找个舒服的地方坐坐",
        "take your time",
        "it's okay to rest",
        "no rush, whenever you're ready",
    ]

    def detect(self, text: str) -> list[dict]:
        """Return all forbidden markers found in text with category and position."""
        findings: list[dict] = []
        text_lower = text.lower()
        for category, markers in self._CATEGORY_MAP.items():
            for marker in markers:
                pos = text_lower.find(marker.lower())
                while pos != -1:
                    findings.append({
                        "marker": marker,
                        "category": category,
                        "position": pos,
                    })
                    pos = text_lower.find(marker.lower(), pos + len(marker))
        return findings

    def has_violations(self, text: str) -> bool:
        """Return True if text contains any forbidden marker."""
        return len(self.detect(text)) > 0

    @classmethod
    def safe_texts_should_pass(cls) -> list[str]:
        """Return gentle phrases that must NOT be flagged as violations."""
        return list(cls._SAFE_TEXTS)
