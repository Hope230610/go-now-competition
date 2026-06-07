## Context

Go Now 当前架构：FastAPI + SQLAlchemy 2.0 async + PostgreSQL，Spec-driven AI Pipeline（emotion → scenario → recommendation → scoring → motivation），前端 React 19 + Zustand。

Place 数据层已有 `places` 和 `place_emotions` 表 schema，`place_lookup.py` 服务可按 archetype 匹配地点，但 `RecommendationItem.place_id` 硬编码为 0。前端 Discover 页面是纯卡片式，无地图组件。

本次变更需要在不破坏现有 pipeline 的前提下，引入动态 POI 数据、附近搜索、地图可视化和多城市支持。

## Goals / Non-Goals

**Goals:**
- Place 数据模型支持多城市 + 动态 POI 来源标记
- 后端 nearby search API 支持坐标+半径查询，响应 < 200ms
- Pipeline 的 `RecommendationItem.place_id` 关联真实 place
- 前端 Mapbox 地图展示情绪编码的 POI marker
- 地图与 Discovery Feed 双向联动
- 至少支持上海 + 北京两个城市

**Non-Goals:**
- 实时导航/路线规划（不是地图工具）
- 用户收藏/打卡系统（P2+）
- POI 数据实时更新/爬虫（初期手动 seed + API 拉取）
- 微服务拆分
- 离线地图支持

## Decisions

### D1: POI 数据源选择 — 高德 Web API

**选择**：高德地图 Web API（中国区 POI 搜索）

**理由**：
- Go Now 初期面向中国市场，高德 POI 数据质量优于 Google 在国内的覆盖
- 高德有免费配额（日均 5000 次/Key），满足 MVP 阶段
- 无需翻墙，延迟低

**替代方案**：
- Google Places API：海外数据好但国内需翻墙，不适用
- 百度地图 API：配额限制更严格，文档质量不如高德
- 自建 POI 数据库：成本过高，MVP 阶段不现实

### D2: 地图引擎 — Mapbox GL JS

**选择**：Mapbox GL JS（通过 react-map-gl 封装）

**理由**：
- WebGL 渲染性能好，支持大量 marker
- 自定义样式能力强，可匹配 Go Now 的视觉风格
- react-map-gl 提供成熟的 React 封装
- 支持 3D 地图、自定义 marker、弹窗

**替代方案**：
- Leaflet：轻量但性能不如 Mapbox，大数据量 marker 卡顿
- 高德 JS API：与后端 API 一致但前端定制能力弱
- Google Maps：国内访问问题

### D3: Nearby Search 算法 — PostGIS + Haversine 混合

**选择**：PostGIS 空间索引做初筛 + Haversine 精确排序

**理由**：
- PostGIS `ST_DWithin` 利用 R-Tree 索引快速筛选候选集
- Haversine 做精确距离计算和排序
- 避免全表扫描，确保 < 200ms 响应

**替代方案**：
- 纯 Haversine：全表扫描，数据量大时性能差
- Redis GEO：额外运维成本，MVP 阶段不需要
- Elasticsearch geo_point：过重

### D4: Pipeline 集成方式 — Adapter Layer

**选择**：在 `PipelineAdapter._persist_results()` 中将 place_id 从硬编码 0 改为从 place_lookup 结果获取的真实 ID

**理由**：
- 最小侵入性，不修改 Spec pipeline 核心逻辑
- place_lookup 已有结果，只需在 persist 时关联
- 保持旧 pipeline 并行运行

### D5: 多城市实现 — city_id 字段 + Config Registry

**选择**：`places` 表增加 `city_id` 字段，`core/city_registry.py` 管理城市配置

**理由**：
- 简单直接，不需要拆库
- 城市配置（默认坐标中心、搜索半径、POI 关键词）集中管理
- 查询时加 `WHERE city_id = ?` 即可隔离

### D6: 情绪标签映射 — Rule-based + LLM Fallback

**选择**：维护 `POI_CATEGORY_TO_EMOTION` 映射表（规则），边缘 case 用 LLM 推理

**理由**：
- 80% 的 POI 类别可规则映射（cafe → 安慰, park → 放松, gym → 释放）
- LLM 处理罕见类别，成本可控
- 规则可版本化维护在 YAML 中

## Risks / Trade-offs

- **[POI API 配额耗尽]** → 缓存层（Redis/本地），相同坐标+关键词 24h 内复用结果；降级到静态 seed 数据
- **[地图渲染性能]** → 初期限定单城市最多 200 个 marker；聚合（cluster）策略；按 zoom level 动态加载
- **[情绪映射不一致]** → 规则映射表版本化，定期人工审核；LLM 标记结果需置信度阈值
- **[新城市冷启动]** → 批量 seed 脚本，从 POI API 拉取热门地点 + 自动情绪标注
- **[PostGIS 依赖]** → Docker 环境已有 postgis 镜像；本地开发可用 h3/postgis 扩展
- **[架构冻结期]** → 本次变更在 Ignition 完成前实施，需确保不修改 Spec pipeline 核心路径（仅修改 Adapter 层）
