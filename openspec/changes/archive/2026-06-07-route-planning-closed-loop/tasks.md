## 1. Session Header 与 Constraints 修复

- [x] 1.1 修改 `routes.py` 的 `/routes/plan` 端点，优先从 `X-Device-ID` header 提取 session_id，回退到 `X-Session-Id`，两者都缺失时生成 UUID 并在响应 header 中返回。Governance: 纯 API 层修复，不涉及 runtime 或 AI pipeline 变更。
- [x] 1.2 修改 `routes.py` 的请求处理入口，当 `constraints` 字段为 null/缺失时使用 `ConstraintSet()` 默认值。Governance: 修复现有接口的输入验证缺口。

## 2. 高德真实路网时间接入

- [x] 2.1 在 `optimizer.py` 中新增 `_fetch_road_network_times()` 方法，调用高德驾车/步行时间 API 获取相邻 stop 的真实路网时间。使用去重 stop pairs + 批量请求控制 API 调用量 <= 10。Governance: 新增外部 API 调用，需确认配额。
- [x] 2.2 修改 `optimizer.py` 的 `_score_route()` 方法，将 `distance_cost` 和 `time_cost` 维度改为基于高德真实路网时间计算，API 不可用时回退到 Haversine 估算。Governance: 评分公式变更，影响推荐结果。
- [x] 2.3 在 `optimizer.py` 中添加 API 调用监控日志（amap_success/amap_fallback 计数），便于生产环境排查。Governance: 可观测性增强。

## 3. 偏好闭环接入

- [x] 3.1 在 `preference_learning/service.py` 中实现 `build_fused_preferences()` 方法，支持 cold-start → 历史画像加权融合（α = max(0.3, 1 - n/50)）。Governance: 偏好学习 spec 的核心实现。
- [x] 3.2 修改 `optimizer.py` 的评分流程，在 `_score_route()` 前调用 `build_fused_preferences()` 获取用户偏好，注入 `preference_fit` 维度。查询失败时使用中性值 0.5。Governance: 个性化推荐闭环。
- [x] 3.3 修改 `feedback/service.py` 的 `record_event()` 方法，在事件持久化后异步触发 `PreferenceLearningService` 的偏好 EMA 更新（route_complete → reward=1.2，route_abort → reward=-0.3）。触发失败不阻断事件记录。Governance: 反馈学习闭环。

## 4. UGC 数据修复

- [x] 4.1 修改 `batch_processor.py` 的 poi_name → poi_id 映射逻辑，改为通过高德 POI 搜索 API 的 `id` 字段建立 `amap_poi_id → internal_poi_id` 映射表。支持增量更新。Governance: 数据质量修复。
- [x] 4.2 在 `universe.py` 中补充高德实时 POI 的 UGC 特征融合逻辑，当 POI 无 UGC 数据时使用中性值 0.5。Governance: UGC 覆盖率提升。

## 5. 前端 Tradeoff 可视化

- [x] 5.1 在 `RouteCard.tsx` 中添加多条件评分可视化组件，展示美食质量/排队风险/时间预算/路线效率四个维度的评分条（0-100 分制）。Governance: UX Polish，符合 Beta Freeze 允许范围。
- [x] 5.2 确认 Tradeoff gain/sacrifice 标签的颜色编码实现（gain=绿色，sacrifice=橙色），确保与后端 TradeoffResult 数据结构对齐。Governance: UX Polish。

## 6. 测试修复与验证

- [x] 6.1 修复路线相关测试（目标 75 条），分类处理：import 错误、session header 断言、constraints 默认值断言、评分公式变更断言。Governance: 质量保障。
- [x] 6.2 运行前端 `npm run build` + `npm run lint`，确认 RouteCard / RouteResult 展示正确。Governance: 前端质量保障。
- [x] 6.3 端到端集成验证：调用 `POST /routes/plan` 确认 session 持久化、路网时间注入、偏好融合、tradeoff 标签全流程正确。Governance: 集成验证。
