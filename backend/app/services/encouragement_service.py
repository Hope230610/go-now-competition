"""Encouragement Service — generates personalized warm messages.

Rule-based for MVP (no LLM calls). Cached for 24h per user.
LLM enhancement planned for future iteration.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.profile import MotivationalContext
from app.services.user_profile_service import get_user_profile

logger = structlog.get_logger(__name__)

# In-memory cache: user_id -> (message, context_type, cached_at)
_encouragement_cache: dict[int, tuple[str, str, datetime]] = {}
_CACHE_TTL_HOURS = 24

# Rule-based encouragement messages per context
_ENCOURAGEMENT_RULES: dict[str, list[str]] = {
    "improving": [
        "最近状态在变好呢，挺好的。",
        "看得出来你在慢慢恢复，不着急。",
        "感觉你最近心情还不错，继续保持就好。",
    ],
    "streak": [
        "出门这件事你做得挺好的。",
        "连续出门了呢，找到节奏了。",
        "你在慢慢养成出门的习惯了。",
    ],
    "steady": [
        "生活就是这样，有时候平平淡淡的也挺好。",
        "没有什么特别的事也没关系，正常就好。",
        "不用每天都有变化，稳定也是一种好状态。",
    ],
    "gentle_push": [
        "好久没出门了，想出去的时候随时找我。",
        "不着急，等想出去的时候再说。",
        "有时候出去走走，哪怕很近，也会有点不一样。",
    ],
    "recovery_support": [
        "辛苦了，好好休息也是很重要的。",
        "不用勉强自己，想休息就好好休息。",
        "现在的感受是真实的，不用急着改变。",
    ],
    "preference": [
        "你之前在{place_type}的感觉还不错，也许可以再去看看。",
        "看起来{place_type}挺适合你的，有空可以去坐坐。",
    ],
    "default": [
        "想出门的时候随时找我。",
        "不管想去哪，我都可以帮你想。",
        "有什么想做的，跟我说就好。",
    ],
}

# Blocked phrases — must not appear in any encouragement
_BLOCKED_PHRASES = [
    "加油", "坚持", "打卡", "连续第", "天了", "失败", "放弃",
    "应该", "需要", "必须", "一定", "赶紧", "快去",
]


def get_encouragement(
    motivational_context: MotivationalContext,
    force_refresh: bool = False,
) -> tuple[str, str]:
    """Get encouragement message and context_type.

    Returns (message, context_type) where context_type is one of:
    improving, steady, gentle_push, recovery_support
    """
    trend = motivational_context.recent_emotion_trend
    days_out = motivational_context.days_since_last_outing
    phase = motivational_context.recovery_phase
    highlight = motivational_context.highlight

    # Crisis-safe path: high-intensity negative → purely supportive
    if trend == "declining" and phase == "early":
        crisis_safe = [
            "我在呢",
            "不用勉强自己",
            "现在的感受是真实的",
            "想说什么都可以跟我说",
        ]
        hour = datetime.now(timezone.utc).hour
        return crisis_safe[hour % len(crisis_safe)], "recovery_support"

    # Determine context_type and select message
    if trend == "improving" and highlight and "出门" in (highlight or ""):
        # Streak-based encouragement
        messages = _ENCOURAGEMENT_RULES["streak"]
        ctx = "improving"
    elif trend == "improving":
        messages = _ENCOURAGEMENT_RULES["improving"]
        ctx = "improving"
    elif trend == "declining" or phase == "early":
        if days_out and days_out > 7:
            messages = _ENCOURAGEMENT_RULES["gentle_push"]
            ctx = "gentle_push"
        else:
            messages = _ENCOURAGEMENT_RULES["recovery_support"]
            ctx = "recovery_support"
    elif highlight and "喜欢" in highlight:
        messages = _ENCOURAGEMENT_RULES["steady"]
        ctx = "steady"
    else:
        messages = _ENCOURAGEMENT_RULES["default"]
        ctx = "steady"

    # Simple deterministic selection based on current hour
    hour = datetime.now(timezone.utc).hour
    message = messages[hour % len(messages)]

    # Safety check
    for blocked in _BLOCKED_PHRASES:
        if blocked in message:
            message = _ENCOURAGEMENT_RULES["default"][0]
            ctx = "steady"
            break

    return message, ctx


async def get_cached_encouragement(
    db: AsyncSession,
    user_id: int,
) -> tuple[str, str]:
    """Get encouragement with 24h cache. Fetches profile if needed."""
    now = datetime.now(timezone.utc)

    # Check cache
    if user_id in _encouragement_cache:
        cached_msg, cached_ctx, cached_at = _encouragement_cache[user_id]
        if (now - cached_at).total_seconds() < _CACHE_TTL_HOURS * 3600:
            return cached_msg, cached_ctx

    # Generate fresh encouragement
    profile = await get_user_profile(db, user_id)

    # Cold-start: users with < 3 sessions get a gentle welcome
    if profile.cold_start:
        return "想出门的时候随时找我", "steady"

    message, ctx = get_encouragement(profile.motivational_context)

    _encouragement_cache[user_id] = (message, ctx, now)
    return message, ctx


def invalidate_encouragement_cache(user_id: int) -> None:
    """Invalidate cached encouragement for a user (call after new session)."""
    _encouragement_cache.pop(user_id, None)
