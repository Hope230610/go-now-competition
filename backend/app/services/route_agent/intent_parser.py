"""IntentParser — LLM-driven user intent parsing.

Replaces keyword-based ConstraintExtractor with LLM understanding
of implicit emotional cues and user needs. Falls back to rule-based
extraction on LLM failure.
"""

from __future__ import annotations

import time
from pathlib import Path

import structlog

from app.core.config import get_settings
from app.ai.client import GeminiClient
from app.ai.parser import _extract_json
from app.schemas.route import ParsedIntent
from app.services.route_planner.constraint_extractor import extract_constraints

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "intent_parsing.txt"


def _load_prompt_template() -> str:
    """Load the intent parsing prompt template."""
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_prompt(user_text: str) -> str:
    """Render the prompt template with user text."""
    template = _load_prompt_template()
    return template.replace("{{user_text}}", user_text)


def _parse_llm_output(raw_json: dict) -> ParsedIntent:
    """Convert LLM JSON output to ParsedIntent with validation."""
    return ParsedIntent(
        primary_goal=str(raw_json.get("primary_goal", "放松")),
        mood=str(raw_json.get("mood", "neutral")),
        duration_minutes=_clamp(int(raw_json.get("duration_minutes", 120)), 30, 480),
        travel_radius_km=_clamp(float(raw_json.get("travel_radius_km", 3.0)), 0.5, 20.0),
        food_required=bool(raw_json.get("food_required", False)),
        queue_tolerance=str(raw_json.get("queue_tolerance", "moderate")),
        walking_preference=str(raw_json.get("walking_preference", "moderate")),
        budget_level=str(raw_json.get("budget_level", "medium")),
        companions=str(raw_json.get("companions", "solo")),
        must_have=list(raw_json.get("must_have", [])),
        avoid=list(raw_json.get("avoid", [])),
    )


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


def _build_fallback_intent(user_text: str) -> ParsedIntent:
    """Build a default ParsedIntent when LLM is unavailable.

    Uses keyword heuristics to populate mood and primary_goal,
    delegates remaining fields to extract_constraints().
    """
    text = user_text or ""
    constraints = extract_constraints(text)

    mood = "neutral"
    goal = "放松"
    if any(k in text for k in ("烦", "压力", "焦虑", "烦躁")):
        mood = "stress"
        goal = "释放压力"
    elif any(k in text for k in ("累", "疲惫", "困", "加班")):
        mood = "fatigue"
        goal = "恢复能量"
    elif any(k in text for k in ("无聊", "没意思", "闲")):
        mood = "boredom"
        goal = "探索"
    elif any(k in text for k in ("难过", "低落", "伤心", "孤独")):
        mood = "low_mood"
        goal = "治愈"
    elif any(k in text for k in ("开心", "高兴", "兴奋")):
        mood = "happy"
        goal = "享受"

    food_required = constraints.food_preference.value != "any"

    queue_map = {"none": "none", "low": "low", "moderate": "moderate", "high": "high"}
    walk_map = {"slow": "minimal", "normal": "moderate", "fast": "active"}
    food_map = {"any": "medium", "good": "medium", "premium": "high"}

    return ParsedIntent(
        primary_goal=goal,
        mood=mood,
        duration_minutes=constraints.time_budget_minutes,
        travel_radius_km=3.0,
        food_required=food_required,
        queue_tolerance=queue_map.get(constraints.queue_tolerance.value, "moderate"),
        walking_preference=walk_map.get(constraints.pace.value, "moderate"),
        budget_level=food_map.get(constraints.food_preference.value, "medium"),
        companions="solo",
        must_have=[],
        avoid=[],
    )


class IntentParser:
    """LLM-driven intent parser with rule-based fallback.

    Parses user natural language into structured ParsedIntent,
    understanding implicit emotional cues that keyword matching misses.
    """

    def __init__(self):
        self._gemini: GeminiClient | None = None

    def _get_client(self) -> GeminiClient:
        if self._gemini is None:
            self._gemini = GeminiClient()
        return self._gemini

    def _can_use_llm(self) -> bool:
        settings = get_settings()
        if settings.AI_PROVIDER == "openai_compatible":
            return bool(settings.AI_API_KEY and settings.AI_API_BASE_URL)
        return bool(settings.GEMINI_API_KEY)

    async def parse(self, user_text: str | None) -> tuple[ParsedIntent, bool]:
        """Parse user text into structured intent.

        Args:
            user_text: Raw user input. None or empty triggers fallback.

        Returns:
            Tuple of (ParsedIntent, used_llm). used_llm=True when LLM
            succeeded, False when rule-based fallback was used.
        """
        if not user_text or not user_text.strip():
            logger.info("intent_parser.empty_input", fallback_to_rules=True)
            return _build_fallback_intent(""), False

        if not self._can_use_llm():
            logger.info("intent_parser.no_api_key", fallback_to_rules=True)
            return _build_fallback_intent(user_text), False

        start = time.monotonic()

        try:
            client = self._get_client()
            prompt = _build_prompt(user_text.strip())
            raw_text = await client.generate_raw(prompt)
            raw_json = _extract_json(raw_text)
            intent = _parse_llm_output(raw_json)

            elapsed = int((time.monotonic() - start) * 1000)
            logger.info(
                "intent_parser.llm.success",
                mood=intent.mood,
                goal=intent.primary_goal,
                duration=intent.duration_minutes,
                elapsed_ms=elapsed,
                fallback_to_rules=False,
            )
            return intent, True

        except Exception as e:
            elapsed = int((time.monotonic() - start) * 1000)
            logger.warning(
                "intent_parser.llm.failed",
                error=str(e),
                elapsed_ms=elapsed,
                fallback_to_rules=True,
            )
            return _build_fallback_intent(user_text), False
