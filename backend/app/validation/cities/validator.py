"""CityPOIValidator — validate POI coverage across cities."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.poi_universe.universe import POIUniverse
from app.validation.cities.models import (
    CITY_CONFIGS,
    CityCoverageResult,
    CityValidationConfig,
    CityValidationReport,
)

logger = logging.getLogger(__name__)

_REPORT_DIR = Path(__file__).parent.parent / "reports"


class CityPOIValidator:
    """Validate POI coverage for cities using POIUniverse."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._universe = POIUniverse(db)

    async def validate_city(self, config: CityValidationConfig) -> CityCoverageResult:
        """Validate POI coverage for a single city."""
        radius_m = int(config.radius_km * 1000)
        scene_details: dict[str, dict] = {}
        covered_scenes = 0
        total_pois = 0
        total_seed = 0
        total_with_ugc = 0
        total_quality_checked = 0

        for scene_id in config.required_scene_types:
            try:
                pois = await self._universe.search_unified(
                    scene_ids=[scene_id],
                    lat=config.center_lat,
                    lng=config.center_lng,
                    radius_m=radius_m,
                    limit=20,
                )
            except Exception as e:
                logger.warning("CityPOIValidator: search failed for %s/%s: %s", config.city_name, scene_id, e)
                pois = []

            count = len(pois)
            seed_count = sum(1 for p in pois if p.source == "seed")
            with_ugc = sum(1 for p in pois if p.ugc_features is not None)

            if count >= config.min_pois_per_scene:
                covered_scenes += 1

            total_pois += count
            total_seed += seed_count
            total_with_ugc += with_ugc
            total_quality_checked += count

            scene_details[scene_id] = {
                "count": count,
                "seed_count": seed_count,
                "amap_count": count - seed_count,
                "with_ugc": with_ugc,
            }

        n_scenes = len(config.required_scene_types)
        scene_coverage_rate = covered_scenes / n_scenes if n_scenes > 0 else 0.0
        poi_density = total_pois / n_scenes if n_scenes > 0 else 0.0
        quality_score = total_with_ugc / total_quality_checked if total_quality_checked > 0 else 0.0
        seed_ratio = total_seed / total_pois if total_pois > 0 else 0.0

        # Normalize poi_density to 0-1 (cap at 10 POIs per scene)
        normalized_density = min(1.0, poi_density / 10.0)

        overall = (
            scene_coverage_rate * 0.50
            + normalized_density * 0.25
            + quality_score * 0.25
        )

        return CityCoverageResult(
            city_name=config.city_name,
            scene_coverage_rate=round(scene_coverage_rate, 4),
            poi_density=round(poi_density, 2),
            quality_score=round(quality_score, 4),
            overall_coverage_score=round(overall, 4),
            seed_ratio=round(seed_ratio, 4),
            scene_details=scene_details,
        )

    async def validate_all_cities(self, threshold: float = 0.70) -> CityValidationReport:
        """Validate all 5 cities and produce aggregated report."""
        per_city: dict[str, CityCoverageResult] = {}

        for config in CITY_CONFIGS:
            logger.info("CityPOIValidator: validating %s", config.city_name)
            result = await self.validate_city(config)
            per_city[config.city_name] = result

        scores = [r.overall_coverage_score for r in per_city.values()]
        mean_coverage = sum(scores) / len(scores) if scores else 0.0

        min_city = min(per_city, key=lambda c: per_city[c].overall_coverage_score) if per_city else ""
        max_city = max(per_city, key=lambda c: per_city[c].overall_coverage_score) if per_city else ""
        below = [c for c, r in per_city.items() if r.overall_coverage_score < threshold]

        return CityValidationReport(
            total_cities=len(per_city),
            per_city=per_city,
            mean_coverage=round(mean_coverage, 4),
            min_city=min_city,
            max_city=max_city,
            cities_below_threshold=below,
            threshold=threshold,
        )

    def save_report(self, report: CityValidationReport, path: Path | None = None) -> Path:
        """Save city validation report as JSON."""
        out_path = path or (_REPORT_DIR / "city_coverage_report.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "total_cities": report.total_cities,
            "mean_coverage": report.mean_coverage,
            "min_city": report.min_city,
            "max_city": report.max_city,
            "threshold": report.threshold,
            "cities_below_threshold": report.cities_below_threshold,
            "per_city": {
                name: {
                    "scene_coverage_rate": r.scene_coverage_rate,
                    "poi_density": r.poi_density,
                    "quality_score": r.quality_score,
                    "overall_coverage_score": r.overall_coverage_score,
                    "seed_ratio": r.seed_ratio,
                    "scene_details": r.scene_details,
                }
                for name, r in report.per_city.items()
            },
        }
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("City coverage report saved to %s", out_path)
        return out_path
