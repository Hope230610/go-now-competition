# -*- coding: utf-8 -*-
"""Emotion Space Map debug endpoint schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class HeatmapCell(BaseModel):
    lat: float
    lng: float
    emotion_density: float = Field(ge=0.0)
    dominant_emotion: str | None = None
    place_count: int = Field(ge=0)
    avg_atmosphere_group: str | None = None


class HeatmapResponse(BaseModel):
    city_id: str
    grid_resolution_km: float
    cells: list[HeatmapCell]


class ClusterNode(BaseModel):
    id: str
    type: str  # place / atmosphere / scene
    label: str
    group: str | None = None


class ClusterEdge(BaseModel):
    source: str
    target: str
    weight: float = Field(ge=0.0, le=1.0)
    edge_type: str


class ClusterGraphResponse(BaseModel):
    nodes: list[ClusterNode]
    edges: list[ClusterEdge]


class TopPlace(BaseModel):
    place_id: int
    name: str
    score: float


class NeedDistributionEntry(BaseModel):
    total_places: int
    avg_score: float
    top_places: list[TopPlace]


class NeedDistributionResponse(BaseModel):
    city_id: str
    needs: dict[str, NeedDistributionEntry]
    coverage_pct: float = Field(ge=0.0, le=100.0)


class SubAtmosphere(BaseModel):
    atmosphere_id: str
    name_zh: str
    place_count: int


class AtmosphereDistributionEntry(BaseModel):
    total_places: int
    sub_atmospheres: list[SubAtmosphere]


class AtmosphereDistributionResponse(BaseModel):
    city_id: str
    groups: dict[str, AtmosphereDistributionEntry]
    unclassified_count: int


class AffinityPlace(BaseModel):
    place_id: int
    name: str
    affinity_score: float
    scene_match: float
    atmosphere_match: float
    need_match: float
    preference_signal_strength: float


class AffinityOverlayResponse(BaseModel):
    user_id: str
    places: list[AffinityPlace]
    summary: dict  # top_atmosphere_group, top_need_type, diversity_entropy
