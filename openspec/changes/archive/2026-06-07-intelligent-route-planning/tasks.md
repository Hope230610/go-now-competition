## 1. 数据库 Migration

- [x] 1.1 创建 Alembic migration：route_plans 表（id UUID PK, user_session_id, emotion_state JSONB, constraint_json JSONB, tradeoff_labels_json JSONB, status enum, created_at, updated_at）+ user_session_id/created_at 复合索引
- [x] 1.2 创建 Alembic migration：route_stops 表（id UUID PK, route_plan_id FK, poi_id, stop_order, arrival_time, dwell_minutes, transport_mode, leg_duration_seconds, is_completed, skipped_reason）+ route_plan_id/stop_order 复合索引
- [ ] 1.3 运行 migration 验证表结构正确，downgrade 可回退

## 2. AmapRouteClient — 高德路径规划集成

- [x] 2.1 新建 `app/services/amap_route_client.py`：封装高德 V5 步行/驾车/公交路径规划 API，输入起终点坐标+交通模式，返回距离(m)+时间(s)
- [x] 2.2 实现内存缓存层（相同起终点+模式，TTL 1 小时），使用 dict + 过期时间戳
- [x] 2.3 实现 API 失败回退：超时/错误时使用 Haversine 估算（步行 5km/h），标记 estimated=True
- [x] 2.4 实现交通模式自动选择：500m 内步行，500m-5km 骑行，5km+ 驾车/公交
- [x] 2.5 编写 AmapRouteClient 单元测试：正常调用、缓存命中、超时回退、距离分段选择

## 3. RoutePlan / RouteStop 数据模型与 Repository

- [x] 3.1 新建 `app/models/route/route_plan.py`：SQLAlchemy 模型 RoutePlan（对应 route_plans 表）
- [x] 3.2 新建 `app/models/route/route_stop.py`：SQLAlchemy 模型 RouteStop（对应 route_stops 表）
- [x] 3.3 新建 `app/repositories/route_plan_repo.py`：CRUD 操作（create_plan, get_plan, get_history, update_status, create_stops, update_stop_status）
- [x] 3.4 更新 `app/models/__init__.py` 注册新模型
- [x] 3.5 编写 Repository 单元测试：创建/查询/更新 route_plan 和 route_stops

## 4. TradeoffEngine — 权衡分析引擎

- [x] 4.1 新建 `app/services/tradeoff_engine.py`：TradeoffEngine 类，输入 top-K 候选路线（含六维评分），输出每条路线的 TradeoffResult
- [x] 4.2 实现 Gain/Sacrifice 计算逻辑：维度差距 >= 0.15 为显著，< 0.10 忽略
- [x] 4.3 实现中文标签生成器：维度名 + 方向 + 量化描述（如"环境安静·排队少"、"最快完成·仅需90分钟"）
- [x] 4.4 实现自然语言解释生成（规则模板）：1-2 句话，包含最突出 gain 和最主要 sacrifice，语气温和有陪伴感
- [x] 4.5 实现策略标签分配：恢复优先/探索优先/效率优先/美食优先/性价比优先，标签不重复
- [x] 4.6 定义 Pydantic Schema：TradeoffTag（dimension, direction, label, delta）、TradeoffResult（gains, sacrifices, explanation, route_label）
- [x] 4.7 编写 TradeoffEngine 单元测试：正常分析、无显著差异、标签不重复、解释语气

## 5. RouteOptimizer 升级 — 接入真实时间 + UGC + 差异化权重

- [x] 5.1 修改 `app/services/route_optimizer.py`：在计算 leg 时间时调用 AmapRouteClient 替换估算公式，失败时回退估算
- [x] 5.2 实现三种权重 preset（恢复优先/探索优先/效率优先），RouteOptimizer 生成 3 条路线时各用一种
- [x] 5.3 修改 CandidateRetriever：批量预取候选 POI 的 UGC FeatureVector（缓存优先，缺失用 0.5）
- [x] 5.4 实现真实时间参与 time_cost 维度计算
- [x] 5.5 实现营业时间逐站校验：出发时间 + 真实行程时间 → 检查每站营业时间，不可达 POI 标记并尝试替换
- [x] 5.6 编写升级后的 RouteOptimizer 集成测试：三条路线差异化、真实时间使用、营业时间校验

## 6. 管线编排 — 接入 TradeoffEngine + 持久化

- [x] 6.1 修改 `app/api/v1/routes.py`：plan 端点在 RouteOptimizer 之后调用 TradeoffEngine
- [x] 6.2 修改 routes.py：plan 端点在返回前调用 route_plan_repo 持久化 route_plan + route_stops
- [x] 6.3 修改 routes.py：adjust 端点更新已有 route_plan 的 constraint_json 和受影响的 route_stops
- [x] 6.4 修改 routes.py：replan 端点创建新 route_plan（原 plan 标记 abandoned）
- [x] 6.5 新增 `GET /api/v1/routes/{route_id}` 端点：查询单条路线详情
- [x] 6.6 新增 `GET /api/v1/routes/history?session_id=xxx` 端点：查询用户路线历史
- [x] 6.7 编写 API 集成测试：plan 返回含 tradeoff + route_id、adjust 更新 stops、replan 创建新 plan

## 7. 前端 — RouteResult 差异化展示

- [x] 7.1 更新 `go_now_frontend/src/services/apiService.ts`：RoutePlanData 类型增加 tradeoff 字段（gains, sacrifices, explanation, route_label）
- [x] 7.2 更新 `go_now_frontend/src/pages/Result.tsx`（或新建 RouteResult.tsx）：展示三条差异化路线卡片，每条含策略标签、Tradeoff gain/sacrifice 标签、推荐理由
- [x] 7.3 实现 Tradeoff 标签样式：gains 绿色背景、sacrifices 橙色背景
- [x] 7.4 实现"淘汰此 POI"操作：点击站点淘汰按钮 → 调用 replan 接口
- [x] 7.5 更新 replan 交互：成功后替换路线展示并显示新 Tradeoff 标签

## 8. 测试与验收

- [ ] 8.1 修复现有 75 条路线相关测试（适配新的 8 步管线签名）
- [x] 8.2 新增端到端验收测试：输入"想吃好但不想排队，三小时内" → 输出三条可执行路线，含 Tradeoff 标签与解释
- [x] 8.3 验证 TradeoffEngine 解释语气：温和、克制、有陪伴感，无说教/鸡汤
- [x] 8.4 验证路线持久化：plan 后查 DB 有记录，replan 后原 plan 状态为 abandoned
- [ ] 8.5 全部测试通过，标记 Propose 阶段完成
