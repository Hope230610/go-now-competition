## 1. 测试基础设施准备

- [x] 1.1 审查现有 `tests/conftest.py`，确认 async httpx AsyncClient fixture 和测试数据库 fixtures 是否完整可用；补充缺失的 fixture（如 device_id fixture、mock GeminiClient fixture）— 无架构变更
- [x] 1.2 创建 `tests/e2e/conftest.py`，定义 E2E 测试专用 fixtures：`e2e_client`（httpx AsyncClient）、`seed_places`（预置带情绪标签的地点数据）、`seed_behavior_state`（预置不同行为状态的设备）、`mock_gemini`（返回预设结构化响应的 mock）— 无架构变更
- [x] 1.3 创建 `tests/e2e/` 目录结构，按业务域建立测试文件骨架：`test_analysis_pipeline.py`、`test_feedback_loop.py`、`test_behavior_control.py`、`test_safety.py`、`test_edge_cases.py`、`test_concurrent.py` — 无架构变更

## 2. 主流程 E2E 用例实现（P0）

- [x] 2.1 实现 `test_analysis_pipeline.py`：正常情绪分析请求测试 — 验证 POST /api/v1/sessions/analyze 返回 200 + 完整 AnalyzeResponse 结构（session_id、emotion_analysis、scenario_reasoning、recommendations、motivation_message、runtime_mode）— 无架构变更
- [x] 2.2 实现 `test_analysis_pipeline.py`：分析结果数据库持久化测试 — 验证 EmotionSession、EmotionAnalysis、Scenario、Recommendation、RecommendationItem、MotivationMessage 记录均写入且字段非空 — 无架构变更
- [x] 2.3 实现 `test_analysis_pipeline.py`：推荐项评分字段验证 — 验证每个 RecommendationItemResponse 包含 recommendation_item_id、title、description、reason、location_name、activity_type、estimated_time、emotion_match_score、scenario_fit_score — 无架构变更

## 3. 反馈闭环 E2E 用例实现（P0）

- [x] 3.1 实现 `test_feedback_loop.py`：外出反馈提交测试 — 先分析获得 session_id + recommendation_item_id，再提交 went_out=true + satisfaction=4，验证 Recommendation 和 BehaviorState 更新 — 无架构变更
- [x] 3.2 实现 `test_feedback_loop.py`：逐项推荐反馈测试 — 验证 POST /recommendations/{item_id}/feedback 提交 like/dislike/skip，检查 RecommendationFeedback 记录正确写入（explicit, feedback_value 1.0/0.0/0.2）— 无架构变更
- [x] 3.3 实现 `test_feedback_loop.py`：隐式反馈（dwell）测试 — 验证 dwell_seconds >= 3.0 时记录有效隐式反馈 — 无架构变更
- [x] 3.4 实现 `test_feedback_loop.py`：反馈统计聚合测试 — 验证 get_feedback_stats 返回 total_feedbacks、success_rate、place_type_success、data_points_by_type — 无架构变更

## 4. 行为控制层 E2E 用例实现（P1）

- [x] 4.1 实现 `test_behavior_control.py`：冷启动默认策略测试 — 新设备无历史数据，验证 intervention_policy 为 neutral_suggestion、intervention_strength 在 0.0-1.0 — 无架构变更
- [x] 4.2 实现 `test_behavior_control.py`：历史行为触发个性化策略测试 — 预置 5+ 次成功外出反馈，验证干预策略与冷启动不同 — 无架构变更
- [x] 4.3 实现 `test_behavior_control.py`：行为事件记录触发状态转换测试 — 记录点击事件后验证 InteractionLog 写入和 BehaviorState 变化 — 无架构变更

## 5. 安全与危机检测 E2E 用例实现（P0）

- [x] 5.1 实现 `test_safety.py`：危机关键词拦截测试 — 发送含危机关键词的请求，验证 runtime_mode=crisis_lock、返回热线信息、无推荐列表 — 无架构变更
- [x] 5.2 实现 `test_safety.py`：安全状态升级与锁定测试 — 同一设备 24h 内发送 2 次危机请求，验证 SafetyState.safety_level 升级为 LOCKED，第 3 次请求直接返回安全响应 — 无架构变更
- [x] 5.3 实现 `test_safety.py`：注入攻击拦截测试 — 发送含 prompt injection 的请求，验证安全层拦截或 runtime_mode 非 normal — 无架构变更

## 6. 边界与异常场景 E2E 用例实现（P1）

- [x] 6.1 实现 `test_edge_cases.py`：空文本请求验证 — POST body text="" 返回 422 — 无架构变更
- [x] 6.2 实现 `test_edge_cases.py`：超长文本请求验证 — text 超 2000 字符返回 422 — 无架构变更
- [x] 6.3 实现 `test_edge_cases.py`：缺少必填字段验证 — body {} 返回 422 — 无架构变更
- [x] 6.4 实现 `test_edge_cases.py`：无效 session_id 反馈验证 — 返回 404 或 400 — 无架构变更
- [x] 6.5 实现 `test_edge_cases.py`：无效 recommendation_item_id 反馈验证 — 返回 404 — 无架构变更
- [x] 6.6 实现 `test_edge_cases.py`：重复反馈提交处理验证 — 同一 item_id 先 like 后 dislike，验证最终状态 — 无架构变更
- [x] 6.7 实现 `test_edge_cases.py`：AI 返回异常数据管道降级测试 — mock 返回非 schema 文本，验证 runtime_mode=degraded 且不返回 500 — 无架构变更

## 7. Pending Feedback 与实验集成 E2E 用例实现（P1）

- [x] 7.1 实现 `test_feedback_loop.py`：pending_feedback 附带测试 — 先分析 A 不反馈，再分析 B，验证 B 响应 pending_feedback 非空 — 无架构变更
- [x] 7.2 实现 `test_feedback_loop.py`：已反馈不触发 pending_feedback 测试 — 分析 A 后提交反馈，再分析 B，验证 pending_feedback 为 null — 无架构变更
- [x] 7.3 实现 `test_analysis_pipeline.py`：A/B 实验上下文传播测试 — 请求携带 X-Experiment-Id header，验证 EmotionSession.experiment_context 和 BehaviorPolicyLog.experiment_id 记录 — 无架构变更

## 8. 并发场景 E2E 用例实现（P2）

- [x] 8.1 实现 `test_concurrent.py`：多 session 并行分析测试 — 同一设备并发发送 3 个分析请求，验证均返回 200 且各自 session_id 唯一 — 无架构变更
- [x] 8.2 实现 `test_concurrent.py`：反馈与新分析并发提交测试 — 同时提交反馈和新分析请求，验证无数据竞争或死锁 — 无架构变更
