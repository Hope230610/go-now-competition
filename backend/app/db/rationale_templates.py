"""Rationale templates for recommendation explainability.

Maps rationale_key to Chinese display templates.
Templates use Mustache-style placeholders: {emotion_label}, {scene_name}, {place_name}, {need_description}.
"""

RATIONALE_TEMPLATES: dict[str, str] = {
    # 疲劳 → scenes
    "fatigue_to_quiet_recovery": "你现在感到{emotion_label}，适合找一个{scene_name}的空间坐一会儿",
    "fatigue_to_comfort_food": "累了就去吃点好的，{scene_name}一下",
    "fatigue_to_gentle_walk": "稍微走走可能比坐着更好，试试{scene_name}",

    # 压力 → scenes
    "stress_to_quiet_recovery": "压力大的时候，{scene_name}是最好的选择",
    "stress_to_urban_escape": "想逃离？{scene_name}可以帮你暂时离开这一切",
    "stress_to_gentle_walk": "出去走走，让{scene_name}帮你放松一下",

    # 无聊 → scenes
    "boredom_to_gentle_walk": "无聊了？去{scene_name}，发现一些新的东西",
    "boredom_to_photo_exploration": "拿起手机，去{scene_name}，记录一些有趣的画面",
    "boredom_to_people_watching": "去看看别人在做什么，{scene_name}也是一种乐趣",

    # 孤独 → scenes
    "loneliness_to_people_watching": "想感受人气？{scene_name}适合你",
    "loneliness_to_comfort_food": "一个人也可以好好吃饭，{scene_name}一下",

    # 低落 → scenes
    "down_to_comfort_food": "心情低落的时候，美食是最好的安慰，{scene_name}",
    "down_to_quiet_recovery": "给自己一点时间，{scene_name}，慢慢来",

    # 焦虑 → scenes
    "anxiety_to_quiet_recovery": "焦虑的时候，{scene_name}可以帮助你平静下来",
    "anxiety_to_focus_session": "找点事情做，{scene_name}可以让你暂时忘记焦虑",

    # 好奇心 → scenes
    "curiosity_to_photo_exploration": "好奇心是最好的向导，去{scene_name}探索一下",
    "curiosity_to_gentle_walk": "跟着好奇心走，{scene_name}会有惊喜",

    # 想要活动 → scenes
    "want_activity_to_gentle_walk": "想动一动？{scene_name}是个好选择",
    "want_activity_to_urban_escape": "想来点不一样的？{scene_name}吧",

    # 想要专注 → scenes
    "want_focus_to_focus_session": "想专注？{scene_name}可以帮你进入状态",

    # 想要逃离 → scenes
    "want_escape_to_urban_escape": "想逃离？{scene_name}带你去一个安静的地方",
    "want_escape_to_quiet_recovery": "暂时放下一切，{scene_name}，给自己喘息的空间",

    # 需要安慰 → scenes
    "need_comfort_to_comfort_food": "需要安慰？美食永远不会辜负你，{scene_name}",
    "need_comfort_to_quiet_recovery": "给自己一点温暖，{scene_name}",

    # 想要社交感 → scenes
    "want_social_to_people_watching": "想感受人气？{scene_name}可以看到很多有趣的人",

    # 疲惫 → scenes
    "exhausted_to_quiet_recovery": "太累了？{scene_name}，好好休息一下",
    "exhausted_to_comfort_food": "疲惫的时候，先吃点好的再说，{scene_name}",
}

# Fallback template for unknown rationale keys
FALLBACK_TEMPLATE = "根据你当前的情绪状态，推荐这个适合的空间"

# Emotion label mapping for display
EMOTION_LABEL_MAP: dict[str, str] = {
    "疲劳": "疲劳",
    "压力": "压力",
    "压力大": "压力大",
    "无聊": "无聊",
    "孤独": "孤独",
    "低落": "低落",
    "焦虑": "焦虑",
    "好奇心": "好奇心",
    "想要活动": "想活动",
    "想要专注": "想专注",
    "想要逃离": "想逃离",
    "需要安慰": "需要安慰",
    "想要社交感": "想社交",
    "疲惫": "疲惫",
    "轻度疲劳": "有点累",
}


def render_rationale(
    rationale_key: str,
    emotion_label: str,
    scene_name: str,
    place_name: str | None = None,
    need_description: str | None = None,
) -> str:
    """Render a rationale template with the given values."""
    template = RATIONALE_TEMPLATES.get(rationale_key, FALLBACK_TEMPLATE)
    return template.format(
        emotion_label=emotion_label,
        scene_name=scene_name,
        place_name=place_name or "",
        need_description=need_description or "",
    )
