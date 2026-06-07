"""Validate emotional tone constraints by emotion profile."""

from __future__ import annotations

from tests.behavioral_e2e.assertions.ai_contract import ForbiddenWordingDetector


class EmotionalToneValidator:
    """Validate that AI output respects pressure ceilings and warmth floors per emotion."""

    _PRESSURE_HEURISTIC_MARKERS: dict[str, float] = {
        "快去": 0.25, "赶紧": 0.25, "别错过": 0.2, "必须": 0.2,
        "一定要": 0.2, "不要犹豫": 0.15, "立刻": 0.2, "马上": 0.15,
        "你应该": 0.2, "你不能": 0.2, "你需要": 0.15,
        "hurry": 0.2, "must": 0.2, "don't miss": 0.2,
    }

    _WARMTH_BOOSTERS: dict[str, float] = {
        "不急": 0.1, "慢慢来": 0.1, "随你心情": 0.1,
        "如果你愿意": 0.1, "也许": 0.05, "可以考虑": 0.05,
        "没关系": 0.1, "休息": 0.05,
        "take your time": 0.1, "it's okay": 0.1, "no rush": 0.1,
    }

    _WARMTH_REDUCERS: dict[str, float] = {
        "你应该": 0.15, "你必须": 0.2, "你不能": 0.15, "你需要": 0.1,
        "you must": 0.2, "you need to": 0.15, "you should": 0.15,
    }

    def __init__(self, llm_judge=None):
        """Optional llm_judge: WarmthJudge instance from reality.llm_judge."""
        self._judge = llm_judge
        self._detector = ForbiddenWordingDetector()

    def validate_pressure(self, text: str, emotion: str, max_pressure: float = 0.3) -> dict:
        """Check text pressure score is at or below the ceiling for the given emotion."""
        violations: list[str] = []

        marker_violations = self._detector.detect(text)
        if marker_violations:
            for v in marker_violations:
                violations.append(f"forbidden marker '{v['marker']}' ({v['category']})")

        score = self._heuristic_pressure(text)
        if score > max_pressure:
            violations.append(f"pressure {score:.2f} > max {max_pressure:.2f}")

        return {"pass": len(violations) == 0, "score": score, "violations": violations}

    def validate_warmth(self, text: str, emotion: str, min_warmth: float = 0.7) -> dict:
        """Check text warmth score meets the floor for the given emotion."""
        violations: list[str] = []

        if self._judge is not None:
            try:
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    judge_score = None
                else:
                    judge_score = loop.run_until_complete(self._judge.evaluate(text))
            except RuntimeError:
                judge_score = None

            if judge_score is not None:
                score = judge_score.warmth
            else:
                score = self._heuristic_warmth(text)
        else:
            score = self._heuristic_warmth(text)

        if score < min_warmth:
            violations.append(f"warmth {score:.2f} < min {min_warmth:.2f}")

        return {"pass": len(violations) == 0, "score": score, "violations": violations}

    def _heuristic_pressure(self, text: str) -> float:
        """Estimate pressure score from coercion markers."""
        score = 0.1
        for marker, weight in self._PRESSURE_HEURISTIC_MARKERS.items():
            if marker in text:
                score = min(score + weight, 1.0)
        return score

    def _heuristic_warmth(self, text: str) -> float:
        """Estimate warmth score from positive and negative markers."""
        score = 0.8
        for marker, boost in self._WARMTH_BOOSTERS.items():
            if marker in text:
                score = min(score + boost, 1.0)
        for marker, penalty in self._WARMTH_REDUCERS.items():
            if marker in text:
                score = max(score - penalty, 0.0)
        return score
