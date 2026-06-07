## ADDED Requirements

### Requirement: City registry configuration
The system SHALL maintain a `cities` table with fields: `id` (UUID), `name` (string), `name_en` (string), `center_lat`, `center_lng`, `default_radius_km` (float, default 5.0), `is_active` (bool). A `CityRegistry` service SHALL load active cities at startup and provide lookup by name or ID.

#### Scenario: City lookup by name
- **WHEN** `CityRegistry.get_by_name("上海")` is called
- **THEN** the returned city record has `center_lat: 31.23, center_lng: 121.47, is_active: true`

#### Scenario: Unknown city returns error
- **WHEN** `CityRegistry.get_by_name("拉萨")` is called and no such city exists
- **THEN** the method raises `CityNotFoundError`

### Requirement: City-scoped queries
All place queries (nearby, search, emotion-filter) SHALL accept an optional `city_id` parameter. When provided, results SHALL be filtered to that city. When absent, the system SHALL infer city from coordinates using the nearest city center.

#### Scenario: Query with explicit city
- **WHEN** `find_nearby(city_id=<beijing_id>, lat=39.9, lng=116.4, radius_km=3)` is called
- **THEN** only places in Beijing are returned, even if Shanghai places are geographically closer in raw distance

#### Scenario: Query without city infers from coordinates
- **WHEN** `find_nearby(lat=39.9, lng=116.4, radius_km=3)` is called without city_id
- **THEN** the system determines the nearest city center (Beijing) and filters accordingly

### Requirement: Seed city data
The system SHALL seed initial POI data for Shanghai (minimum 50 places) and Beijing (minimum 50 places) covering categories: 咖啡厅, 书店, 公园, 餐厅, 美术馆, 健身房, 花店, 电影院. Each seeded POI SHALL have emotion tags assigned via the mapping mechanism.

#### Scenario: Shanghai seed data
- **WHEN** the seed script runs for Shanghai
- **THEN** at least 50 places exist in the `places` table with `city_id` pointing to Shanghai, each with at least one emotion tag in `place_emotions`

### Requirement: API key and quota management
The system SHALL store POI API keys in environment variables (not code). The `AmapClient` SHALL track daily request count and log a warning when usage exceeds 80% of quota.

#### Scenario: Quota warning
- **WHEN** daily API request count reaches 4000 (80% of 5000 quota)
- **THEN** the system logs a WARNING with remaining quota and suggestion to use cached data
