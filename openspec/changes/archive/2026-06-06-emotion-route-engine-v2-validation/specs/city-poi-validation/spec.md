## ADDED Requirements

### Requirement: City Validation Configuration

The system SHALL define a `CityValidationConfig` schema:
- `city_name`: city name (string, one of: 深圳, 广州, 上海, 北京, 杭州)
- `center_lat`: city center latitude (float)
- `center_lng`: city center longitude (float)
- `radius_km`: search radius (float, default 15.0)
- `required_scene_types`: list of scene types that must have POI coverage (list[string])
- `min_pois_per_scene`: minimum POIs required per scene type (int, default 3)

#### Scenario: Valid city config
- **WHEN** a city validation config is loaded
- **THEN** it SHALL pass Pydantic validation with valid coordinates

### Requirement: POI Coverage Scoring

The `CityPOIValidator` SHALL query `POIUniverse.search_unified()` for each required scene type in each city and compute:
- `scene_coverage_rate`: proportion of required scene types that have >= `min_pois_per_scene` results
- `poi_density`: average POIs per scene type
- `quality_score`: average UGC feature completeness (proportion of POIs with non-null `ugc_features`)
- `overall_coverage_score`: weighted sum `scene_coverage_rate * 0.50 + normalized_poi_density * 0.25 + quality_score * 0.25`

#### Scenario: Full coverage city
- **WHEN** a city has >= 3 POIs for every required scene type with complete UGC features
- **THEN** the `overall_coverage_score` SHALL be >= 0.90

#### Scenario: Partial coverage city
- **WHEN** a city has POIs for only 60% of required scene types
- **THEN** the `scene_coverage_rate` SHALL be 0.60

### Requirement: Multi-City Batch Validation

The system SHALL support validating all 5 cities in a single batch run via `validate_all_cities() -> CityValidationReport`.

#### Scenario: 5-city batch report
- **WHEN** validation runs against all 5 configured cities
- **THEN** the report SHALL contain per-city coverage scores and an overall cross-city summary

### Requirement: Real-time vs Seed Data Comparison

The validator SHALL track whether POI results came from seed data or Amap real-time query. The report SHALL include `seed_ratio` (proportion of POIs from seed data) per city.

#### Scenario: Seed data fallback
- **WHEN** Amap API is unavailable for a city
- **THEN** the validator SHALL still produce a coverage report using seed data only, with `seed_ratio = 1.0`

### Requirement: City Validation Report Output

The system SHALL produce a JSON report at `backend/app/validation/reports/city_coverage_report.json` with:
- Per-city: `scene_coverage_rate`, `poi_density`, `quality_score`, `overall_coverage_score`, `seed_ratio`
- Cross-city: mean coverage, min/max city, cities below threshold (< 0.70)
- Timestamp of validation run

#### Scenario: Report file generation
- **WHEN** city validation completes
- **THEN** a JSON report SHALL be written with all required fields
