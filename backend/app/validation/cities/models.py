"""City POI validation data models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CityValidationConfig(BaseModel):
    """Configuration for city POI coverage validation."""

    city_name: str = Field(description="City name: 深圳/广州/上海/北京/杭州")
    center_lat: float
    center_lng: float
    radius_km: float = Field(default=15.0, ge=1.0, le=50.0)
    required_scene_types: list[str] = Field(
        default_factory=lambda: [
            "cafe_ambient", "nature_walk", "food_experience",
            "cultural_venue", "spa_relax",
        ],
    )
    min_pois_per_scene: int = Field(default=3, ge=1)


class CityCoverageResult(BaseModel):
    """Coverage validation result for a single city."""

    city_name: str
    scene_coverage_rate: float = Field(ge=0.0, le=1.0)
    poi_density: float = Field(description="Average POIs per scene type")
    quality_score: float = Field(ge=0.0, le=1.0, description="UGC feature completeness")
    overall_coverage_score: float = Field(ge=0.0, le=1.0)
    seed_ratio: float = Field(ge=0.0, le=1.0, description="Proportion from seed data")
    scene_details: dict[str, dict] = Field(
        default_factory=dict,
        description="Per-scene-type details: {scene: {count, seed_count, quality}}",
    )


class CityValidationReport(BaseModel):
    """Aggregated report across all cities."""

    total_cities: int = 0
    per_city: dict[str, CityCoverageResult] = Field(default_factory=dict)
    mean_coverage: float = 0.0
    min_city: str = ""
    max_city: str = ""
    cities_below_threshold: list[str] = Field(default_factory=list)
    threshold: float = 0.70


# Predefined city configurations
CITY_CONFIGS: list[CityValidationConfig] = [
    CityValidationConfig(
        city_name="深圳", center_lat=22.5431, center_lng=114.0579,
        required_scene_types=["cafe_ambient", "nature_walk", "food_experience", "cultural_venue", "spa_relax"],
    ),
    CityValidationConfig(
        city_name="广州", center_lat=23.1291, center_lng=113.2644,
        required_scene_types=["cafe_ambient", "nature_walk", "food_experience", "cultural_venue", "spa_relax"],
    ),
    CityValidationConfig(
        city_name="上海", center_lat=31.2304, center_lng=121.4737,
        required_scene_types=["cafe_ambient", "nature_walk", "food_experience", "cultural_venue", "spa_relax"],
    ),
    CityValidationConfig(
        city_name="北京", center_lat=39.9042, center_lng=116.4074,
        required_scene_types=["cafe_ambient", "nature_walk", "food_experience", "cultural_venue", "spa_relax"],
    ),
    CityValidationConfig(
        city_name="杭州", center_lat=30.2741, center_lng=120.1551,
        required_scene_types=["cafe_ambient", "nature_walk", "food_experience", "cultural_venue", "spa_relax"],
    ),
]
