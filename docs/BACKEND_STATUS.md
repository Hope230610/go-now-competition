# 「现在就出发 | Go Now」后端开发状态文档

> 更新日期：2026-05-15

---

## 一、项目定位

一个基于 AI 的情绪化出行决策助手。

核心目标不是导航，而是：

- 降低用户决策压力
- 提供情绪理解感
- 推动用户真正出门
- 完成「情绪 → 行动」的转变

---

## 二、技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React 19 · TypeScript · Zustand · TailwindCSS · Framer Motion |
| AI（当前） | Gemini API（前端直连，待迁至后端） |
| Web 框架 | FastAPI |
| 数据库 | PostgreSQL |
| ORM | SQLAlchemy 2.0（Typed ORM） |
| 数据验证 | Pydantic |
| 数据库迁移 | Alembic |
| AI 接入 | Gemini API SDK |
| 异步驱动 | asyncpg |

---

## 三、后端完成度总览

| 层级 | 状态 | 文件数 | 说明 |
|------|------|--------|------|
| ORM 模型（11 个实体） | **已完成** | 16 | 含完整关系、索引、约束 |
| 枚举类型（4 个） | **已完成** | 5 | SessionStatus / InputMethod / RecommendationStatus / FeedbackStatus |
| JSONB 类型定义（10 个 TypedDict） | **已完成** | 6 | 用于 JSONB 列的结构文档化 |
| Mixin（5 个） | **已完成** | 6 | ID / Timestamp / Immutable / SoftDelete / Trace |
| Alembic 迁移 | **已完成** | 1 | 11 表 + 4 ENUM + 25 索引 + 12 外键 |
| DB Session 工厂 | **已完成** | 2 | 异步引擎 + FastAPI 依赖注入 |
| `app/core/` — 配置与基础设施 | **未开始** | 0 | — |
| `app/api/` — FastAPI 路由 | **未开始** | 0 | — |
| `app/schemas/` — Pydantic 模型 | **未开始** | 0 | 空目录 |
| `app/services/` — 业务逻辑 | **未开始** | 0 | — |
| `app/ai/` — AI 接入层 | **未开始** | 0 | 空目录 |
| `app/prompts/` — Prompt 模板 | **未开始** | 0 | — |
| `app/repositories/` — 数据访问层 | **未开始** | 0 | — |
| `tests/` | **未开始** | 0 | — |
| `main.py` — 应用入口 | **未开始** | 0 | — |

---

## 四、数据模型概览

### 4.1 实体关系图

```
User (1) ──< (N) EmotionSession ──┬── EmotionSnapshot     (1:1, CASCADE)
                                   ├── EmotionAnalysis      (1:1, CASCADE)
                                   ├── Scenario             (1:1, CASCADE)
                                   ├── Recommendation       (1:1, CASCADE)
                                   │     ├── RecommendationItem──< ExplainabilityRecord (1:1, CASCADE)
                                   │     └── MotivationMessage                      (1:1, CASCADE)
                                   ├── AIReasoningTrace     (N:1, CASCADE)
                                   └── InteractionLog       (N:1, SET NULL)
```

### 4.2 核心状态机

```
EmotionSession:
  created → analyzing → reasoning → generating → completed | failed

Recommendation:
  generated → delivered → viewed → acted_on | expired | failed

FeedbackStatus:
  pending → submitted | expired
```

### 4.3 枚举定义

| 枚举 | 值 | PostgreSQL ENUM 名 |
|------|----|--------------------|
| `SessionStatus` | created, analyzing, reasoning, generating, completed, failed | `session_status` |
| `InputMethod` | text, voice, emoji | `input_method` |
| `RecommendationStatus` | generated, delivered, viewed, acted_on, expired, failed | `recommendation_status` |
| `FeedbackStatus` | pending, submitted, expired | `feedback_status` |

### 4.4 JSONB 列清单

| 表 | 列 | TypedDict | 可空 | 说明 |
|----|----|-----------|------|------|
| `emotion_snapshots` | `raw_input` | EmotionRawInput | NO | 用户原始输入 |
| `emotion_analyses` | `analysis_result` | EmotionAnalysisResult | NO | AI 分析结果（含 `_schema_version`） |
| `emotion_analyses` | `potential_needs` | PotentialNeeds | YES | AI 推断需求 |
| `scenarios` | `scenario_context` | ScenarioContext | NO | 上下文快照 |
| `scenarios` | `matched_rules` | ScenarioMatchedRules | YES | 规则匹配结果 |
| `recommendation_items` | `metadata` | RecommendationMetadata | YES | 评分明数据 |
| `explainability_records` | `emotion_match_detail` | （无 TypedDict） | NO | 情绪匹配详情 |
| `explainability_records` | `scenario_match_detail` | （无 TypedDict） | YES | 场景匹配详情 |
| `ai_reasoning_traces` | `input_payload` | ReasoningInputPayload | NO | AI 推理输入快照 |
| `ai_reasoning_traces` | `output_payload` | ReasoningOutputPayload | NO | AI 推理输出快照 |
| `interaction_logs` | `event_data` | InteractionEventData | YES | 事件负载 |

---

## 五、关系加载策略审计

| 策略 | 数量 | 关系 |
|------|------|------|
| `joined` | 6 | EmotionSession.{snapshot, analysis, scenario, recommendation}, Recommendation.motivation_message, RecommendationItem.explainability_record |
| `selectin` | 3 | User.emotion_sessions, EmotionSession.reasoning_traces, Recommendation.items |
| `select` | 9 | 所有反向引用（parent from child） |
| `noload` | 4 | EmotionSession.interaction_logs, Recommendation.user, InteractionLog.{session, user} |

