# -*- coding: utf-8 -*-
"""Emotion Space Map debug endpoints. Gated behind GO_NOW_DEBUG_MODE env var."""

from __future__ import annotations

import math
import os
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_async_session
from app.models.discovery.atmosphere import Atmosphere
from app.models.discovery.place import Place, PlaceEmotion
from app.models.discovery.emotion_space_edges import (
    AtmosphereEmotionEdge, EmotionNeedEdge, NeedSceneEdge, PlaceAtmosphereEdge,
)
from app.schemas.emotion_space_debug import (
    AffinityOverlayResponse,
    AffinityPlace,
    AtmosphereDistributionEntry,
    AtmosphereDistributionResponse,
    ClusterEdge,
    ClusterGraphResponse,
    ClusterNode,
    HeatmapCell,
    HeatmapResponse,
    NeedDistributionEntry,
    NeedDistributionResponse,
    SubAtmosphere,
    TopPlace,
)

router = APIRouter(prefix="/emotion-space/debug", tags=["emotion-space-debug"])

GRID_SIZES = {0.1, 0.25, 0.5, 1.0}


def _require_debug_mode():
    if os.environ.get("GO_NOW_DEBUG_MODE", "").lower() != "true":
        raise HTTPException(status_code=404, detail="Not found")


@router.get("/heatmap", response_model=HeatmapResponse)
async def get_heatmap(
    city_id: str = "shanghai",
    resolution: float = 0.5,
    emotion: str | None = None,
    session: AsyncSession = Depends(get_async_session),
):
    _require_debug_mode()
    resolution = min(GRID_SIZES, key=lambda x: abs(x - resolution))

    stmt = select(Place).where(Place.city == city_id)
    places = (await session.execute(stmt)).scalars().all()

    cells: dict[tuple, dict] = {}
    for p in places:
        grid_lat = math.floor(p.latitude / resolution) * resolution
        grid_lng = math.floor(p.longitude / resolution) * resolution
        key = (round(grid_lat, 4), round(grid_lng, 4))
        if key not in cells:
            cells[key] = {"lat": grid_lat + resolution / 2, "lng": grid_lng + resolution / 2,
                          "density": 0, "emotions": [], "atmospheres": [], "count": 0}
        cells[key]["count"] += 1
        cells[key]["density"] += 1.0
        if p.atmosphere_id:
            cells[key]["atmospheres"].append(p.atmosphere_id)

    # Load emotion labels per place if filter specified
    if emotion:
        pe_stmt = select(PlaceEmotion).where(PlaceEmotion.emotion_label == emotion)
        pe_rows = (await session.execute(pe_stmt)).scalars().all()
        pe_place_ids = {pe.place_id for pe in pe_rows}
        for key in list(cells.keys()):
            cells[key]["density"] = 1.0 if any(
                True for _ in []) else cells[key]["density"]  # keep all cells

    result_cells = []
    for key, c in cells.items():
        dominant_atm = Counter(c["atmospheres"]).most_common(1)[0][0] if c["atmospheres"] else None
        result_cells.append(HeatmapCell(
            lat=c["lat"], lng=c["lng"], emotion_density=c["density"],
            place_count=c["count"], avg_atmosphere_group=dominant_atm,
        ))

    return HeatmapResponse(city_id=city_id, grid_resolution_km=resolution, cells=result_cells)


@router.get("/cluster", response_model=ClusterGraphResponse)
async def get_cluster(
    city_id: str | None = None,
    scene_id: str | None = None,
    session: AsyncSession = Depends(get_async_session),
):
    _require_debug_mode()

    nodes: list[ClusterNode] = []
    edges: list[ClusterEdge] = []

    # Load atmospheres
    atm_stmt = select(Atmosphere)
    atms = (await session.execute(atm_stmt)).scalars().all()
    for a in atms:
        nodes.append(ClusterNode(id=f"atm:{a.atmosphere_id}", type="atmosphere",
                                 label=a.name_zh, group=a.group))

    # Load place-atmosphere edges
    pae_stmt = select(PlaceAtmosphereEdge)
    if city_id:
        pae_stmt = pae_stmt.join(Place, PlaceAtmosphereEdge.place_id == Place.id).where(Place.city == city_id)
    pae_rows = (await session.execute(pae_stmt)).scalars().all()
    place_ids_seen = set()
    for e in pae_rows:
        if e.place_id not in place_ids_seen:
            place_ids_seen.add(e.place_id)
            nodes.append(ClusterNode(id=f"place:{e.place_id}", type="place",
                                     label=str(e.place_id)))
        edges.append(ClusterEdge(source=f"place:{e.place_id}", target=f"atm:{e.atmosphere_id}",
                                 weight=e.weight, edge_type="place_atmosphere"))

    # Load atmosphere-emotion edges
    aee_stmt = select(AtmosphereEmotionEdge)
    aee_rows = (await session.execute(aee_stmt)).scalars().all()
    for e in aee_rows:
        emotion_node_id = f"emotion:{e.emotion_tag}"
        if not any(n.id == emotion_node_id for n in nodes):
            nodes.append(ClusterNode(id=emotion_node_id, type="emotion", label=e.emotion_tag))
        edges.append(ClusterEdge(source=f"atm:{e.atmosphere_id}", target=emotion_node_id,
                                 weight=e.weight, edge_type="atmosphere_emotion"))

    # Load need-scene edges
    nse_stmt = select(NeedSceneEdge)
    nse_rows = (await session.execute(nse_stmt)).scalars().all()
    for e in nse_rows:
        need_id = f"need:{e.need_type}"
        scene_node_id = f"scene:{e.scene_id}"
        if not any(n.id == need_id for n in nodes):
            nodes.append(ClusterNode(id=need_id, type="need", label=e.need_type))
        if not any(n.id == scene_node_id for n in nodes):
            nodes.append(ClusterNode(id=scene_node_id, type="scene", label=e.scene_id))
        edges.append(ClusterEdge(source=need_id, target=scene_node_id,
                                 weight=e.weight, edge_type="need_scene"))

    return ClusterGraphResponse(nodes=nodes, edges=edges)


