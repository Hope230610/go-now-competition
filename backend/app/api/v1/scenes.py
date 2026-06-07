"""Scene API endpoints — 场景目录和管理。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.repositories.scene import SceneRepository
from app.schemas.scene import SceneCreate, SceneListResponse, SceneResponse

router = APIRouter()


@router.get("", response_model=SceneListResponse)
async def list_scenes(
    db: AsyncSession = Depends(get_async_session),
):
    """Return all registered scenes."""
    repo = SceneRepository(db)
    scenes = await repo.get_all()
    return SceneListResponse(
        scenes=[
            SceneResponse(
                id=s.id,
                public_id=str(s.public_id),
                scene_id=s.scene_id,
                name_zh=s.name_zh,
                name_en=s.name_en,
                emotional_needs=s.emotional_needs or [],
                energy_requirement=s.energy_requirement,
                social_pressure=s.social_pressure,
                expected_duration_minutes=s.expected_duration_minutes,
                weather_suitability=s.weather_suitability or ["any"],
                spatial_type=s.spatial_type,
                description=s.description,
            )
            for s in scenes
        ],
        total=len(scenes),
    )


@router.post("", response_model=SceneResponse, status_code=201)
async def create_scene(
    body: SceneCreate,
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new scene (admin endpoint)."""
    repo = SceneRepository(db)
    existing = await repo.get_by_id(body.scene_id)
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Scene with id '{body.scene_id}' already exists",
        )
    scene = await repo.create(
        scene_id=body.scene_id,
        name_zh=body.name_zh,
        name_en=body.name_en,
        emotional_needs=body.emotional_needs,
        energy_requirement=body.energy_requirement,
        social_pressure=body.social_pressure,
        expected_duration_minutes=body.expected_duration_minutes,
        weather_suitability=body.weather_suitability,
        spatial_type=body.spatial_type,
        description=body.description,
    )
    return SceneResponse(
        id=scene.id,
        public_id=str(scene.public_id),
        scene_id=scene.scene_id,
        name_zh=scene.name_zh,
        name_en=scene.name_en,
        emotional_needs=scene.emotional_needs or [],
        energy_requirement=scene.energy_requirement,
        social_pressure=scene.social_pressure,
        expected_duration_minutes=scene.expected_duration_minutes,
        weather_suitability=scene.weather_suitability or ["any"],
        spatial_type=scene.spatial_type,
        description=scene.description,
    )
