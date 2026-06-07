"""Contextual suggestion rules — maps (time_of_day, behavior_state) to gentle suggestions.

All text is pre-approved against behavioral philosophy constraints:
- No pressure language ("应该", "需要", "必须")
- No failure framing ("失败", "放弃")
- No productivity framing ("坚持", "打卡", "连续")
"""

from __future__ import annotations

# Time periods
_MORNING = "morning"      # 06:00-12:00
_AFTERNOON = "afternoon"  # 12:00-18:00
_EVENING = "evening"      # 18:00-23:00
_NIGHT = "night"          # 23:00-06:00

# Rule table: (time_period, behavior_state) -> suggestion text
# behavior_state values: frozen, resistant, activated, exploratory, recovering, overloaded
_SUGGESTION_RULES: dict[tuple[str, str], str] = {
    # Morning
    (_MORNING, "frozen"): "早上光线柔和，适合慢慢走走",
    (_MORNING, "resistant"): "上午人少，找个安静的地方坐坐也不错",
    (_MORNING, "activated"): "上午精神不错，适合出去走走",
    (_MORNING, "exploratory"): "上午时间充裕，可以去没去过的地方看看",
    (_MORNING, "recovering"): "早上适合慢慢活动，不着急",
    (_MORNING, "overloaded"): "早上先休息一下，不急着出门",

    # Afternoon
    (_AFTERNOON, "frozen"): "下午找个舒服的地方待一会儿也好",
    (_AFTERNOON, "resistant"): "下午茶时间，找个咖啡馆坐坐",
    (_AFTERNOON, "activated"): "下午光线正好，适合出去走走",
    (_AFTERNOON, "exploratory"): "下午适合探索一下附近的新地方",
    (_AFTERNOON, "recovering"): "下午慢慢走走，感受一下外面的空气",
    (_AFTERNOON, "overloaded"): "下午先放松一下，不必急着做什么",

    # Evening
    (_EVENING, "frozen"): "夜晚适合找一个安静的地方坐一会儿",
    (_EVENING, "resistant"): "晚上人少，出去走走也挺舒服的",
    (_EVENING, "activated"): "晚上散步很放松，适合出去走走",
    (_EVENING, "exploratory"): "夜晚的城市有不同的感觉，可以去逛逛",
    (_EVENING, "recovering"): "晚上慢慢走走，让一天的压力散去",
    (_EVENING, "overloaded"): "晚上先休息，明天再说",

    # Night
    (_NIGHT, "frozen"): "夜深了，找个安静的地方待一会儿",
    (_NIGHT, "resistant"): "夜晚很安静，适合一个人待着",
    (_NIGHT, "activated"): "夜晚安静，适合出去走走",
    (_NIGHT, "exploratory"): "夜晚有不同的氛围，可以感受一下",
    (_NIGHT, "recovering"): "夜晚适合慢慢放松",
    (_NIGHT, "overloaded"): "夜深了，先休息吧",
}

# Fallback suggestions when behavior_state is unknown
_FALLBACK_SUGGESTIONS: dict[str, str] = {
    _MORNING: "早上适合慢慢活动一下",
    _AFTERNOON: "下午找个舒服的地方待一会儿",
    _EVENING: "晚上适合出去走走",
    _NIGHT: "夜晚适合安静地待着",
}


def get_time_period() -> str:
    """Determine current time period from UTC hour."""
    from datetime import datetime, timezone
    hour = datetime.now(timezone.utc).hour
    if 6 <= hour < 12:
        return _MORNING
    elif 12 <= hour < 18:
        return _AFTERNOON
    elif 18 <= hour < 23:
        return _EVENING
    return _NIGHT


def get_contextual_suggestion(behavior_state: str | None = None) -> str:
    """Get a gentle contextual suggestion based on time and behavior state.

    Pure rule-based. No LLM. No dynamic generation.
    """
    time_period = get_time_period()
    state = behavior_state or "resistant"

    key = (time_period, state)
    if key in _SUGGESTION_RULES:
        return _SUGGESTION_RULES[key]

    return _FALLBACK_SUGGESTIONS.get(time_period, "找个舒服的地方待一会儿")
