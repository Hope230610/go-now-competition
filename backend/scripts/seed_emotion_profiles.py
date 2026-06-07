"""Seed Emotion Space Map — batch generate place_emotion_profiles.

Scans seed POIs from place_scenes, generates emotion + recovery scores
via LLM (with category fallback), and upserts into place_emotion_profiles.

Usage:
    python -m scripts.seed_emotion_profiles [--city 上海] [--dry-run] [--batch-size 10] [--concurrency 2] [--force]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, and_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.discovery.place import Place
from app.models.discovery.place_scene import PlaceScene
from app.models.route import PlaceEmotionProfile, UGCFeature
from app.ai.client import GeminiClient
from app.ai.parser import _extract_json

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parents[1] / "app" / "prompts" / "emotion_profile_generation.txt"

# Category-based fallback when LLM fails
_CATEGORY_EMOTION_DEFAULTS: dict[str, dict] = {
    "cafe": {
        "emotion_scores": {"quiet": 0.7, "social": 0.4, "recovery": 0.7, "novelty": 0.3, "energy": 0.2, "nature": 0.1, "foodie": 0.6, "creative": 0.5},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["quiet_cafe"],
    },
    "park": {
        "emotion_scores": {"quiet": 0.8, "social": 0.3, "recovery": 0.8, "novelty": 0.4, "energy": 0.3, "nature": 0.9, "foodie": 0.1, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.8, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.8, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["park_bench", "nature_trail"],
    },
    "restaurant": {
        "emotion_scores": {"quiet": 0.3, "social": 0.7, "recovery": 0.4, "novelty": 0.5, "energy": 0.5, "nature": 0.1, "foodie": 0.9, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.3, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.4, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["market"],
    },
    "bookstore": {
        "emotion_scores": {"quiet": 0.85, "social": 0.2, "recovery": 0.7, "novelty": 0.6, "energy": 0.15, "nature": 0.1, "foodie": 0.1, "creative": 0.8},
        "recovery_scores": {"RESTORE_ENERGY": 0.6, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.6},
        "scene_tags": ["bookstore"],
    },
    "museum": {
        "emotion_scores": {"quiet": 0.75, "social": 0.3, "recovery": 0.6, "novelty": 0.7, "energy": 0.2, "nature": 0.2, "foodie": 0.1, "creative": 0.8},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.7, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.7},
        "scene_tags": ["art_space"],
    },
    "spa": {
        "emotion_scores": {"quiet": 0.9, "social": 0.2, "recovery": 0.9, "novelty": 0.2, "energy": 0.1, "nature": 0.3, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.9, "REDUCE_STIMULATION": 0.95, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.9, "SEEK_NOVELTY": 0.2},
        "scene_tags": ["spa"],
    },
    "viewpoint": {
        "emotion_scores": {"quiet": 0.4, "social": 0.5, "recovery": 0.5, "novelty": 0.7, "energy": 0.5, "nature": 0.6, "foodie": 0.2, "creative": 0.4},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.4, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.7},
        "scene_tags": ["viewpoint"],
    },
    "indie_shop": {
        "emotion_scores": {"quiet": 0.4, "social": 0.5, "recovery": 0.4, "novelty": 0.8, "energy": 0.5, "nature": 0.2, "foodie": 0.3, "creative": 0.8},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.3, "LIGHT_SOCIAL": 0.6, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["indie_shop"],
    },
    "market": {
        "emotion_scores": {"quiet": 0.2, "social": 0.7, "recovery": 0.4, "novelty": 0.7, "energy": 0.7, "nature": 0.1, "foodie": 0.9, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.2, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.7},
        "scene_tags": ["market"],
    },
    "nature_trail": {
        "emotion_scores": {"quiet": 0.7, "social": 0.2, "recovery": 0.9, "novelty": 0.5, "energy": 0.4, "nature": 0.95, "foodie": 0.1, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.85, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["nature_trail"],
    },
    "community_space": {
        "emotion_scores": {"quiet": 0.5, "social": 0.6, "recovery": 0.5, "novelty": 0.3, "energy": 0.4, "nature": 0.2, "foodie": 0.2, "creative": 0.5},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.5, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["community_space"],
    },
    "open_square": {
        "emotion_scores": {"quiet": 0.2, "social": 0.7, "recovery": 0.3, "novelty": 0.6, "energy": 0.6, "nature": 0.3, "foodie": 0.4, "creative": 0.4},
        "recovery_scores": {"RESTORE_ENERGY": 0.3, "REDUCE_STIMULATION": 0.2, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.4, "SEEK_NOVELTY": 0.6},
        "scene_tags": ["open_square"],
    },
    "river_walk": {
        "emotion_scores": {"quiet": 0.6, "social": 0.3, "recovery": 0.8, "novelty": 0.4, "energy": 0.3, "nature": 0.8, "foodie": 0.2, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.8, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["river_walk"],
    },
}

_DEFAULT_EMOTION_FALLBACK = {
    "emotion_scores": {"quiet": 0.5, "social": 0.5, "recovery": 0.5, "novelty": 0.5, "energy": 0.5, "nature": 0.5, "foodie": 0.5, "creative": 0.5},
    "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.5, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.5},
    "scene_tags": [],
}

DEFAULT_BATCH_SIZE = 10
DEFAULT_CONCURRENCY = 2
BATCH_INTERVAL = 5

# Rule-based emotion profiles for all seed POIs (40+ Shanghai locations).
# Used with --rule-only to seed profiles without LLM calls.
RULE_BASED_PROFILES: dict[str, dict] = {
    # quiet_cafe
    "街角咖啡店": {
        "emotion_scores": {"quiet": 0.8, "social": 0.3, "recovery": 0.75, "novelty": 0.3, "energy": 0.2, "nature": 0.1, "foodie": 0.6, "creative": 0.5},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.85, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["quiet_cafe"],
    },
    "河畔咖啡": {
        "emotion_scores": {"quiet": 0.85, "social": 0.3, "recovery": 0.7, "novelty": 0.3, "energy": 0.15, "nature": 0.4, "foodie": 0.6, "creative": 0.4},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.85, "LIGHT_SOCIAL": 0.4, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["quiet_cafe"],
    },
    "独立书店": {
        "emotion_scores": {"quiet": 0.9, "social": 0.15, "recovery": 0.8, "novelty": 0.5, "energy": 0.1, "nature": 0.1, "foodie": 0.2, "creative": 0.8},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.75, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["quiet_cafe", "bookstore"],
    },
    "城市书房": {
        "emotion_scores": {"quiet": 0.9, "social": 0.1, "recovery": 0.8, "novelty": 0.4, "energy": 0.1, "nature": 0.05, "foodie": 0.1, "creative": 0.7},
        "recovery_scores": {"RESTORE_ENERGY": 0.65, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.15, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["quiet_cafe", "bookstore"],
    },
    "浦东安静咖啡": {
        "emotion_scores": {"quiet": 0.8, "social": 0.3, "recovery": 0.7, "novelty": 0.25, "energy": 0.2, "nature": 0.1, "foodie": 0.55, "creative": 0.45},
        "recovery_scores": {"RESTORE_ENERGY": 0.65, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.45, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.25},
        "scene_tags": ["quiet_cafe"],
    },
    # park_bench
    "社区公园长椅": {
        "emotion_scores": {"quiet": 0.75, "social": 0.2, "recovery": 0.7, "novelty": 0.3, "energy": 0.2, "nature": 0.7, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.25, "RELEASE_PRESSURE": 0.75, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["park_bench"],
    },
    "城市绿地": {
        "emotion_scores": {"quiet": 0.7, "social": 0.25, "recovery": 0.65, "novelty": 0.3, "energy": 0.25, "nature": 0.75, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.65, "REDUCE_STIMULATION": 0.75, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["park_bench"],
    },
    "植物园": {
        "emotion_scores": {"quiet": 0.8, "social": 0.2, "recovery": 0.85, "novelty": 0.5, "energy": 0.2, "nature": 0.95, "foodie": 0.1, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.85, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["park_bench", "nature_trail"],
    },
    "徐汇公园绿地": {
        "emotion_scores": {"quiet": 0.7, "social": 0.25, "recovery": 0.7, "novelty": 0.3, "energy": 0.2, "nature": 0.8, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.25, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["park_bench"],
    },
    "长宁绿道长椅": {
        "emotion_scores": {"quiet": 0.7, "social": 0.2, "recovery": 0.65, "novelty": 0.3, "energy": 0.25, "nature": 0.7, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.65, "REDUCE_STIMULATION": 0.75, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["park_bench"],
    },
    # bookstore
    "静安图书馆": {
        "emotion_scores": {"quiet": 0.9, "social": 0.15, "recovery": 0.75, "novelty": 0.4, "energy": 0.1, "nature": 0.05, "foodie": 0.05, "creative": 0.7},
        "recovery_scores": {"RESTORE_ENERGY": 0.65, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.7, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["bookstore"],
    },
    # river_walk
    "滨江步道": {
        "emotion_scores": {"quiet": 0.6, "social": 0.3, "recovery": 0.8, "novelty": 0.4, "energy": 0.3, "nature": 0.85, "foodie": 0.1, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.75, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["river_walk"],
    },
    "苏州河滨河步道": {
        "emotion_scores": {"quiet": 0.65, "social": 0.25, "recovery": 0.75, "novelty": 0.35, "energy": 0.25, "nature": 0.8, "foodie": 0.1, "creative": 0.25},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.8, "LIGHT_SOCIAL": 0.25, "RELEASE_PRESSURE": 0.8, "SEEK_NOVELTY": 0.35},
        "scene_tags": ["river_walk"],
    },
    "陆家嘴滨江": {
        "emotion_scores": {"quiet": 0.5, "social": 0.4, "recovery": 0.65, "novelty": 0.5, "energy": 0.35, "nature": 0.7, "foodie": 0.2, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.6, "REDUCE_STIMULATION": 0.55, "LIGHT_SOCIAL": 0.4, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["river_walk"],
    },
    # viewpoint
    "外滩观景平台": {
        "emotion_scores": {"quiet": 0.3, "social": 0.6, "recovery": 0.5, "novelty": 0.7, "energy": 0.5, "nature": 0.5, "foodie": 0.2, "creative": 0.4},
        "recovery_scores": {"RESTORE_ENERGY": 0.45, "REDUCE_STIMULATION": 0.3, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.7},
        "scene_tags": ["viewpoint"],
    },
    "环球金融中心观光厅": {
        "emotion_scores": {"quiet": 0.5, "social": 0.4, "recovery": 0.5, "novelty": 0.75, "energy": 0.4, "nature": 0.5, "foodie": 0.2, "creative": 0.5},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.45, "LIGHT_SOCIAL": 0.4, "RELEASE_PRESSURE": 0.55, "SEEK_NOVELTY": 0.75},
        "scene_tags": ["viewpoint"],
    },
    "北外滩观景平台": {
        "emotion_scores": {"quiet": 0.5, "social": 0.45, "recovery": 0.6, "novelty": 0.65, "energy": 0.4, "nature": 0.6, "foodie": 0.2, "creative": 0.4},
        "recovery_scores": {"RESTORE_ENERGY": 0.55, "REDUCE_STIMULATION": 0.5, "LIGHT_SOCIAL": 0.45, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.65},
        "scene_tags": ["viewpoint"],
    },
    # art_space
    "艺术展览馆": {
        "emotion_scores": {"quiet": 0.7, "social": 0.3, "recovery": 0.65, "novelty": 0.75, "energy": 0.2, "nature": 0.15, "foodie": 0.1, "creative": 0.85},
        "recovery_scores": {"RESTORE_ENERGY": 0.55, "REDUCE_STIMULATION": 0.7, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.75},
        "scene_tags": ["art_space"],
    },
    "西岸美术馆": {
        "emotion_scores": {"quiet": 0.75, "social": 0.3, "recovery": 0.7, "novelty": 0.8, "energy": 0.2, "nature": 0.25, "foodie": 0.1, "creative": 0.9},
        "recovery_scores": {"RESTORE_ENERGY": 0.6, "REDUCE_STIMULATION": 0.75, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["art_space"],
    },
    "M50创意园区": {
        "emotion_scores": {"quiet": 0.6, "social": 0.4, "recovery": 0.55, "novelty": 0.8, "energy": 0.4, "nature": 0.2, "foodie": 0.25, "creative": 0.85},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.55, "LIGHT_SOCIAL": 0.45, "RELEASE_PRESSURE": 0.55, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["art_space", "indie_shop"],
    },
    # indie_shop
    "市集广场": {
        "emotion_scores": {"quiet": 0.3, "social": 0.6, "recovery": 0.45, "novelty": 0.8, "energy": 0.55, "nature": 0.25, "foodie": 0.5, "creative": 0.75},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.3, "LIGHT_SOCIAL": 0.6, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["indie_shop"],
    },
    "安福路独立小店": {
        "emotion_scores": {"quiet": 0.5, "social": 0.45, "recovery": 0.5, "novelty": 0.8, "energy": 0.4, "nature": 0.2, "foodie": 0.35, "creative": 0.8},
        "recovery_scores": {"RESTORE_ENERGY": 0.45, "REDUCE_STIMULATION": 0.45, "LIGHT_SOCIAL": 0.55, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["indie_shop"],
    },
    "愚园路创意街区": {
        "emotion_scores": {"quiet": 0.5, "social": 0.4, "recovery": 0.5, "novelty": 0.75, "energy": 0.4, "nature": 0.3, "foodie": 0.3, "creative": 0.75},
        "recovery_scores": {"RESTORE_ENERGY": 0.45, "REDUCE_STIMULATION": 0.5, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.75},
        "scene_tags": ["indie_shop"],
    },
    # market
    "网红奶茶店": {
        "emotion_scores": {"quiet": 0.15, "social": 0.7, "recovery": 0.35, "novelty": 0.6, "energy": 0.65, "nature": 0.05, "foodie": 0.85, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.35, "REDUCE_STIMULATION": 0.15, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.4, "SEEK_NOVELTY": 0.6},
        "scene_tags": ["market"],
    },
    "深夜食堂": {
        "emotion_scores": {"quiet": 0.4, "social": 0.5, "recovery": 0.6, "novelty": 0.5, "energy": 0.35, "nature": 0.05, "foodie": 0.85, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.55, "REDUCE_STIMULATION": 0.55, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.6, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["market", "comfort_food"],
    },
    "昌里路夜市": {
        "emotion_scores": {"quiet": 0.1, "social": 0.8, "recovery": 0.35, "novelty": 0.8, "energy": 0.75, "nature": 0.05, "foodie": 0.9, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.35, "REDUCE_STIMULATION": 0.1, "LIGHT_SOCIAL": 0.75, "RELEASE_PRESSURE": 0.45, "SEEK_NOVELTY": 0.8},
        "scene_tags": ["market"],
    },
    "黄河路美食街": {
        "emotion_scores": {"quiet": 0.1, "social": 0.75, "recovery": 0.35, "novelty": 0.7, "energy": 0.7, "nature": 0.05, "foodie": 0.9, "creative": 0.25},
        "recovery_scores": {"RESTORE_ENERGY": 0.35, "REDUCE_STIMULATION": 0.1, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.4, "SEEK_NOVELTY": 0.7},
        "scene_tags": ["market"],
    },
    # nature_trail
    "城市骑行道": {
        "emotion_scores": {"quiet": 0.55, "social": 0.25, "recovery": 0.8, "novelty": 0.5, "energy": 0.5, "nature": 0.85, "foodie": 0.1, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.8, "REDUCE_STIMULATION": 0.75, "LIGHT_SOCIAL": 0.25, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["nature_trail"],
    },
    "世纪公园绿道": {
        "emotion_scores": {"quiet": 0.7, "social": 0.2, "recovery": 0.85, "novelty": 0.45, "energy": 0.3, "nature": 0.95, "foodie": 0.1, "creative": 0.25},
        "recovery_scores": {"RESTORE_ENERGY": 0.85, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.45},
        "scene_tags": ["nature_trail"],
    },
    "共青森林公园步道": {
        "emotion_scores": {"quiet": 0.8, "social": 0.15, "recovery": 0.9, "novelty": 0.5, "energy": 0.3, "nature": 0.95, "foodie": 0.1, "creative": 0.25},
        "recovery_scores": {"RESTORE_ENERGY": 0.9, "REDUCE_STIMULATION": 0.9, "LIGHT_SOCIAL": 0.15, "RELEASE_PRESSURE": 0.9, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["nature_trail"],
    },
    # spa
    "静安SPA馆": {
        "emotion_scores": {"quiet": 0.9, "social": 0.15, "recovery": 0.95, "novelty": 0.2, "energy": 0.1, "nature": 0.25, "foodie": 0.1, "creative": 0.15},
        "recovery_scores": {"RESTORE_ENERGY": 0.95, "REDUCE_STIMULATION": 0.95, "LIGHT_SOCIAL": 0.15, "RELEASE_PRESSURE": 0.95, "SEEK_NOVELTY": 0.2},
        "scene_tags": ["spa"],
    },
    "汤连得温泉": {
        "emotion_scores": {"quiet": 0.75, "social": 0.3, "recovery": 0.9, "novelty": 0.35, "energy": 0.15, "nature": 0.4, "foodie": 0.15, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.9, "REDUCE_STIMULATION": 0.85, "LIGHT_SOCIAL": 0.3, "RELEASE_PRESSURE": 0.9, "SEEK_NOVELTY": 0.35},
        "scene_tags": ["spa"],
    },
    # community_space
    "社区活动中心": {
        "emotion_scores": {"quiet": 0.45, "social": 0.6, "recovery": 0.5, "novelty": 0.3, "energy": 0.4, "nature": 0.15, "foodie": 0.2, "creative": 0.45},
        "recovery_scores": {"RESTORE_ENERGY": 0.45, "REDUCE_STIMULATION": 0.45, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["community_space"],
    },
    "徐汇共享办公空间": {
        "emotion_scores": {"quiet": 0.7, "social": 0.4, "recovery": 0.5, "novelty": 0.3, "energy": 0.35, "nature": 0.1, "foodie": 0.15, "creative": 0.6},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.65, "LIGHT_SOCIAL": 0.45, "RELEASE_PRESSURE": 0.55, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["community_space"],
    },
    "浦东社区图书馆": {
        "emotion_scores": {"quiet": 0.85, "social": 0.15, "recovery": 0.7, "novelty": 0.3, "energy": 0.1, "nature": 0.1, "foodie": 0.05, "creative": 0.6},
        "recovery_scores": {"RESTORE_ENERGY": 0.6, "REDUCE_STIMULATION": 0.85, "LIGHT_SOCIAL": 0.15, "RELEASE_PRESSURE": 0.65, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["community_space", "bookstore"],
    },
    # open_square
    "南京路步行街": {
        "emotion_scores": {"quiet": 0.1, "social": 0.8, "recovery": 0.25, "novelty": 0.65, "energy": 0.7, "nature": 0.1, "foodie": 0.4, "creative": 0.35},
        "recovery_scores": {"RESTORE_ENERGY": 0.25, "REDUCE_STIMULATION": 0.1, "LIGHT_SOCIAL": 0.8, "RELEASE_PRESSURE": 0.35, "SEEK_NOVELTY": 0.65},
        "scene_tags": ["open_square"],
    },
    "人民广场": {
        "emotion_scores": {"quiet": 0.25, "social": 0.65, "recovery": 0.35, "novelty": 0.5, "energy": 0.55, "nature": 0.3, "foodie": 0.3, "creative": 0.35},
        "recovery_scores": {"RESTORE_ENERGY": 0.3, "REDUCE_STIMULATION": 0.25, "LIGHT_SOCIAL": 0.65, "RELEASE_PRESSURE": 0.4, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["open_square"],
    },
    "新天地广场": {
        "emotion_scores": {"quiet": 0.35, "social": 0.6, "recovery": 0.45, "novelty": 0.65, "energy": 0.5, "nature": 0.2, "foodie": 0.5, "creative": 0.6},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.35, "LIGHT_SOCIAL": 0.6, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.65},
        "scene_tags": ["open_square"],
    },
    # Additional existing POIs from seed_places.py
    "购物中心中庭": {
        "emotion_scores": {"quiet": 0.2, "social": 0.7, "recovery": 0.35, "novelty": 0.5, "energy": 0.55, "nature": 0.05, "foodie": 0.3, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.3, "REDUCE_STIMULATION": 0.2, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.35, "SEEK_NOVELTY": 0.5},
        "scene_tags": ["people_watching"],
    },
    "面包房": {
        "emotion_scores": {"quiet": 0.45, "social": 0.4, "recovery": 0.5, "novelty": 0.35, "energy": 0.3, "nature": 0.05, "foodie": 0.8, "creative": 0.3},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.45, "LIGHT_SOCIAL": 0.4, "RELEASE_PRESSURE": 0.55, "SEEK_NOVELTY": 0.35},
        "scene_tags": ["comfort_food"],
    },
    "甜品店": {
        "emotion_scores": {"quiet": 0.4, "social": 0.45, "recovery": 0.55, "novelty": 0.45, "energy": 0.3, "nature": 0.05, "foodie": 0.9, "creative": 0.35},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.4, "LIGHT_SOCIAL": 0.45, "RELEASE_PRESSURE": 0.55, "SEEK_NOVELTY": 0.45},
        "scene_tags": ["comfort_food"],
    },
    "老字号面馆": {
        "emotion_scores": {"quiet": 0.35, "social": 0.5, "recovery": 0.5, "novelty": 0.4, "energy": 0.35, "nature": 0.05, "foodie": 0.85, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.5, "REDUCE_STIMULATION": 0.35, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["comfort_food"],
    },
    "河边跑道": {
        "emotion_scores": {"quiet": 0.55, "social": 0.2, "recovery": 0.8, "novelty": 0.4, "energy": 0.5, "nature": 0.8, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.8, "REDUCE_STIMULATION": 0.7, "LIGHT_SOCIAL": 0.2, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.4},
        "scene_tags": ["nature_trail"],
    },
    "健身房": {
        "emotion_scores": {"quiet": 0.2, "social": 0.5, "recovery": 0.6, "novelty": 0.3, "energy": 0.8, "nature": 0.05, "foodie": 0.1, "creative": 0.2},
        "recovery_scores": {"RESTORE_ENERGY": 0.6, "REDUCE_STIMULATION": 0.2, "LIGHT_SOCIAL": 0.5, "RELEASE_PRESSURE": 0.85, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["urban_escape"],
    },
    "游泳馆": {
        "emotion_scores": {"quiet": 0.4, "social": 0.35, "recovery": 0.7, "novelty": 0.3, "energy": 0.6, "nature": 0.3, "foodie": 0.1, "creative": 0.15},
        "recovery_scores": {"RESTORE_ENERGY": 0.7, "REDUCE_STIMULATION": 0.65, "LIGHT_SOCIAL": 0.35, "RELEASE_PRESSURE": 0.8, "SEEK_NOVELTY": 0.3},
        "scene_tags": ["urban_escape"],
    },
    "社区篮球场": {
        "emotion_scores": {"quiet": 0.15, "social": 0.7, "recovery": 0.55, "novelty": 0.35, "energy": 0.8, "nature": 0.4, "foodie": 0.1, "creative": 0.15},
        "recovery_scores": {"RESTORE_ENERGY": 0.55, "REDUCE_STIMULATION": 0.15, "LIGHT_SOCIAL": 0.7, "RELEASE_PRESSURE": 0.8, "SEEK_NOVELTY": 0.35},
        "scene_tags": ["urban_escape"],
    },
    "桌游吧": {
        "emotion_scores": {"quiet": 0.2, "social": 0.75, "recovery": 0.45, "novelty": 0.6, "energy": 0.6, "nature": 0.05, "foodie": 0.2, "creative": 0.5},
        "recovery_scores": {"RESTORE_ENERGY": 0.4, "REDUCE_STIMULATION": 0.2, "LIGHT_SOCIAL": 0.8, "RELEASE_PRESSURE": 0.5, "SEEK_NOVELTY": 0.6},
        "scene_tags": ["people_watching"],
    },
}


async def seed_rule_based_profiles(session) -> dict:
    """Seed all POIs with rule-based emotion profiles (no LLM calls).

    Returns {"upserted": N, "skipped": M} dict.
    """
    from sqlalchemy import select as sa_select

    result = await session.execute(sa_select(Place.id, Place.name, Place.city))
    place_rows = result.all()
    name_to_id = {row.name: row.id for row in place_rows}

    upserted = 0
    skipped = 0
    for place_name, profile in RULE_BASED_PROFILES.items():
        place_id = name_to_id.get(place_name)
        if place_id is None:
            skipped += 1
            continue

        insert_stmt = (
            pg_insert(PlaceEmotionProfile)
            .values(
                place_id=str(place_id),
                emotion_scores=profile["emotion_scores"],
                recovery_scores=profile["recovery_scores"],
                scene_tags=profile["scene_tags"],
                source="rule_based",
                confidence=0.8,
            )
            .on_conflict_do_update(
                constraint="uq_place_emotion_profiles_place_id",
                set_={
                    "emotion_scores": profile["emotion_scores"],
                    "recovery_scores": profile["recovery_scores"],
                    "scene_tags": profile["scene_tags"],
                    "source": "rule_based",
                    "confidence": 0.8,
                    "updated_at": "NOW()",
                },
            )
        )
        await session.execute(insert_stmt)
        upserted += 1

    await session.commit()
    logger.info("Rule-based profiles: %d upserted, %d skipped (place not found)", upserted, skipped)
    return {"upserted": upserted, "skipped": skipped}


def _get_category_fallback(poi_type: str) -> dict:
    """Get category-based fallback emotion profile."""
    poi_lower = poi_type.lower()
    for key, defaults in _CATEGORY_EMOTION_DEFAULTS.items():
        if key in poi_lower:
            return defaults
    return _DEFAULT_EMOTION_FALLBACK


def _merge_ugc_context(ugc_features: UGCFeature | None) -> str:
    """Format UGC features as context string for the LLM prompt."""
    if ugc_features is None:
        return "无UGC数据"

    return (
        f"quiet_score={ugc_features.quiet_score}, "
        f"crowd_score={ugc_features.crowd_score}, "
        f"wait_risk={ugc_features.wait_risk}, "
        f"solo_friendly={ugc_features.solo_friendly}, "
        f"date_friendly={ugc_features.date_friendly}, "
        f"recovery_value={ugc_features.recovery_value}, "
        f"noise_level={getattr(ugc_features, 'noise_level', 0.5)}"
    )


async def _generate_emotion_profile(
    client: GeminiClient,
    prompt_template: str,
    poi_name: str,
    poi_type: str,
    scene_tags: list[str],
    ugc_features: UGCFeature | None,
) -> dict:
    """Generate emotion profile via LLM."""
    ugc_context = _merge_ugc_context(ugc_features)
    tags_str = ", ".join(scene_tags) if scene_tags else "无"

    prompt = prompt_template.format(
        poi_name=poi_name,
        poi_type=poi_type,
        scene_tags=tags_str,
        ugc_features=ugc_context,
    )

    raw = await client.generate_raw(prompt)
    data = _extract_json(raw)

    return {
        "emotion_scores": data.get("emotion_scores", _DEFAULT_EMOTION_FALLBACK["emotion_scores"]),
        "recovery_scores": data.get("recovery_scores", _DEFAULT_EMOTION_FALLBACK["recovery_scores"]),
        "scene_tags": data.get("scene_tags", []),
    }


async def main():
    parser = argparse.ArgumentParser(description="Seed Emotion Space Map")
    parser.add_argument("--city", type=str, default=None, help="Only process POIs in this city")
    parser.add_argument("--dry-run", action="store_true", help="Preview without LLM calls or DB writes")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE, help="Batch size")
    parser.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY, help="Concurrent LLM calls")
    parser.add_argument("--force", action="store_true", help="Overwrite existing emotion profiles")
    parser.add_argument("--rule-only", action="store_true", help="Use rule-based profiles only (no LLM calls)")
    args = parser.parse_args()

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # --rule-only: fast path using hardcoded profiles, no LLM needed
    if args.rule_only:
        async with async_session() as session:
            result = await seed_rule_based_profiles(session)
        await engine.dispose()
        return

    prompt_template = PROMPT_PATH.read_text(encoding="utf-8")
    client = GeminiClient()
    semaphore = asyncio.Semaphore(args.concurrency)

    async with async_session() as session:
        # Query seed POIs with optional city filter
        stmt = (
            select(Place, PlaceScene)
            .join(PlaceScene, PlaceScene.place_id == Place.id)
            .where(PlaceScene.source == "seed")
        )
        if args.city:
            stmt = stmt.where(Place.city == args.city)

        result = await session.execute(stmt)
        rows = result.all()

        if not rows:
            logger.info("No seed POIs found%s", f" for city={args.city}" if args.city else "")
            return

        logger.info("Found %d seed POI-scene associations", len(rows))

        # Group by place_id to get unique POIs
        unique_places: dict[int, tuple[Place, list[str]]] = {}
        for place, scene in rows:
            if place.id not in unique_places:
                unique_places[place.id] = (place, [])
            unique_places[place.id][1].append(scene.scene_id)

        logger.info("Unique POIs to process: %d", len(unique_places))

        # Check existing profiles (skip unless --force)
        existing_ids: set[str] = set()
        if not args.force:
            existing_stmt = select(PlaceEmotionProfile.place_id)
            existing_result = await session.execute(existing_stmt)
            existing_ids = {row[0] for row in existing_result.all()}

        to_process = [
            (place, scenes)
            for place_id, (place, scenes) in unique_places.items()
            if str(place.id) not in existing_ids or args.force
        ]

        skipped = len(unique_places) - len(to_process)
        logger.info("To process: %d, Skipped (existing): %d", len(to_process), skipped)

        if args.dry_run:
            logger.info("DRY RUN — would process %d POIs", len(to_process))
            for place, scenes in to_process[:5]:
                logger.info("  Example: %s (%s) → scenes: %s", place.name, place.place_type, scenes)
            if len(to_process) > 5:
                logger.info("  ... and %d more", len(to_process) - 5)
            return

        # Process in batches
        success = 0
        errors = 0
        total_start = time.time()

        for batch_start in range(0, len(to_process), args.batch_size):
            batch = to_process[batch_start:batch_start + args.batch_size]
            batch_num = batch_start // args.batch_size + 1
            total_batches = (len(to_process) + args.batch_size - 1) // args.batch_size

            async def process_one(place: Place, scene_tags: list[str]) -> bool:
                nonlocal success, errors
                async with semaphore:
                    try:
                        # Get UGC context if available
                        ugc_stmt = select(UGCFeature).where(UGCFeature.poi_id == str(place.id))
                        ugc_result = await session.execute(ugc_stmt)
                        ugc_row = ugc_result.scalar_one_or_none()

                        profile_data = await _generate_emotion_profile(
                            client, prompt_template,
                            place.name, place.place_type or "unknown",
                            scene_tags, ugc_row,
                        )
                        confidence = 0.7

                    except Exception as e:
                        logger.warning("LLM failed for %s: %s, using fallback", place.name, e)
                        profile_data = _get_category_fallback(place.place_type or "unknown")
                        confidence = 0.3

                    # Upsert
                    insert_stmt = (
                        pg_insert(PlaceEmotionProfile)
                        .values(
                            place_id=str(place.id),
                            emotion_scores=profile_data["emotion_scores"],
                            recovery_scores=profile_data["recovery_scores"],
                            scene_tags=profile_data.get("scene_tags", scene_tags[:3]),
                            source="llm_generated" if confidence >= 0.5 else "rule_based",
                            confidence=confidence,
                        )
                        .on_conflict_do_update(
                            constraint="uq_place_emotion_profiles_place_id",
                            set_={
                                "emotion_scores": profile_data["emotion_scores"],
                                "recovery_scores": profile_data["recovery_scores"],
                                "scene_tags": profile_data.get("scene_tags", scene_tags[:3]),
                                "source": "llm_generated" if confidence >= 0.5 else "rule_based",
                                "confidence": confidence,
                                "updated_at": "NOW()",
                            },
                        )
                    )
                    await session.execute(insert_stmt)
                    success += 1
                    return True

            tasks = [process_one(place, scenes) for place, scenes in batch]
            await asyncio.gather(*tasks, return_exceptions=True)
            await session.commit()

            processed = min(batch_start + args.batch_size, len(to_process))
            elapsed = time.time() - total_start
            rate = processed / elapsed if elapsed > 0 else 0
            remaining = len(to_process) - processed
            eta = int(remaining / rate) if rate > 0 else 0

            logger.info(
                "Batch %d/%d: %d/%d processed, %d success, ~%ds remaining",
                batch_num, total_batches, processed, len(to_process), success, eta,
            )

            if batch_start + args.batch_size < len(to_process):
                await asyncio.sleep(BATCH_INTERVAL)

        total_elapsed = time.time() - total_start
        logger.info(
            "Done: %d success, %d errors in %.1fs",
            success, errors, total_elapsed,
        )

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
