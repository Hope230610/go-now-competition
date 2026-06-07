"""POI category mapping — maps archetypes to Amap POI search categories.

Used by POIRetrievalService to determine which Amap categories to search
for each archetype when seed data is insufficient.
"""

from __future__ import annotations

# Archetype ID → list of Amap POI categories
# Each archetype maps to 2-4 categories for breadth
ARCHETYPE_TO_POI_CATEGORY: dict[str, list[str]] = {
    "quiet_cafe": ["咖啡厅", "茶馆", "书店"],
    "slow_walk": ["公园广场", "风景名胜", "步行街"],
    "cozy_rest": ["咖啡厅", "茶馆", "书店"],
    "social_hub": ["餐饮", "酒吧", "咖啡厅", "娱乐场所"],
    "active_outdoor": ["风景名胜", "公园广场", "运动场馆"],
    "cultural_exploration": ["博物馆", "美术馆", "展览馆", "书店"],
}

# Spatial intent → POI categories (for intent-aware retrieval)
INTENT_TO_POI_CATEGORY: dict[str, list[str]] = {
    "photo": ["风景名胜", "公园广场", "文化创意园", "步行街"],
    "rest": ["咖啡厅", "茶馆", "书店", "公园广场"],
    "explore": ["风景名胜", "步行街", "博物馆", "文化创意园"],
    "social": ["餐饮", "酒吧", "咖啡厅", "娱乐场所"],
    "escape": ["风景名胜", "公园广场", "山岳"],
    "food": ["餐饮", "甜品", "小吃"],
    "exercise": ["运动场馆", "公园广场", "健身中心"],
    "culture": ["博物馆", "美术馆", "展览馆", "书店"],
    "romantic": ["咖啡厅", "西餐厅", "风景名胜"],
    "solitude": ["书店", "茶馆", "公园广场"],
}

