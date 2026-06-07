"""Seed data for place-scene associations.

Maps existing seed places to scene archetypes based on their characteristics.
Each entry: (place_name, scene_id, affinity, source)
"""

# Place name → scene associations
# affinity: 0.0-1.0 (how well the place fits the scene)
PLACE_SCENE_SEEDS = [
    # === 安静独处空间 ===
    ("社区公园长椅", "gentle_walk", 0.7, "seed"),
    ("社区公园长椅", "quiet_recovery", 0.8, "seed"),
    ("街角咖啡店", "quiet_recovery", 0.9, "seed"),
    ("街角咖啡店", "focus_session", 0.7, "seed"),
    ("街角咖啡店", "comfort_food", 0.5, "seed"),
    ("城市书房", "quiet_recovery", 0.85, "seed"),
    ("城市书房", "focus_session", 0.9, "seed"),

    # === 自然疗愈空间 ===
    ("滨江步道", "gentle_walk", 0.9, "seed"),
    ("滨江步道", "urban_escape", 0.7, "seed"),
    ("滨江步道", "photo_exploration", 0.6, "seed"),
    ("城市绿地", "gentle_walk", 0.85, "seed"),
    ("城市绿地", "quiet_recovery", 0.6, "seed"),

    # === 社交观察空间 ===
    ("购物中心中庭", "people_watching", 0.85, "seed"),
    ("购物中心中庭", "photo_exploration", 0.5, "seed"),
    ("市集广场", "people_watching", 0.9, "seed"),
    ("市集广场", "photo_exploration", 0.7, "seed"),

    # === 美食慰藉空间 ===
    ("深夜食堂", "comfort_food", 0.95, "seed"),
    ("深夜食堂", "quiet_recovery", 0.5, "seed"),
    ("甜品店", "comfort_food", 0.9, "seed"),
    ("甜品店", "people_watching", 0.4, "seed"),

    # === 文化探索空间 ===
    ("艺术展览馆", "photo_exploration", 0.9, "seed"),
    ("艺术展览馆", "people_watching", 0.6, "seed"),
    ("独立书店", "focus_session", 0.8, "seed"),
    ("独立书店", "quiet_recovery", 0.7, "seed"),
    ("独立书店", "photo_exploration", 0.5, "seed"),

    # === 户外探索空间 ===
    ("城市骑行道", "gentle_walk", 0.8, "seed"),
    ("城市骑行道", "urban_escape", 0.85, "seed"),
    ("城市骑行道", "photo_exploration", 0.6, "seed"),
    ("河畔咖啡", "quiet_recovery", 0.85, "seed"),
    ("河畔咖啡", "gentle_walk", 0.6, "seed"),
    ("河畔咖啡", "focus_session", 0.5, "seed"),

    # === 安静咖啡空间 ===
    ("浦东安静咖啡", "quiet_recovery", 0.85, "seed"),
    ("浦东安静咖啡", "focus_session", 0.70, "seed"),

    # === 书店/图书馆空间 ===
    ("静安图书馆", "quiet_recovery", 0.85, "seed"),
    ("静安图书馆", "focus_session", 0.90, "seed"),

    # === 滨水步道空间 ===
    ("苏州河滨河步道", "gentle_walk", 0.90, "seed"),
    ("苏州河滨河步道", "urban_escape", 0.70, "seed"),
    ("陆家嘴滨江", "gentle_walk", 0.80, "seed"),
    ("陆家嘴滨江", "photo_exploration", 0.70, "seed"),

    # === 观景空间 ===
    ("外滩观景平台", "photo_exploration", 0.90, "seed"),
    ("外滩观景平台", "people_watching", 0.70, "seed"),
    ("环球金融中心观光厅", "photo_exploration", 0.85, "seed"),
    ("环球金融中心观光厅", "people_watching", 0.50, "seed"),
    ("北外滩观景平台", "photo_exploration", 0.85, "seed"),
    ("北外滩观景平台", "gentle_walk", 0.60, "seed"),

    # === 艺术空间 ===
    ("西岸美术馆", "photo_exploration", 0.90, "seed"),
    ("西岸美术馆", "quiet_recovery", 0.60, "seed"),
    ("M50创意园区", "photo_exploration", 0.85, "seed"),
    ("M50创意园区", "people_watching", 0.50, "seed"),

    # === 独立小店空间 ===
    ("安福路独立小店", "photo_exploration", 0.75, "seed"),
    ("安福路独立小店", "gentle_walk", 0.65, "seed"),
    ("愚园路创意街区", "photo_exploration", 0.80, "seed"),
    ("愚园路创意街区", "gentle_walk", 0.70, "seed"),

    # === 美食市场空间 ===
    ("昌里路夜市", "comfort_food", 0.80, "seed"),
    ("昌里路夜市", "people_watching", 0.75, "seed"),
    ("黄河路美食街", "comfort_food", 0.85, "seed"),
    ("黄河路美食街", "people_watching", 0.60, "seed"),

    # === 自然步道空间 ===
    ("世纪公园绿道", "gentle_walk", 0.90, "seed"),
    ("世纪公园绿道", "urban_escape", 0.80, "seed"),
    ("共青森林公园步道", "urban_escape", 0.90, "seed"),
    ("共青森林公园步道", "gentle_walk", 0.75, "seed"),

    # === SPA/温泉空间 ===
    ("静安SPA馆", "quiet_recovery", 0.95, "seed"),
    ("汤连得温泉", "quiet_recovery", 0.85, "seed"),
    ("汤连得温泉", "comfort_food", 0.40, "seed"),

    # === 社区空间 ===
    ("社区活动中心", "people_watching", 0.60, "seed"),
    ("社区活动中心", "gentle_walk", 0.40, "seed"),
    ("徐汇共享办公空间", "focus_session", 0.85, "seed"),
    ("徐汇共享办公空间", "quiet_recovery", 0.55, "seed"),
    ("浦东社区图书馆", "quiet_recovery", 0.80, "seed"),
    ("浦东社区图书馆", "focus_session", 0.85, "seed"),

    # === 广场/步行街空间 ===
    ("南京路步行街", "people_watching", 0.85, "seed"),
    ("南京路步行街", "photo_exploration", 0.65, "seed"),
    ("人民广场", "people_watching", 0.70, "seed"),
    ("人民广场", "gentle_walk", 0.55, "seed"),
    ("新天地广场", "people_watching", 0.80, "seed"),
    ("新天地广场", "photo_exploration", 0.75, "seed"),

    # === 其他已有POI补充关联 ===
    ("面包房", "comfort_food", 0.80, "seed"),
    ("面包房", "quiet_recovery", 0.40, "seed"),
    ("社区篮球场", "urban_escape", 0.50, "seed"),
    ("桌游吧", "people_watching", 0.75, "seed"),
]
