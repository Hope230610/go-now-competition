import enum


class EmotionLabel(str, enum.Enum):
    """一级情绪标签"""
    TIRED = "疲惫"
    LONELY = "孤独"
    BORED = "无聊"
    STRESSED = "压力大"
    SAD = "低落"
    ANXIOUS = "焦虑"
    EXCITED = "兴奋"
    HAPPY = "开心"
    WANDERING = "想散心"


class ScenarioType(str, enum.Enum):
    """场景分类"""
    QUIET_RELAX = "安静放松"
    NATURE_HEALING = "自然疗愈"
    SOCIAL_ENERGY = "社交充电"
    CREATIVE_EXPLORE = "创意探索"
    EXERCISE_RELEASE = "运动释放"
    CULTURE_IMMERSION = "文化沉浸"
    FOOD_COMFORT = "美食治愈"
    PHOTO_HUNT = "拍照出片"


class SocialPreference(str, enum.Enum):
    """社交偏好"""
    ALONE = "独处"
    SMALL_GROUP = "小聚"
    CROWD = "热闹"
    ANY = "皆可"


class FeedbackRating(int, enum.Enum):
    """反馈评分"""
    DISLIKE = 1
    NEUTRAL = 3
    LIKE = 5
    LOVE = 7


class ActionType(str, enum.Enum):
    """用户行为类型（P3）"""
    VIEW = "查看"
    FAVORITE = "收藏"
    NAVIGATE = "导航出发"
    SHARE = "分享"
    REGENERATE = "换一批"