- 所有 `joined` 均用于 1:1 关系 — 无过度 JOIN 风险
- 所有 `noload` 均在高容量或仅引用路径 — 无意外加载
- 推荐全链路查询（Session→Snapshot→Analysis→Scenario→Recommendation→Items→Explainability）只需 2 条 SQL

---

## 六、删除策略审计

| 父表删除 | 子表行为 | ondelete | ORM cascade | 正确性 |
|----------|----------|----------|-------------|--------|
| User | Sessions + Recommendations 级联 | CASCADE | save-update, merge | ✅ |
| EmotionSession | Snapshot/Analysis/Scenario/Recommendation/Traces 级联 | CASCADE | save-update, merge | ✅ |
| EmotionSession | InteractionLogs 保留 | **SET NULL** | save-update, merge | ✅ |
| Recommendation | Items + MotivationMessage 级联 | CASCADE | save-update, merge | ✅ |
| RecommendationItem | ExplainabilityRecord 级联 | CASCADE | save-update, merge | ✅ |

- ORM 层无 `"delete"` 或 `"delete-orphan"` — 删除传播完全由数据库外键处理
- User 软删除（`SoftDeleteMixin`）+ 部分索引确保活跃用户 email 唯一
- InteractionLog 审计追踪在父表删除后保留

---

## 七、数据库一致性审计结果

| 检查项 | 结果 |
|--------|------|
| 表数量（ORM vs 迁移） | 11/11 ✅ |
| 列数量 | 130/130 ✅ |
| 外键 | 12/12 ✅ |
| 索引 | 25/25 功能覆盖 ✅ |
| 枚举类型 | 4/4 ✅ |
| 关系完整性 | 22/22 ✅ |
| 唯一约束 | 全部匹配 ✅ |

### 已知结构性问题（1 个）

**S-1**: ORM 在 `emotion_sessions.user_id` 声明了 `index=True`，但迁移文件未创建对应的独立索引 `ix_emotion_sessions_user_id`。复合索引 `(user_id, started_at DESC)` 已通过最左前缀覆盖该查询模式，**功能上无影响**，但运行 `alembic revision --autogenerate` 会产生多余迁移。建议修复。

---

## 八、依赖清单

`requirements/base.txt`:

```
fastapi
uvicorn
sqlalchemy[asyncio]
asyncpg
alembic
pydantic
pydantic-settings
python-dotenv
google-generativeai
```

---

## 九、缺失项清单

| 缺失目录/文件 | 用途 | 必要性 |
|----------------|------|--------|
| `main.py` | FastAPI 应用入口 | P1 |
| `app/core/` | 环境配置、CORS、异常处理、安全 | P1 |
| `app/schemas/` | Pydantic 请求/响应模型 | P1 |
| `app/repositories/` | 数据访问封装 | P1 |
| `app/prompts/` | Prompt 模板文件 | P1 |
| `app/ai/` | Gemini 接入 + 结构化输出 | P1 |
| `app/services/` | 业务逻辑编排 | P1 |
| `app/api/` | FastAPI 路由 | P1 |
| `tests/` | 单元/集成测试 | P1 |
| `Dockerfile` | 容器化 | P2 |
| `.env.example` | 环境变量文档 | P2 |
| `pyproject.toml` | 项目元数据 + 构建配置 | P2 |

---

## 十、P1 开发路线（按依赖顺序）

```
Phase 1: 基础设施
  ├─ core/config.py        — Pydantic Settings（DATABASE_URL, GEMINI_API_KEY 等）
  ├─ main.py               — FastAPI 入口，挂载中间件
  └─ core/exceptions.py    — 全局异常处理

Phase 2: 数据访问层
  ├─ schemas/              — Pydantic 请求/响应模型
  └─ repositories/         — 按实体封装 CRUD 查询

Phase 3: AI 引擎（核心）
  ├─ prompts/              — 情绪分析、场景推理、推荐生成、行为推动语模板
  ├─ ai/                   — Gemini SDK 接入 + 结构化输出解析
  └─ ai/trace.py           — AIReasoningTrace 记录

Phase 4: 业务服务层
  ├─ services/emotion.py        — 情绪识别 + 结构化
  ├─ services/scenario.py       — 场景推理
  ├─ services/recommendation.py — 推荐生成
  └─ services/session.py        — 端到端编排

Phase 5: API 层
  └─ api/v1/               — RESTful 路由（至少跑通一条全链路）

Phase 6: 测试
  └─ tests/                — 单元测试 + 集成测试
```

---

## 十一、AI 架构原则

| 模块 | 策略 |
|------|------|
| 情绪标签 | 规则化 |
| 场景分类 | 规则化 |
| 地点标签 | 结构化 |
| 推荐语 | LLM 生成 |
| 行为推动语 | LLM 生成 |

---

## 十二、AI 输出结构要求

所有 AI 输出必须结构化，禁止纯自然语言长文本：

```json
{
  "emotion_analysis": {},
  "scenario_reasoning": {},
  "recommendation": {},
  "route_plan": {},
  "motivation_message": ""
}
```

---

## 十三、Prompt 管理规范

- 所有 Prompt 独立文件管理（`app/prompts/`）
- 可版本化、可维护
- 禁止散落在代码中
- AI 语气要求：温和 · 克制 · 有陪伴感 · 不油腻 · 不过度心理咨询化
- 不说教 · 不鸡汤 · 不强迫用户行动
