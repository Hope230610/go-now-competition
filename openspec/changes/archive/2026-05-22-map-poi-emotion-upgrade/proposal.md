## Why

Go Now 的 Place 数据层和 Discovery Feed 目前处于"骨架存在但未接入"的状态：`Place` / `PlaceEmotion` 表有 schema 但 `RecommendationItem.place_id` 硬编码为 0，前端 Discover 页面纯卡片式无地图可视化。用户无法看到"附近有什么"，也无法基于地理位置做出情绪驱动的出行决策。这是产品从"建议你去某类地方"到"建议你去这个具体地方"的关键跃迁。

## What Changes

- **Place 数据模型升级**：扩展 `places` 表支持多城市、POI 来源标记、地理围栏字段；`PlaceEmotion` 增加距离衰减权重
- **POI 动态获取**：新增高德/Google Places API client，支持按城市+关键词+坐标批量拉取 POI，带 rate limit 和缓存
- **情绪标签映射**：规则引擎将 POI 类别映射到情绪标签（cafe → 安慰/独处），LLM fallback 处理边缘 case
- **Nearby Search Engine**：基于 Haversine 的附近地点查询，支持多级半径（1km/3km/5km），结果按情绪匹配+距离加权排序
- **Pipeline Place Enrichment**：修改 `PipelineAdapter`，将 `RecommendationItem.place_id` 从硬编码 0 改为真实 place 关联
- **地图前端组件**：集成 Mapbox GL JS，支持 POI marker 渲染（情绪颜色编码）、点击弹窗（推荐理由+时长+行动提示）
- **Discovery Feed 地图联动**：Feed 卡片与地图双向同步，点击卡片定位地图、点击 marker 高亮卡片
- **多城市支持**：引入 `city_id` 抽象层和城市配置 registry，初期 seed 上海 + 北京

## Capabilities

### New Capabilities
- `place-data-system`: Place 数据模型、Repository 层、POI API client、情绪标签映射机制
- `nearby-search-engine`: 基于坐标的附近搜索、地理围栏查询、emotion-weighted ranking
- `map-visualization`: Mapbox 地图组件、POI marker 渲染、点击交互、Discovery Feed 联动
- `multi-city-support`: 城市抽象层、city config registry、城市级 POI 隔离查询

### Modified Capabilities
- `discovery-feed`: 需增加地图视图 section，Feed 卡片增加坐标字段以支持地图联动；新增 location-aware contextual suggestion（基于用户坐标推荐附近地点而非通用建议）

## Impact

- **后端**：`models/discovery/place.py` schema 变更 + Alembic migration；新模块 `services/nearby_search.py`、`services/poi_client.py`、`services/emotion_tag_mapper.py`、`repositories/place_repository.py`；`pipeline_adapter.py` place enrichment 逻辑修改；新 API endpoints (`/places/nearby`, `/places/{place_id}`)
- **前端**：新依赖 `mapbox-gl` / `react-map-gl`；新组件 `MapExplorer`、`PlaceMarker`、`PlaceDetailModal`；`Discover.tsx` 重构为 map+feed 双视图；`apiService.ts` 新增 nearby/places 接口
- **数据库**：`places` 表增加 `city_id`, `poi_source`, `poi_source_id`, `geofence_radius` 字段；`place_emotions` 增加 `distance_decay_factor`
- **外部依赖**：高德地图 API key（或 Google Places API key）；Mapbox GL JS token
- **API quota**：高德/Google Places 每日调用限额需配置和监控
