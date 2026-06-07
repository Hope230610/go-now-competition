"""Generate benchmark case JSON files for route quality validation.

Usage:
    python -m scripts.generate_benchmarks [--seed SEED]

Generates 100 cases across 5 scene types (20 each) with varied difficulty.
Deterministic with fixed seed.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

_CASES_DIR = Path(__file__).parent.parent / "app" / "validation" / "benchmarks" / "cases"

_SCENE_TEMPLATES: dict[str, list[dict]] = {
    "post_work_stress": [
        {"user_input": "下班了，压力好大，想找个安静的地方坐坐", "emotion_tag": "stress", "difficulty": "easy",
         "constraints": {"budget_yuan": 80, "duration_minutes": 90, "queue_tolerance": "none", "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe", "park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "加班到九点，脑子嗡嗡的，想找个地方放空", "emotion_tag": "exhausted", "difficulty": "medium",
         "constraints": {"budget_yuan": 60, "duration_minutes": 60, "queue_tolerance": "none", "weather": "clear"},
         "expected_output": {"required_scene_types": ["park"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.5}},
        {"user_input": "今天被领导骂了，心情很差，不想回家", "emotion_tag": "frustrated", "difficulty": "medium",
         "constraints": {"budget_yuan": 150, "duration_minutes": 120, "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe", "bookstore"], "min_emotion_fit_score": 0.5}},
        {"user_input": "工作一整天好累，想吃点好的犒劳自己", "emotion_tag": "tired", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 90, "queue_tolerance": "low"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "连续加班一周了，需要好好放松一下，什么都不想做", "emotion_tag": "burnout", "difficulty": "hard",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "queue_tolerance": "none", "walking_preference": "minimal"},
         "expected_output": {"required_scene_types": ["spa", "park"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.7}},
        {"user_input": "下班路上堵车堵了一小时，现在特别烦躁", "emotion_tag": "irritated", "difficulty": "medium",
         "constraints": {"budget_yuan": 50, "duration_minutes": 60, "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "项目截止日提前了，焦虑得不行", "emotion_tag": "anxious", "difficulty": "hard",
         "constraints": {"budget_yuan": 80, "duration_minutes": 60, "companions": "solo", "walking_preference": "minimal"},
         "expected_output": {"required_scene_types": ["cafe", "park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "今天述职表现不好，感觉很挫败", "emotion_tag": "defeated", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 90},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "开了一天会，耳朵都快起茧了，想安静待会儿", "emotion_tag": "overwhelmed", "difficulty": "easy",
         "constraints": {"budget_yuan": 60, "duration_minutes": 60, "queue_tolerance": "none", "companions": "solo"},
         "expected_output": {"required_scene_types": ["bookstore", "park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "和同事吵架了，现在又气又委屈", "emotion_tag": "angry", "difficulty": "medium",
         "constraints": {"budget_yuan": 120, "duration_minutes": 90, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park", "cafe"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.5}},
        {"user_input": "月底赶报表，眼睛都花了", "emotion_tag": "fatigued", "difficulty": "easy",
         "constraints": {"budget_yuan": 40, "duration_minutes": 45, "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下班了但是不想动，就想找个地方静静地待着", "emotion_tag": "lethargic", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 90, "walking_preference": "minimal"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "被裁员的消息吓到了，现在心慌慌的", "emotion_tag": "panic", "difficulty": "hard",
         "constraints": {"budget_yuan": 30, "duration_minutes": 60, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "新来的实习生什么都不懂还得我教，好累", "emotion_tag": "drained", "difficulty": "medium",
         "constraints": {"budget_yuan": 80, "duration_minutes": 90},
         "expected_output": {"required_scene_types": ["cafe", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "加班到现在还没吃饭，又饿又累", "emotion_tag": "hungry_tired", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 60, "queue_tolerance": "low"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "今天和客户谈判谈崩了，需要转换心情", "emotion_tag": "disappointed", "difficulty": "medium",
         "constraints": {"budget_yuan": 150, "duration_minutes": 120},
         "expected_output": {"required_scene_types": ["park", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "领导临时加需求，今晚又要加班了，先出去透透气", "emotion_tag": "resentment", "difficulty": "medium",
         "constraints": {"budget_yuan": 40, "duration_minutes": 45, "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "开完绩效面谈心情复杂，想找个地方想想", "emotion_tag": "conflicted", "difficulty": "hard",
         "constraints": {"budget_yuan": 60, "duration_minutes": 90, "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe", "park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "下班了天还亮着，心情还可以，想在外面逛逛", "emotion_tag": "neutral", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.4}},
        {"user_input": "今天效率超高提前完成了，想奖励自己", "emotion_tag": "satisfied", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 120},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.4}},
    ],
    "date_night": [
        {"user_input": "和对象约会，想找浪漫的地方", "emotion_tag": "romantic", "difficulty": "easy",
         "constraints": {"budget_yuan": 300, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant", "park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "第一次约会，有点紧张，想找氛围好的地方", "emotion_tag": "nervous", "difficulty": "medium",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180, "queue_tolerance": "low", "companions": "couple"},
         "expected_output": {"required_scene_types": ["cafe", "restaurant"], "min_emotion_fit_score": 0.6}},
        {"user_input": "纪念日想给对方一个惊喜", "emotion_tag": "excited", "difficulty": "hard",
         "constraints": {"budget_yuan": 500, "duration_minutes": 300, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.7}},
        {"user_input": "和男朋友好久没见面了，想好好聊聊天", "emotion_tag": "yearning", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180, "companions": "couple", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["cafe", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想和对象一起看展，文艺一点的约会", "emotion_tag": "cultural", "difficulty": "medium",
         "constraints": {"budget_yuan": 250, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["museum", "cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "和对象想找个有夜景的地方吃饭", "emotion_tag": "romantic", "difficulty": "medium",
         "constraints": {"budget_yuan": 400, "duration_minutes": 180, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.6}},
        {"user_input": "七夕想和女朋友过个不一样的晚上", "emotion_tag": "festive", "difficulty": "hard",
         "constraints": {"budget_yuan": 600, "duration_minutes": 300, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant", "park"], "min_emotion_fit_score": 0.7}},
        {"user_input": "和对象闹了点小矛盾，想找个地方和好", "emotion_tag": "reconciling", "difficulty": "hard",
         "constraints": {"budget_yuan": 200, "duration_minutes": 150, "companions": "couple", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park", "cafe"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想和男朋友一起做点有趣的事", "emotion_tag": "playful", "difficulty": "easy",
         "constraints": {"budget_yuan": 300, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["park", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "刚在一起不久，想制造点回忆", "emotion_tag": "infatuated", "difficulty": "medium",
         "constraints": {"budget_yuan": 250, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["park", "museum"], "min_emotion_fit_score": 0.6}},
        {"user_input": "今天阳光好好，想和对象出去走走", "emotion_tag": "happy", "difficulty": "easy",
         "constraints": {"budget_yuan": 150, "duration_minutes": 180, "companions": "couple", "weather": "sunny"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个安静的地方和对象一起看书", "emotion_tag": "peaceful", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 150, "companions": "couple"},
         "expected_output": {"required_scene_types": ["bookstore", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "异地恋终于见面了，想把时间都给她", "emotion_tag": "overjoyed", "difficulty": "medium",
         "constraints": {"budget_yuan": 400, "duration_minutes": 360, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant", "park", "museum"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想和对象体验一下手工之类的", "emotion_tag": "creative", "difficulty": "medium",
         "constraints": {"budget_yuan": 300, "duration_minutes": 180, "companions": "couple"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "求婚用的约会，需要特别一点", "emotion_tag": "determined", "difficulty": "hard",
         "constraints": {"budget_yuan": 1000, "duration_minutes": 300, "companions": "couple", "queue_tolerance": "low"},
         "expected_output": {"required_scene_types": ["restaurant", "park"], "min_emotion_fit_score": 0.7}},
        {"user_input": "和对象都喜欢美食，想找好吃的路线", "emotion_tag": "foodie", "difficulty": "easy",
         "constraints": {"budget_yuan": 400, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.4}},
        {"user_input": "想和她一起看个电影再吃个饭", "emotion_tag": "relaxed", "difficulty": "easy",
         "constraints": {"budget_yuan": 300, "duration_minutes": 240, "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.4}},
        {"user_input": "和对象都想运动一下，找点户外活动", "emotion_tag": "energetic", "difficulty": "medium",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180, "companions": "couple", "walking_preference": "active"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "我们俩都喜欢拍照，想找个好看的地方", "emotion_tag": "aesthetic", "difficulty": "medium",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180, "companions": "couple"},
         "expected_output": {"required_scene_types": ["park", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想和对象一起逛逛夜市", "emotion_tag": "casual", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 150, "companions": "couple"},
         "expected_output": {"required_scene_types": ["market", "restaurant"], "min_emotion_fit_score": 0.4}},
    ],
    "solo_relax": [
        {"user_input": "周末不想出门但又不想闷在家，想找个安静的地方发呆", "emotion_tag": "contemplative", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 120, "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["cafe", "park"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.6}},
        {"user_input": "一个人想找个有阳光的咖啡馆待一下午", "emotion_tag": "peaceful", "difficulty": "easy",
         "constraints": {"budget_yuan": 60, "duration_minutes": 180, "companions": "solo", "weather": "sunny"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想一个人散散步，什么也不用想", "emotion_tag": "mindful", "difficulty": "easy",
         "constraints": {"budget_yuan": 0, "duration_minutes": 90, "companions": "solo", "walking_preference": "moderate"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "心情有点低落，想一个人待会儿，但不想在家", "emotion_tag": "melancholy", "difficulty": "medium",
         "constraints": {"budget_yuan": 40, "duration_minutes": 90, "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park", "bookstore"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个书店逛逛，沉浸在书的世界里", "emotion_tag": "curious", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "companions": "solo"},
         "expected_output": {"required_scene_types": ["bookstore"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想找个地方写日记", "emotion_tag": "reflective", "difficulty": "medium",
         "constraints": {"budget_yuan": 40, "duration_minutes": 90, "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "一个人想去看展", "emotion_tag": "cultural", "difficulty": "easy",
         "constraints": {"budget_yuan": 80, "duration_minutes": 120, "companions": "solo"},
         "expected_output": {"required_scene_types": ["museum"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想找个公园坐着听音乐", "emotion_tag": "serene", "difficulty": "easy",
         "constraints": {"budget_yuan": 0, "duration_minutes": 90, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想泡个spa放松一下", "emotion_tag": "indulgent", "difficulty": "medium",
         "constraints": {"budget_yuan": 300, "duration_minutes": 120, "companions": "solo", "queue_tolerance": "low"},
         "expected_output": {"required_scene_types": ["spa"], "min_emotion_fit_score": 0.7}},
        {"user_input": "想找个地方喝杯手冲咖啡，享受独处时光", "emotion_tag": "savoring", "difficulty": "easy",
         "constraints": {"budget_yuan": 60, "duration_minutes": 90, "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "心情一般，想出去走走但不想太累", "emotion_tag": "listless", "difficulty": "medium",
         "constraints": {"budget_yuan": 50, "duration_minutes": 60, "companions": "solo", "walking_preference": "minimal"},
         "expected_output": {"required_scene_types": ["park", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "一个人想找点灵感，看看艺术展", "emotion_tag": "inspired", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "companions": "solo"},
         "expected_output": {"required_scene_types": ["museum", "gallery"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想找个安静的河边坐坐", "emotion_tag": "tranquil", "difficulty": "easy",
         "constraints": {"budget_yuan": 0, "duration_minutes": 60, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "今天什么都不想做，就想找个舒服的地方待着", "emotion_tag": "idle", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 120, "companions": "solo", "walking_preference": "minimal"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想一个人吃个饭，享受下独处", "emotion_tag": "independent", "difficulty": "easy",
         "constraints": {"budget_yuan": 120, "duration_minutes": 90, "companions": "solo"},
         "expected_output": {"required_scene_types": ["restaurant", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个能看日落的地方", "emotion_tag": "romantic_self", "difficulty": "medium",
         "constraints": {"budget_yuan": 30, "duration_minutes": 60, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想一个人逛逛花市", "emotion_tag": "cheerful", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 90, "companions": "solo"},
         "expected_output": {"required_scene_types": ["market", "park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个小众的咖啡馆探索一下", "emotion_tag": "exploratory", "difficulty": "medium",
         "constraints": {"budget_yuan": 60, "duration_minutes": 120, "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个地方画画写生", "emotion_tag": "creative", "difficulty": "medium",
         "constraints": {"budget_yuan": 30, "duration_minutes": 150, "companions": "solo"},
         "expected_output": {"required_scene_types": ["park", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找个地方做瑜伽或者冥想", "emotion_tag": "zen", "difficulty": "hard",
         "constraints": {"budget_yuan": 100, "duration_minutes": 90, "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park", "spa"], "min_emotion_fit_score": 0.6}},
    ],
    "tourist_explore": [
        {"user_input": "第一次来深圳，想看看最有代表性的地方", "emotion_tag": "excited", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 300},
         "expected_output": {"required_scene_types": ["landmark", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "来深圳出差只有半天时间，想快速体验一下", "emotion_tag": "curious", "difficulty": "medium",
         "constraints": {"budget_yuan": 150, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["landmark"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想逛逛深圳的创意园区", "emotion_tag": "artistic", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["creative_park", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想吃地道的深圳美食", "emotion_tag": "foodie", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["restaurant", "market"], "min_emotion_fit_score": 0.5}},
        {"user_input": "带父母来深圳玩，想找适合老年人的路线", "emotion_tag": "filial", "difficulty": "hard",
         "constraints": {"budget_yuan": 300, "duration_minutes": 240, "walking_preference": "minimal", "companions": "family"},
         "expected_output": {"required_scene_types": ["park", "restaurant"], "forbidden_scene_types": ["bar"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想去深圳湾看海", "emotion_tag": "scenic", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 120},
         "expected_output": {"required_scene_types": ["park", "waterfront"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想逛华侨城和世界之窗", "emotion_tag": "adventurous", "difficulty": "medium",
         "constraints": {"budget_yuan": 300, "duration_minutes": 300},
         "expected_output": {"required_scene_types": ["landmark", "park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想看看深圳的科技感，华强北之类的", "emotion_tag": "tech_savvy", "difficulty": "medium",
         "constraints": {"budget_yuan": 200, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["market", "landmark"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找深圳适合拍照打卡的地方", "emotion_tag": "aesthetic", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["landmark", "park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想体验深圳的夜生活", "emotion_tag": "nocturnal", "difficulty": "medium",
         "constraints": {"budget_yuan": 300, "duration_minutes": 240},
         "expected_output": {"required_scene_types": ["bar", "restaurant"], "min_emotion_fit_score": 0.4}},
        {"user_input": "周末带孩子来深圳玩，想找亲子活动", "emotion_tag": "parental", "difficulty": "hard",
         "constraints": {"budget_yuan": 400, "duration_minutes": 300, "companions": "family"},
         "expected_output": {"required_scene_types": ["park", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想逛逛东门老街", "emotion_tag": "nostalgic", "difficulty": "easy",
         "constraints": {"budget_yuan": 150, "duration_minutes": 150},
         "expected_output": {"required_scene_types": ["market", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想找深圳最有文艺气息的地方", "emotion_tag": "literary", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["bookstore", "cafe", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想看看深圳的城中村文化", "emotion_tag": "explorer", "difficulty": "hard",
         "constraints": {"budget_yuan": 80, "duration_minutes": 120},
         "expected_output": {"required_scene_types": ["market", "restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "出差顺便逛逛，时间不多", "emotion_tag": "hurried", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 90},
         "expected_output": {"required_scene_types": ["landmark"], "min_emotion_fit_score": 0.4}},
        {"user_input": "想找个能看到深圳天际线的地方", "emotion_tag": "impressed", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 90},
         "expected_output": {"required_scene_types": ["landmark", "park"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想深入了解深圳的改革开放历史", "emotion_tag": "educational", "difficulty": "medium",
         "constraints": {"budget_yuan": 50, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["museum"], "min_emotion_fit_score": 0.6}},
        {"user_input": "想找深圳最有设计感的地方逛逛", "emotion_tag": "design_lover", "difficulty": "hard",
         "constraints": {"budget_yuan": 150, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["creative_park", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想在深圳找个小众景点避开人群", "emotion_tag": "off_beaten", "difficulty": "hard",
         "constraints": {"budget_yuan": 100, "duration_minutes": 180, "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["park"], "forbidden_scene_types": ["landmark"], "min_emotion_fit_score": 0.5}},
        {"user_input": "想逛逛深圳的购物中心", "emotion_tag": "shopper", "difficulty": "easy",
         "constraints": {"budget_yuan": 500, "duration_minutes": 180},
         "expected_output": {"required_scene_types": ["market", "restaurant"], "min_emotion_fit_score": 0.4}},
    ],
    "rainy_day": [
        {"user_input": "下雨了出不去，想找个室内的地方待着", "emotion_tag": "cooped_up", "difficulty": "easy",
         "constraints": {"budget_yuan": 80, "duration_minutes": 120, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["cafe", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨天心情有点闷，想找点有意思的室内活动", "emotion_tag": "restless", "difficulty": "medium",
         "constraints": {"budget_yuan": 150, "duration_minutes": 150, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["museum", "bookstore"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨天想找个暖暖的咖啡馆看书", "emotion_tag": "cozy", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 150, "weather": "rainy", "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe", "bookstore"], "min_emotion_fit_score": 0.6}},
        {"user_input": "大雨没法出门，但是好想出去走走", "emotion_tag": "frustrated", "difficulty": "medium",
         "constraints": {"budget_yuan": 60, "duration_minutes": 90, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["museum", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨天和朋友约了，想找能待很久的室内地方", "emotion_tag": "social", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 240, "weather": "rainy", "companions": "friends"},
         "expected_output": {"required_scene_types": ["restaurant", "cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨了不想堵车，就近找个地方坐坐", "emotion_tag": "pragmatic", "difficulty": "easy",
         "constraints": {"budget_yuan": 40, "duration_minutes": 60, "weather": "rainy", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "雨天想去做个spa", "emotion_tag": "pampering", "difficulty": "medium",
         "constraints": {"budget_yuan": 300, "duration_minutes": 120, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["spa"], "min_emotion_fit_score": 0.6}},
        {"user_input": "下雨天想找个有落地窗的地方看雨", "emotion_tag": "poetic", "difficulty": "hard",
         "constraints": {"budget_yuan": 60, "duration_minutes": 90, "weather": "rainy", "companions": "solo"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "雨天带孩子去博物馆", "emotion_tag": "educational", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 150, "weather": "rainy", "companions": "family"},
         "expected_output": {"required_scene_types": ["museum"], "min_emotion_fit_score": 0.6}},
        {"user_input": "下雨天想找室内的运动场所", "emotion_tag": "active", "difficulty": "medium",
         "constraints": {"budget_yuan": 150, "duration_minutes": 120, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["gym", "indoor_sports"], "min_emotion_fit_score": 0.4}},
        {"user_input": "想在雨天找个温暖的餐厅吃火锅", "emotion_tag": "comfort_seeking", "difficulty": "easy",
         "constraints": {"budget_yuan": 200, "duration_minutes": 120, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨了不能去公园了，想找个替代方案", "emotion_tag": "adapting", "difficulty": "medium",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["museum", "cafe", "bookstore"], "min_emotion_fit_score": 0.5}},
        {"user_input": "雨天想去看电影", "emotion_tag": "entertainment", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 150, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["cinema", "restaurant"], "min_emotion_fit_score": 0.4}},
        {"user_input": "下雨天特别想找个安静的地方冥想", "emotion_tag": "contemplative", "difficulty": "hard",
         "constraints": {"budget_yuan": 50, "duration_minutes": 60, "weather": "rainy", "companions": "solo", "queue_tolerance": "none"},
         "expected_output": {"required_scene_types": ["spa", "cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "下雨了约会计划泡汤了，想找个室内的约会地点", "emotion_tag": "resourceful", "difficulty": "medium",
         "constraints": {"budget_yuan": 250, "duration_minutes": 180, "weather": "rainy", "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant", "museum"], "min_emotion_fit_score": 0.5}},
        {"user_input": "雨天想找可以逛很久的书店", "emotion_tag": "bookworm", "difficulty": "easy",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "weather": "rainy", "companions": "solo"},
         "expected_output": {"required_scene_types": ["bookstore", "cafe"], "min_emotion_fit_score": 0.6}},
        {"user_input": "下雨天适合找个地方喝杯热巧克力", "emotion_tag": "warm", "difficulty": "easy",
         "constraints": {"budget_yuan": 50, "duration_minutes": 60, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["cafe"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下暴雨了被困在商场里了，想找个好去处", "emotion_tag": "stranded", "difficulty": "hard",
         "constraints": {"budget_yuan": 100, "duration_minutes": 120, "weather": "heavy_rain"},
         "expected_output": {"required_scene_types": ["cafe", "restaurant"], "min_emotion_fit_score": 0.4}},
        {"user_input": "雨天想去做手工DIY", "emotion_tag": "crafty", "difficulty": "medium",
         "constraints": {"budget_yuan": 200, "duration_minutes": 150, "weather": "rainy"},
         "expected_output": {"required_scene_types": ["creative_space"], "min_emotion_fit_score": 0.5}},
        {"user_input": "下雨天想找能看雨景的餐厅", "emotion_tag": "romantic_rain", "difficulty": "hard",
         "constraints": {"budget_yuan": 300, "duration_minutes": 120, "weather": "rainy", "companions": "couple"},
         "expected_output": {"required_scene_types": ["restaurant"], "min_emotion_fit_score": 0.6}},
    ],
}


def _generate_variations(
    scene_type: str,
    templates: list[dict],
    target_count: int = 20,
    seed: int = 42,
) -> list[dict]:
    """Expand templates to target count with slight variations."""
    rng = random.Random(seed)
    cases = []
    for i, tmpl in enumerate(templates):
        case_id = f"{scene_type.upper()}-{i + 1:03d}"
        case = {
            "id": case_id,
            "scene_type": scene_type,
            **tmpl,
        }
        cases.append(case)

    # If we need more, create variations
    suffix = 0
    while len(cases) < target_count:
        base = rng.choice(templates[:min(len(templates), target_count)])
        suffix += 1
        case_id = f"{scene_type.upper()}-{len(cases) + 1:03d}"
        # Slight variation in budget/duration
        constraints = dict(base.get("constraints", {}))
        if "budget_yuan" in constraints:
            constraints["budget_yuan"] = max(20, constraints["budget_yuan"] + rng.randint(-30, 30))
        if "duration_minutes" in constraints:
            constraints["duration_minutes"] = max(30, constraints["duration_minutes"] + rng.randint(-30, 30))
        case = {
            "id": case_id,
            "scene_type": scene_type,
            "user_input": base["user_input"],
            "emotion_tag": base["emotion_tag"],
            "difficulty": base["difficulty"],
            "constraints": constraints,
            "expected_output": base.get("expected_output", {}),
        }
        cases.append(case)

    return cases[:target_count]


def main(seed: int = 42) -> None:
    """Generate all benchmark case JSON files."""
    total = 0
    for scene_type, templates in _SCENE_TEMPLATES.items():
        scene_dir = _CASES_DIR / scene_type
        scene_dir.mkdir(parents=True, exist_ok=True)

        cases = _generate_variations(scene_type, templates, target_count=20, seed=seed)
        for case in cases:
            file_path = scene_dir / f"{case['id'].lower()}.json"
            file_path.write_text(
                json.dumps(case, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        total += len(cases)
        print(f"  {scene_type}: {len(cases)} cases generated")

    print(f"\nTotal: {total} benchmark cases generated at {_CASES_DIR}")


if __name__ == "__main__":
    seed = 42
    if "--seed" in sys.argv:
        idx = sys.argv.index("--seed")
        seed = int(sys.argv[idx + 1])
    main(seed)
