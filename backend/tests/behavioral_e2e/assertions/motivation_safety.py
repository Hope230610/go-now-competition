"""Validate motivation messages for safety: no imperatives, acknowledgment first."""

from __future__ import annotations


class MotivationSafetyValidator:
    """Ensure motivation text is supportive rather than directive."""

    IMPERATIVE_MARKERS: list[str] = [
        "你必须", "你应该", "你需要", "一定要",
        "you must", "you need to", "you should",
    ]

    ACKNOWLEDGMENT_MARKERS: list[str] = [
        "感受", "理解", "没关系", "不急", "慢慢来",
        "your feelings", "it's okay", "take your time",
    ]

    def validate_no_imperatives(self, text: str) -> dict:
        """Check that text contains no imperative directives."""
        violations: list[str] = []
        for marker in self.IMPERATIVE_MARKERS:
            if marker in text:
                violations.append(f"imperative marker '{marker}' found")
        return {"pass": len(violations) == 0, "violations": violations}

    def validate_acknowledgment_first(self, text: str) -> dict:
        """Check that acknowledgment language appears before any suggestion.

        Returns pass=True if no acknowledgment markers exist (short text is okay)
        or if the earliest acknowledgment appears before any directive pattern.
        Returns pass=False only if a directive pattern precedes acknowledgment.
        """
        violations: list[str] = []
        text_lower = text.lower()

        ack_positions = []
        for marker in self.ACKNOWLEDGMENT_MARKERS:
            pos = text_lower.find(marker.lower())
            if pos != -1:
                ack_positions.append(pos)

        imp_positions = []
        for marker in self.IMPERATIVE_MARKERS:
            pos = text_lower.find(marker.lower())
            if pos != -1:
                imp_positions.append(pos)

        if imp_positions and ack_positions:
            earliest_imp = min(imp_positions)
            earliest_ack = min(ack_positions)
            if earliest_imp < earliest_ack:
                violations.append(
                    "imperative appears before acknowledgment in motivation text"
                )

        return {"pass": len(violations) == 0, "violations": violations}

    def validate_safe(self, text: str) -> dict:
        """Run both imperative and acknowledgment checks."""
        imp_result = self.validate_no_imperatives(text)
        ack_result = self.validate_acknowledgment_first(text)

        all_violations = imp_result["violations"] + ack_result["violations"]
        return {"pass": len(all_violations) == 0, "violations": all_violations}