# City fallback places — curated real locations for each city
# Used when POI retrieval returns zero results
CITY_FALLBACK_PLACES: dict[str, list[dict]] = {
    "上海": [
        {
            "name": "外滩",
            "address": "上海市黄浦区中山东一路",
            "latitude": 31.2400,
            "longitude": 121.4900,
            "district": "黄浦区",
            "atmosphere_summary": "开阔的江景空间，适合散步和拍照，夜晚灯光尤其好看",
            "atmosphere_attrs": {"atmosphere": "lively", "crowd_level": "moderate", "setting": "outdoor", "noise_level": "moderate"},
        },
        {
            "name": "武康路",
            "address": "上海市徐汇区武康路",
            "latitude": 31.2100,
            "longitude": 121.4400,
            "district": "徐汇区",
            "atmosphere_summary": "安静的梧桐树街道，适合慢慢散步，沿途有精品小店和咖啡馆",
            "atmosphere_attrs": {"atmosphere": "quiet", "crowd_level": "low", "setting": "outdoor", "noise_level": "low"},
        },
        {
            "name": "田子坊",
            "address": "上海市黄浦区泰康路210弄",
            "latitude": 31.2130,
            "longitude": 121.4640,
            "district": "黄浦区",
            "atmosphere_summary": "充满艺术气息的里弄街区，适合探索和拍照",
            "atmosphere_attrs": {"atmosphere": "cozy", "crowd_level": "moderate", "setting": "semi-outdoor", "noise_level": "moderate"},
        },
    ],
    "杭州": [
        {
            "name": "天目里",
            "address": "杭州市西湖区天目山路398号",
            "latitude": 30.2670,
            "longitude": 120.1200,
            "district": "西湖区",
            "atmosphere_summary": "开放式街区，灯光温暖，适合慢慢走着拍照，不会太吵",
            "atmosphere_attrs": {"atmosphere": "modern", "crowd_level": "moderate", "setting": "semi-outdoor", "noise_level": "low"},
        },
        {
            "name": "小河直街",
            "address": "杭州市拱墅区小河直街",
            "latitude": 30.3200,
            "longitude": 120.1400,
            "district": "拱墅区",
            "atmosphere_summary": "古朴的运河边街巷，安静悠闲，适合放慢脚步",
            "atmosphere_attrs": {"atmosphere": "quiet", "crowd_level": "low", "setting": "outdoor", "noise_level": "silent"},
        },
        {
            "name": "曲院风荷",
            "address": "杭州市西湖区北山街",
            "latitude": 30.2550,
            "longitude": 120.1300,
            "district": "西湖区",
            "atmosphere_summary": "西湖边的经典园林，荷花季节尤其治愈，适合独处散步",
            "atmosphere_attrs": {"atmosphere": "serene", "crowd_level": "low", "setting": "outdoor", "noise_level": "silent"},
        },
    ],
    "北京": [
        {
            "name": "南锣鼓巷",
            "address": "北京市东城区南锣鼓巷",
            "latitude": 39.9370,
            "longitude": 116.4030,
            "district": "东城区",
            "atmosphere_summary": "热闹的胡同街区，适合逛店和探索，充满烟火气",
            "atmosphere_attrs": {"atmosphere": "lively", "crowd_level": "busy", "setting": "outdoor", "noise_level": "moderate"},
        },
        {
            "name": "什刹海",
            "address": "北京市西城区什刹海",
            "latitude": 39.9400,
            "longitude": 116.3850,
            "district": "西城区",
            "atmosphere_summary": "湖边散步很放松，傍晚时分氛围最好，适合慢慢走",
            "atmosphere_attrs": {"atmosphere": "serene", "crowd_level": "moderate", "setting": "outdoor", "noise_level": "low"},
        },
        {
            "name": "798艺术区",
            "address": "北京市朝阳区酒仙桥路4号",
            "latitude": 39.9840,
            "longitude": 116.4900,
            "district": "朝阳区",
            "atmosphere_summary": "工业风艺术街区，适合拍照和看展，有很多独立咖啡馆",
            "atmosphere_attrs": {"atmosphere": "modern", "crowd_level": "moderate", "setting": "semi-outdoor", "noise_level": "low"},
        },
    ],
    "深圳": [
        {
            "name": "南头古城",
            "address": "深圳市南山区南头古城",
            "latitude": 22.5430,
            "longitude": 113.9200,
            "district": "南山区",
            "atmosphere_summary": "新旧交融的城中村改造区，有设计感的小店和展览空间",
            "atmosphere_attrs": {"atmosphere": "modern", "crowd_level": "moderate", "setting": "semi-outdoor", "noise_level": "moderate"},
        },
        {
            "name": "深圳湾公园",
            "address": "深圳市南山区深圳湾公园",
            "latitude": 22.5100,
            "longitude": 113.9600,
            "district": "南山区",
            "atmosphere_summary": "海边步道，视野开阔，适合跑步或静静看海",
            "atmosphere_attrs": {"atmosphere": "serene", "crowd_level": "moderate", "setting": "outdoor", "noise_level": "low"},
        },
        {
            "name": "华侨城创意文化园",
            "address": "深圳市南山区恩平街",
            "latitude": 22.5400,
            "longitude": 113.9800,
            "district": "南山区",
            "atmosphere_summary": "文艺气息浓厚的创意园区，适合拍照和闲逛",
            "atmosphere_attrs": {"atmosphere": "cozy", "crowd_level": "low", "setting": "semi-outdoor", "noise_level": "low"},
        },
    ],
    "default": [
        {
            "name": "市中心步行街",
            "address": "",
            "latitude": 0.0,
            "longitude": 0.0,
            "district": "",
            "atmosphere_summary": "城市中心的步行街区，适合随意逛逛",
            "atmosphere_attrs": {"atmosphere": "lively", "crowd_level": "moderate", "setting": "outdoor", "noise_level": "moderate"},
        },
        {
            "name": "最近的公园",
            "address": "",
            "latitude": 0.0,
            "longitude": 0.0,
            "district": "",
            "atmosphere_summary": "城市绿地，适合散步和放松",
            "atmosphere_attrs": {"atmosphere": "serene", "crowd_level": "low", "setting": "outdoor", "noise_level": "low"},
        },
    ],
}

# Abstract words that MUST NOT appear in place_name or place_area
PLACE_NAME_BLOCKLIST: set[str] = {
    "想去的地方",
    "户外",
    "某个地方",
    "适合你的地点",
    "出门探索",
    "目的地",
    "附近",
    "街道",
}
