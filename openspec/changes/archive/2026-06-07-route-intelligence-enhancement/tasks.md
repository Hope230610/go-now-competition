## 1. POI Data Enrichment

- [x] 1.1 修改 `backend/app/services/poi_client.py`：`extensions=base` → `extensions=all`，确保 `biz_ext` 中的 `rating`、`cost`、`tag` 被提取
- [x] 1.2 修改 `poi_client.py` 的 `_extract_tags()` 和响应解析逻辑：提取 `biz_ext.rating`（float）、`biz_ext.cost`（str）、`biz_ext.tag`（str）
- [x] 1.3 新增 `backend/app/services/price_normalizer.py`：`normalize_price(cost_str) -> str`，将人均消费映射为 `$`/`$$`/`$$$`
- [x] 1.4 扩展 `backend/app/models/discovery/place.py`：新增 `rating`（Float|None）、`price_level`（String(5)|None）、`popularity_score`（Float|None）
- [x] 1.5 创建 Alembic migration：places 表新增 3 列，向后兼容（默认 NULL）
- [x] 1.6 修改 `poi_client.py` 的 POI 创建逻辑：将 `rating`、`price_level` 写入 Place 模型

## 2. Constraint Solving

- [x] 2.1 扩展 `backend/app/schemas/route.py`：`RoutePlanRequest` 新增 `departure_time: datetime | None`、`weather: str | None` 字段
- [x] 2.2 扩展 `backend/app/schemas/route.py`：`ConstraintSet` 新增 `budget_level: str = "medium"` 字段
- [x] 2.3 修改 `backend/app/services/route_planner/candidate_retriever.py`：`retrieve_candidates()` 新增 `departure_time` 参数
- [x] 2.4 实现营业时间过滤逻辑：解析 `Place.open_hours` JSONB，根据 `departure_time` + 累计行程时间过滤已关门/即将关门 POI
- [x] 2.5 实现天气适配过滤：从 `Scene.weather_suitability` 获取适配天气，不匹配时衰减 match_score × 0.3
- [x] 2.6 实现价格预算过滤：根据 `budget_level` 排除不匹配 `price_level` 的 POI，至少保留 1 个
- [x] 2.7 更新 `recovery_route_generator.py`：传递 `departure_time` 和 `weather` 到 `CandidateRetriever`

## 3. Timeline Generator

- [x] 3.1 新增 `backend/app/services/route_planner/timeline_generator.py`：`RouteTimelineGenerator` 类
- [x] 3.2 定义 `TimelineEntry` Pydantic 模型（arrival_time、leave_time、dwell_minutes、travel_from_previous、distance_from_previous、closing_soon）
- [x] 3.3 实现 `generate()` 方法：从 departure_time + estimated_arrival_minutes 计算真实时间
- [x] 3.4 实现步行信息格式化：`"步行 {n} 分钟"`、`"{distance}m"`
- [x] 3.5 扩展 `backend/app/schemas/route.py`：`RoutePlanResponse` 新增 `timeline: list[dict] | None`、`departure_time: str | None`
- [x] 3.6 集成到 `recovery_route_generator.py`：Step 8 生成 timeline，附加到 response
- [x] 3.7 更新前端 `go_now_frontend/src/components/route/RouteTimeline.tsx`：渲染真实时间（arrival_time）而非分钟偏移
- [x] 3.8 更新前端 `go_now_frontend/src/services/apiService.ts`：新增 `TimelineEntry` 类型定义

## 4. Dynamic Adjustment

- [x] 4.1 修改 `go_now_frontend/src/components/route/RouteCard.tsx`：展开状态下新增 4 个调整按钮
- [x] 4.2 实现调整按钮 click handler：调用 `adjustRoute(routeId, adjustmentType)` API
- [x] 4.3 实现 loading state：调整中按钮 disabled + 显示"调整中..."
- [x] 4.4 实现调整成功处理：替换路线数据，重新渲染 RouteCard
- [x] 4.5 实现调整失败处理：显示错误提示，恢复按钮可用
- [x] 4.6 更新 `go_now_frontend/src/pages/RouteResult.tsx`：传递 `onAdjust` 回调到 RouteCard

## 5. POI Emotion Tagger

- [x] 5.1 新增 `backend/app/services/poi_emotion_tagger.py`：`POIEmotionTagger` 类
- [x] 5.2 创建 `backend/app/prompts/poi_emotion_tagging.txt`：LLM prompt 从 POI 元数据生成 8 维标签
- [x] 5.3 实现 `tag_single()` 方法：单个 POI 标签生成，写入 `need_scores`
- [x] 5.4 实现 `tag_batch()` 方法：批量处理，支持 `--dry-run`、`--limit`、`--force`
- [x] 5.5 新增 `backend/scripts/generate_poi_emotion_tags.py`：CLI 批量工具
- [x] 5.6 修改 `candidate_retriever.py`：排序逻辑优先使用 `need_scores`（`match_score * 0.7 + need_alignment * 0.3`）

## 6. Tests

- [x] 6.1 新增 `backend/tests/test_price_normalizer.py`：测试价格映射逻辑
- [x] 6.2 新增 `backend/tests/test_timeline_generator.py`：测试时间线计算、步行格式化、closing_soon 标记
- [x] 6.3 新增 `backend/tests/test_constraint_solving.py`：测试营业时间过滤、天气衰减、价格过滤
- [x] 6.4 新增 `backend/tests/test_poi_emotion_tagger.py`：测试 LLM 标签生成、批量处理、dry-run

## 7. Integration & Acceptance

- [x] 7.1 端到端验证：用户输入 → Intent Parser → 带时间约束的候选检索 → LLM 路线规划 → 8D 评分 → Timeline 生成 → 带调整按钮的前端渲染
- [x] 7.2 Acceptance Report：Before/After 对比，量化赛题匹配度提升