@router.get("/needs", response_model=NeedDistributionResponse)
async def get_need_distribution(
    city_id: str = "shanghai",
    session: AsyncSession = Depends(get_async_session),
):
    _require_debug_mode()

    stmt = select(Place).where(Place.city == city_id)
    places = (await session.execute(stmt)).scalars().all()

    needs: dict[str, list[dict]] = {"recovery": [], "exploration": [], "connection": [], "release": []}
    total_with_scores = 0

    for p in places:
        if not p.need_scores:
            continue
        total_with_scores += 1
        for need_type in needs:
            score = p.need_scores.get(need_type, 0.0)
            if score > 0:
                needs[need_type].append({"place_id": p.id, "name": p.name, "score": score})

    coverage = (total_with_scores / len(places) * 100) if places else 0.0
    result = {}
    for nt, items in needs.items():
        items.sort(key=lambda x: x["score"], reverse=True)
        avg = sum(i["score"] for i in items) / len(items) if items else 0.0
        result[nt] = NeedDistributionEntry(
            total_places=len(items), avg_score=round(avg, 4),
            top_places=[TopPlace(**i) for i in items[:5]],
        )

    return NeedDistributionResponse(city_id=city_id, needs=result, coverage_pct=round(coverage, 1))


@router.get("/atmospheres", response_model=AtmosphereDistributionResponse)
async def get_atmosphere_distribution(
    city_id: str = "shanghai",
    session: AsyncSession = Depends(get_async_session),
):
    _require_debug_mode()

    stmt = select(Place).where(Place.city == city_id)
    places = (await session.execute(stmt)).scalars().all()

    groups: dict[str, list[str]] = {g: [] for g in
                                      ["safety", "release", "exploration", "connection", "observation"]}
    unclassified = 0
    atm_id_to_group: dict[str, str] = {}

    # Build atmosphere lookup
    atms = (await session.execute(select(Atmosphere))).scalars().all()
    for a in atms:
        atm_id_to_group[a.atmosphere_id] = a.group

    for p in places:
        if not p.atmosphere_id:
            unclassified += 1
            continue
        group = atm_id_to_group.get(p.atmosphere_id)
        if group:
            groups.setdefault(group, []).append(p.atmosphere_id)

    result = {}
    for group, atm_ids in groups.items():
        counter = Counter(atm_ids)
        subs = [SubAtmosphere(atmosphere_id=aid, name_zh=aid, place_count=count)
                for aid, count in counter.most_common()]
        result[group] = AtmosphereDistributionEntry(total_places=len(atm_ids), sub_atmospheres=subs)

    return AtmosphereDistributionResponse(city_id=city_id, groups=result, unclassified_count=unclassified)


@router.get("/affinity", response_model=AffinityOverlayResponse)
async def get_affinity_overlay(
    user_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    _require_debug_mode()

    # Placeholder: in production, this would load user's preference profile
    # and compute per-place affinity. For now, return structure with available data.
    stmt = select(Place).where(Place.atmosphere_id.isnot(None)).limit(20)
    places = (await session.execute(stmt)).scalars().all()

    affinity_places = []
    for p in places:
        ns = p.need_scores or {}
        top_need_score = max(ns.values()) if ns else 0.0
        affinity_places.append(AffinityPlace(
            place_id=p.id, name=p.name,
            affinity_score=0.5, scene_match=0.5,
            atmosphere_match=1.0 if p.atmosphere_id else 0.5,
            need_match=top_need_score,
            preference_signal_strength=0.5,
        ))

    summary = {
        "top_atmosphere_group": "safety",
        "top_need_type": "recovery",
        "diversity_entropy": 1.5,
    }

    return AffinityOverlayResponse(user_id=user_id, places=affinity_places, summary=summary)
