"""Recovery narrative templates — per-step Chinese descriptions.

Templates are keyed on RecoveryGoal + stop_type, producing warm,
supportive descriptions of each recovery step. No LLM calls.
"""

from __future__ import annotations

from app.services.route_planner.recovery_goal import RecoveryGoal


# ---------------------------------------------------------------------------
# Per-step templates: (RecoveryGoal, stop_type) → description
# ---------------------------------------------------------------------------

_STEP_TEMPLATES: dict[tuple[str, str], str] = {
    # RESTORE_ENERGY
    ("restore_energy", "rest"): "先找一个安静的空间，让身心慢下来",
    ("restore_energy", "light_activity"): "轻度活动让身体慢慢苏醒，不着急",
    ("restore_energy", "restorative_environment"): "在自然环境中待一会儿，感受周围的宁静",
    ("restore_energy", "walk"): "慢慢走一走，不赶时间，让身体自然恢复节奏",
    ("restore_energy", "comfort"): "找一个让自己安心的地方，给自己一点温暖",
    ("restore_energy", "relax"): "什么都不用想，只是放松就好",

    # REDUCE_STIMULATION
    ("reduce_stimulation", "soothe"): "远离喧嚣，让感官慢慢平静下来",
    ("reduce_stimulation", "rest"): "找一个安静的角落，让思绪慢慢沉淀",
    ("reduce_stimulation", "restorative_environment"): "自然的声音和景色会帮助你找回内心的平静",
    ("reduce_stimulation", "walk"): "在安静的环境中慢慢走，呼吸自然的空气",
    ("reduce_stimulation", "relax"): "什么都不用做，只是安静地待着就好",

    # LIGHT_SOCIAL
    ("light_social", "comfort"): "找一个温暖的空间，不用社交也可以",
    ("light_social", "interact"): "在轻松的氛围中，自然地与人产生连接",
    ("light_social", "pleasure"): "享受一点小确幸，让自己开心一下",
    ("light_social", "explore"): "探索一些新地方，也许会遇到有趣的人和事",
    ("light_social", "walk"): "在人群中走走，感受生活的气息",

    # RELEASE_PRESSURE
    ("release_pressure", "release"): "让身体里积压的能量自然释放出来",
    ("release_pressure", "soothe"): "释放之后，用舒缓的方式让自己平静下来",
    ("release_pressure", "pleasure"): "给自己一点奖励，你值得被善待",
    ("release_pressure", "walk"): "大步走一走，让身体带动心情",
    ("release_pressure", "restorative_environment"): "开阔的环境帮助你重新找回掌控感",

    # SEEK_NOVELTY
    ("seek_novelty", "explore"): "去发现一些你没见过的东西，打破日常的重复感",
    ("seek_novelty", "interact"): "和新鲜的事物互动，让好奇心带路",
    ("seek_novelty", "immerse"): "沉浸在有趣的体验中，忘掉沉闷的日常",
    ("seek_novelty", "walk"): "走一条没走过的路，看看会发现什么",
    ("seek_novelty", "enjoy"): "享受当下的新鲜感，让生活多一点色彩",
}

# Fallback templates by goal
_GOAL_FALLBACK: dict[str, str] = {
    "restore_energy": "在这个空间里慢慢恢复能量",
    "reduce_stimulation": "让这里帮助你找回平静",
    "light_social": "在轻松的氛围中感受连接",
    "release_pressure": "让这个体验帮助你释放压力",
    "seek_novelty": "发现一些新的可能性",
}

# Generic fallback
_GENERIC_FALLBACK = "适合你现在的状态"


def get_step_description(recovery_goal: RecoveryGoal, stop_type: str) -> str:
    """Get a recovery-focused description for a route step.

    Args:
        recovery_goal: The active recovery goal.
        stop_type: The stop type from the recovery sequence.

    Returns:
        A warm, supportive Chinese description of this step's recovery purpose.
    """
    key = (recovery_goal.value, stop_type)
    if key in _STEP_TEMPLATES:
        return _STEP_TEMPLATES[key]

    # Try goal fallback
    fallback = _GOAL_FALLBACK.get(recovery_goal.value)
    if fallback:
        return fallback

    return _GENERIC_FALLBACK


# ---------------------------------------------------------------------------
# Route-level narrative templates
# ---------------------------------------------------------------------------

_ROUTE_INTRO_TEMPLATES: dict[str, str] = {
    "restore_energy": "为你生成了一条恢复路径，帮助你从疲惫中慢慢找回能量",
    "reduce_stimulation": "为你生成了一条安静路径，帮助你远离喧嚣、找回内心的平静",
    "light_social": "为你生成了一条温暖路径，在轻松的氛围中找到陪伴感",
    "release_pressure": "为你生成了一条释放路径，帮助你卸下压力、找回自在",
    "seek_novelty": "为你生成了一条探索路径，用新鲜事物打破沉闷感",
}


def get_route_intro(recovery_goal: RecoveryGoal) -> str:
    """Get a route-level intro description for the recovery goal."""
    return _ROUTE_INTRO_TEMPLATES.get(
        recovery_goal.value, "为你生成了一条恢复路径"
    )
