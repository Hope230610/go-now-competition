## 1. Replanner 崩溃修复

- [x] 1.1 修复 `backend/app/services/route_planner/replanner.py:299` 元组解包：将 `scored_routes, _ = self._optimizer.optimize(...)` 改为 `scored_routes, _, _ = self._optimizer.optimize(...)`。Governance: 无影响，纯 bug fix。

- [x] 1.2 验证 replanner.py 中所有调用 optimize() 的位置均已使用 3 变量解包。Governance: 无影响。

## 2. QueueTolerance 映射统一

- [x] 2.1 修复 `backend/app/services/route_solver/solver.py` `_evaluate_queue()` 的 `tolerance_map`：将 key `"medium"` 改为 `"moderate"`，新增 `"none": 0.1`。Governance: 无影响，修正与枚举定义的一致性。

- [x] 2.2 修复 `backend/app/services/route_solver/scoring_utils.py` 的 `tol_map`：新增 `"high": 0.9` 条目。Governance: 无影响。

- [x] 2.3 修复 `backend/app/services/route_agent/intent_parser.py` 的 `queue_map`：新增 `"high": "high"` 条目。Governance: 无影响。

- [x] 2.4 修复 `backend/app/schemas/route.py` 中 `ParsedIntent.to_constraint_set()` 的 `queue_map`：新增 `"high": QueueTolerance.HIGH` 条目。Governance: 无影响。

- [x] 2.5 全局搜索确认无其他 QueueTolerance 映射遗漏（grep "medium" / "moderate" 在 route 相关文件中）。Governance: 无影响。

## 3. 全量测试修复

- [x] 3.1 运行 `pytest backend/tests/ -v --tb=short`，收集所有失败用例列表，按模块分类。Governance: 无影响。

- [x] 3.2 修复 Critical 级别失败（route 核心链路：optimizer、solver、scorer 相关测试）。Governance: 无影响。

- [x] 3.3 修复 High 级别失败（route planner、recovery route generator 相关测试）。Governance: 无影响。

- [x] 3.4 修复 Medium/Low 级别失败（非 route 模块测试、边缘场景）。Governance: 无影响。

- [x] 3.5 验证全量测试通过率 >= 95%。Governance: 无影响。

## 4. Replanner 测试覆盖

- [x] 4.1 新建 `backend/tests/test_replanner.py`，实现基础测试：正常重规划（4 站路线完成 2 站后 replan，验证返回路线包含已完成站点 + 新站点）。Governance: 无影响。

- [x] 4.2 实现 replanner 测试：时间约束压缩场景（用户多停留 40 分钟，验证新站点 dwell_time 之和 <= 剩余时间）。Governance: 无影响。

- [x] 4.3 实现 replanner 测试：跳过 POI 场景（completed_poi_ids 跳过第 2 站，验证系统正确处理）。Governance: 无影响。

- [x] 4.4 实现 replanner 测试：全部站点已完成（验证返回 400 错误）。Governance: 无影响。

- [x] 4.5 实现 replanner 测试：无效原始路线（验证返回 404 错误）。Governance: 无影响。

## 5. 前端 Replan 按钮

- [x] 5.1 在 `go_now_frontend/src/pages/RouteResult.tsx` 新增"重新规划"按钮，仅在有有效路线时显示。Governance: 无影响，前端 UI 变更。

- [x] 5.2 实现 handleReplan 函数：收集 original_route_id 和 completed_poi_ids，调用 `POST /routes/replan`，处理加载状态和重复点击防护。Governance: 无影响。

- [x] 5.3 实现 replan 成功后用新路线数据替换当前展示。Governance: 无影响。

- [x] 5.4 实现 replan 失败时的错误提示，保留原始路线不变。Governance: 无影响。

- [x] 5.5 端到端验证：启动前后端，完成路线后点击重新规划按钮，确认完整流程可用。Governance: 无影响。
