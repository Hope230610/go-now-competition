## Why

当前路线规划系统是纯规则驱动的——ConstraintExtractor 用关键词匹配提取约束，RouteBuilder 用贪心策略组合 POI。这意味着：

1. **意图理解有限**：正则只能提取显式关键词（"3小时"、"不想排队"），无法理解隐式意图（"今天很烦"意味着需要低压力路线、"想吃点好的"意味着美食优先且有一定预算预期）
2. **路线缺乏智能推理**：贪心算法按 match_score 排序选择 POI，无法解释"为什么这个 POI 在这个位置"，路线是 POI 的堆砌而非有逻辑的旅程
3. **没有情绪恢复曲线约束**：虽然有 recovery_sequence 定义了 stop type 顺序，但实际 POI 选择不考虑"这个咖啡馆是安静的还是热闹的"——tag 区分不够精细
4. **偏好历史未注入**：PreferenceProfile 已有完整的偏好信号系统，但路线评分未利用它

Go Now 赛题要求展示"AI 为什么这样规划路线"。当前系统只能说"根据你的情绪推荐"，无法说"因为你最近经常去咖啡馆且当前需要安静环境，所以第一条是去XX咖啡馆"。

Route Agent V1 将路线规划从"规则组合"升级为"LLM 辅助决策"，让路线有 AI 推理能力。

## What Changes

### 新增模块（`backend/app/services/route_agent/`）

- **Intent Parser**：LLM 驱动的意图解析，替代 `constraint_extractor.py` 的关键词匹配。输出结构化 `ParsedIntent`（含 mood、primary_goal、companions、must_have、avoid 等 11 个字段），自动映射回 `ConstraintSet` 保持向后兼容
- **Route Planner Agent**：LLM 驱动的路线规划器，接收 ParsedIntent + CandidatePOIs + PreferenceProfile，生成 3 条候选路线，每条附带 LLM 推理的"为什么这样排"

### 新增域模型

- **Recovery Sequence Domain**（`backend/app/domain/emotion/recovery_sequence.py`）：将 `recovery_sequences.py` 中的 dataclass 升级为正式域模型，定义 STRESS→RELEASE→CALM→RETURN 四阶段恢复曲线，每个阶段有 emotion_target、scene_affinity_constraints、transition_signals
- **Place Emotion Tags**（`backend/app/domain/place/emotion_tags.py`）：定义 8 维标签体系（quiet、social、recovery、exploration、romantic、creative、nature、foodie），每个 POI 自动映射标签权重。复用并扩展现有 `SceneProfile` 的 5 维模型

### 修改模块

- **Route Scorer**：新增 `history_affinity` 维度（第 8 维），从 PreferenceProfile 注入用户历史偏好权重（如过去 30 天咖啡馆 18 次 → 咖啡馆类 POI 权重提升）
- **RecoveryRouteGenerator**：升级编排逻辑，接入 Intent Parser 和 Route Planner Agent，LLM 失败时降级到现有规则引擎
- **Preference Extraction**：扩展 `extract_for_user()` 支持按 place_type 聚合的访问频次信号

### 不变更

- **API 接口**：POST /routes/plan 请求/响应结构不变，前端零改动
- **现有 schema**：`ConstraintSet`、`RoutePlan`、`RouteStop` 等不变，新增 `ParsedIntent` schema 和 `history_affinity` breakdown 字段
- **RouteBuilder**：保留作为 LLM 降级 fallback
- **constraint_extractor.py**：保留作为 LLM 降级 fallback

## Capabilities

### New Capabilities

- `llm-intent-parsing`: LLM 驱动的用户意图解析——从自然语言中提取结构化意图（情绪目标、时间、食物需求、排队容忍度、同伴类型、必去/避免项），替代关键词匹配
- `llm-route-planning`: LLM 驱动的路线规划——基于意图 + 候选 POI + 偏好历史生成 3 条有推理的候选路线，每条解释"为什么这样排"
- `recovery-sequence-domain`: 情绪恢复序列域模型——STRESS→RELEASE→CALM→RETURN 四阶段恢复曲线，作为路线规划的硬约束
- `place-emotion-tags`: 地点情绪标签体系——8 维标签（quiet/social/recovery/exploration/romantic/creative/nature/foodie）× 权重映射
- `preference-injection`: 偏好注入评分——将 PreferenceProfile 的历史访问频次注入路线评分，新增 history_affinity 维度

### Modified Capabilities

- `route-scoring`: 新增第 8 维 history_affinity，从 PreferenceProfile 注入历史偏好权重

## Impact

- **后端新增目录**：`backend/app/services/route_agent/`（2 个文件：intent_parser.py、route_planner.py）
- **后端新增域模型**：`backend/app/domain/emotion/`、`backend/app/domain/place/`（2 个文件）
- **后端修改文件**：`recovery_route_generator.py`、`route_scorer.py`、`extraction_service.py`
- **新增 Prompt**：`backend/app/prompts/intent_parsing.txt`、`backend/app/prompts/route_planning.txt`
- **新增 Schema**：`ParsedIntent`（route.py 中），`history_affinity` 字段（RouteScoreBreakdown 中）
- **API**：无变更（向后兼容）
- **前端**：无变更
- **依赖**：无新增外部依赖，复用现有 GeminiClient
- **降级策略**：LLM 调用失败时自动降级到现有规则引擎，保证可用性
