# -*- coding: utf-8 -*-
"""Seed data script for Emotion Space Map.

Run after Alembic migration 030. Populates:
- Atmosphere catalog (5 groups, sub-atmospheres)
- Scene-archetype bridge mappings
- Graph edge weights (emotion->need, need->scene, atmosphere->emotion)
- Scene atmosphere_requirements and need_dimensions
- Default scoring weights
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.atmosphere import Atmosphere
from app.models.discovery.scene_archetype_bridge import SceneArchetypeBridge
from app.models.discovery.emotion_space_edges import (
    AtmosphereEmotionEdge, EmotionNeedEdge, NeedSceneEdge,
)
from app.models.discovery.scene import Scene
from app.models.infra.scoring_weight_config import ScoringWeightConfig

ATMOSPHERES = [
    {"atmosphere_id": "safety_quiet", "group": "safety", "name_zh": "安静安全感",
     "name_en": "Quiet Safety", "valence_affinity": 0.6,
     "arousal_range": {"min": 0.1, "max": 0.3},
     "description": "物理和情感上的安全感，安静、低刺激的环境"},
    {"atmosphere_id": "safety_cozy", "group": "safety", "name_zh": "温暖舒适",
     "name_en": "Cozy Warmth", "valence_affinity": 0.7,
     "arousal_range": {"min": 0.1, "max": 0.4},
     "description": "温馨、包裹感的舒适空间"},
    {"atmosphere_id": "release_nature", "group": "release", "name_zh": "自然释放",
     "name_en": "Nature Release", "valence_affinity": 0.5,
     "arousal_range": {"min": 0.3, "max": 0.6},
     "description": "自然环境中释放压力"},
    {"atmosphere_id": "release_active", "group": "release", "name_zh": "运动释放",
     "name_en": "Active Release", "valence_affinity": 0.4,
     "arousal_range": {"min": 0.5, "max": 0.9},
     "description": "通过身体活动释放紧张"},
    {"atmosphere_id": "exploration_cultural", "group": "exploration", "name_zh": "文化探索",
     "name_en": "Cultural Exploration", "valence_affinity": 0.5,
     "arousal_range": {"min": 0.3, "max": 0.7},
     "description": "通过文化和艺术获得新鲜感"},
    {"atmosphere_id": "exploration_urban", "group": "exploration", "name_zh": "城市探索",
     "name_en": "Urban Exploration", "valence_affinity": 0.4,
     "arousal_range": {"min": 0.4, "max": 0.8},
     "description": "城市空间中的新鲜发现"},
    {"atmosphere_id": "connection_dining", "group": "connection", "name_zh": "美食连接",
     "name_en": "Dining Connection", "valence_affinity": 0.6,
     "arousal_range": {"min": 0.3, "max": 0.7},
     "description": "通过美食建立温暖连接"},
    {"atmosphere_id": "connection_social", "group": "connection", "name_zh": "社交连接",
     "name_en": "Social Connection", "valence_affinity": 0.5,
     "arousal_range": {"min": 0.4, "max": 0.8},
     "description": "在人群中感受归属感"},
    {"atmosphere_id": "observation_passive", "group": "observation", "name_zh": "静观体验",
     "name_en": "Passive Observation", "valence_affinity": 0.3,
     "arousal_range": {"min": 0.1, "max": 0.4},
     "description": "安静旁观，不需要参与"},
]

BRIDGE_MAPPINGS = [
    {"scene_id": "quiet_recovery", "archetype_id": "quiet_cafe", "coverage": 0.9, "mapping_type": "direct"},
    {"scene_id": "gentle_walk", "archetype_id": "slow_walk", "coverage": 0.85, "mapping_type": "direct"},
    {"scene_id": "photo_exploration", "archetype_id": "cultural_exploration", "coverage": 0.8, "mapping_type": "direct"},
    {"scene_id": "people_watching", "archetype_id": "social_hub", "coverage": 0.6, "mapping_type": "partial"},
    {"scene_id": "comfort_food", "archetype_id": "quiet_cafe", "coverage": 0.5, "mapping_type": "partial"},
    {"scene_id": "focus_session", "archetype_id": "quiet_cafe", "coverage": 0.7, "mapping_type": "direct"},
    {"scene_id": "urban_escape", "archetype_id": "active_outdoor", "coverage": 0.75, "mapping_type": "direct"},
]

EMOTION_NEED = [
    ("疲劳", "recovery", 0.9), ("疲劳", "exploration", 0.1),
    ("压力", "recovery", 0.7), ("压力", "release", 0.6),
    ("焦虑", "recovery", 0.8), ("焦虑", "release", 0.4),
    ("无聊", "exploration", 0.7), ("无聊", "connection", 0.4),
    ("孤独", "connection", 0.8), ("孤独", "recovery", 0.3),
    ("烦躁", "release", 0.8), ("烦躁", "recovery", 0.3),
    ("低落", "recovery", 0.7), ("低落", "connection", 0.4),
    ("兴奋", "exploration", 0.8), ("兴奋", "connection", 0.5),
    ("平静", "exploration", 0.3), ("平静", "recovery", 0.5),
    ("想透气", "release", 0.7), ("想透气", "exploration", 0.5),
    ("不想回家", "exploration", 0.6), ("不想回家", "connection", 0.5),
    ("想独处", "recovery", 0.8),
]

NEED_SCENE = [
    ("recovery", "quiet_recovery", 0.9), ("recovery", "comfort_food", 0.6),
    ("recovery", "focus_session", 0.5),
    ("exploration", "photo_exploration", 0.8), ("exploration", "urban_escape", 0.7),
    ("exploration", "gentle_walk", 0.6),
    ("connection", "people_watching", 0.7), ("connection", "comfort_food", 0.8),
    ("connection", "gentle_walk", 0.4),
    ("release", "gentle_walk", 0.8), ("release", "urban_escape", 0.7),
    ("release", "photo_exploration", 0.4),
]

ATMOSPHERE_EMOTION = [
    ("safety_quiet", "疲劳", 0.9, "soothes"), ("safety_quiet", "焦虑", 0.7, "soothes"),
    ("safety_cozy", "低落", 0.8, "soothes"), ("safety_cozy", "孤独", 0.6, "soothes"),
    ("release_nature", "压力", 0.8, "soothes"), ("release_nature", "烦躁", 0.7, "soothes"),
    ("release_active", "烦躁", 0.9, "soothes"), ("release_active", "压力", 0.7, "soothes"),
    ("exploration_cultural", "无聊", 0.8, "soothes"), ("exploration_cultural", "兴奋", 0.6, "amplifies"),
    ("exploration_urban", "无聊", 0.7, "soothes"), ("exploration_urban", "想透气", 0.6, "soothes"),
    ("connection_dining", "孤独", 0.8, "soothes"), ("connection_dining", "低落", 0.6, "soothes"),
    ("connection_social", "孤独", 0.9, "soothes"), ("connection_social", "兴奋", 0.5, "amplifies"),
    ("observation_passive", "平静", 0.7, "amplifies"), ("observation_passive", "想独处", 0.8, "soothes"),
]

SCENE_UPDATES = {
    "quiet_recovery": {"atmosphere_requirements": ["safety", "observation"],
                       "need_dimensions": {"recovery": 0.9, "exploration": 0.1, "connection": 0.0, "release": 0.0}},
    "gentle_walk": {"atmosphere_requirements": ["release", "observation"],
                    "need_dimensions": {"recovery": 0.4, "exploration": 0.3, "connection": 0.1, "release": 0.5}},
    "photo_exploration": {"atmosphere_requirements": ["exploration", "connection"],
                          "need_dimensions": {"recovery": 0.1, "exploration": 0.8, "connection": 0.2, "release": 0.1}},
    "people_watching": {"atmosphere_requirements": ["observation", "connection"],
                        "need_dimensions": {"recovery": 0.2, "exploration": 0.2, "connection": 0.6, "release": 0.1}},
    "comfort_food": {"atmosphere_requirements": ["safety", "connection"],
                     "need_dimensions": {"recovery": 0.6, "exploration": 0.1, "connection": 0.5, "release": 0.0}},
    "focus_session": {"atmosphere_requirements": ["safety"],
                      "need_dimensions": {"recovery": 0.7, "exploration": 0.1, "connection": 0.0, "release": 0.0}},
    "urban_escape": {"atmosphere_requirements": ["release", "exploration"],
                     "need_dimensions": {"recovery": 0.2, "exploration": 0.6, "connection": 0.1, "release": 0.5}},
}

DEFAULT_SCORING_WEIGHTS = {
    "affinity": 0.25, "need_match": 0.20, "atmosphere_fit": 0.15,
    "preference": 0.15, "popularity": 0.10, "freshness": 0.10,
}


async def seed(session: AsyncSession) -> None:
    """Populate Emotion Space Map seed data."""

    # 1. Atmospheres
    existing = (await session.execute(select(Atmosphere).limit(1))).scalar_one_or_none()
    if not existing:
        for a in ATMOSPHERES:
            session.add(Atmosphere(**a))
        await session.flush()
        print(f"Seeded {len(ATMOSPHERES)} atmospheres")
    else:
        print("Atmospheres already seeded, skipping")

    # 2. Bridge mappings
    existing_b = (await session.execute(select(SceneArchetypeBridge).limit(1))).scalar_one_or_none()
    if not existing_b:
        for m in BRIDGE_MAPPINGS:
            session.add(SceneArchetypeBridge(**m))
        await session.flush()
        print(f"Seeded {len(BRIDGE_MAPPINGS)} bridge mappings")

    # 3. Emotion-need edges
    existing_ene = (await session.execute(select(EmotionNeedEdge).limit(1))).scalar_one_or_none()
    if not existing_ene:
        for tag, need, w in EMOTION_NEED:
            session.add(EmotionNeedEdge(emotion_tag=tag, need_type=need, weight=w))
        await session.flush()
        print(f"Seeded {len(EMOTION_NEED)} emotion-need edges")

    # 4. Need-scene edges
    existing_nse = (await session.execute(select(NeedSceneEdge).limit(1))).scalar_one_or_none()
    if not existing_nse:
        for need, scene, w in NEED_SCENE:
            session.add(NeedSceneEdge(need_type=need, scene_id=scene, weight=w))
        await session.flush()
        print(f"Seeded {len(NEED_SCENE)} need-scene edges")

    # 5. Atmosphere-emotion edges
    existing_aee = (await session.execute(select(AtmosphereEmotionEdge).limit(1))).scalar_one_or_none()
    if not existing_aee:
        for atm, tag, w, d in ATMOSPHERE_EMOTION:
            session.add(AtmosphereEmotionEdge(atmosphere_id=atm, emotion_tag=tag, weight=w, direction=d))
        await session.flush()
        print(f"Seeded {len(ATMOSPHERE_EMOTION)} atmosphere-emotion edges")

    # 6. Scene updates
    for scene_id, updates in SCENE_UPDATES.items():
        scene = (await session.execute(
            select(Scene).where(Scene.scene_id == scene_id)
        )).scalar_one_or_none()
        if scene and scene.atmosphere_requirements is None:
            scene.atmosphere_requirements = updates["atmosphere_requirements"]
            scene.need_dimensions = updates["need_dimensions"]
    await session.flush()
    print("Updated scene atmosphere_requirements and need_dimensions")

    # 7. Scoring weight config
    existing_sw = (await session.execute(select(ScoringWeightConfig).limit(1))).scalar_one_or_none()
    if not existing_sw:
        for dim, w in DEFAULT_SCORING_WEIGHTS.items():
            session.add(ScoringWeightConfig(dimension=dim, weight=w, min_bound=0.05, max_bound=0.40))
        await session.flush()
        print("Seeded scoring weight config")

    await session.commit()
    print("Seed complete!")
