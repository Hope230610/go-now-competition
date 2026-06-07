# 「现在就出发 | Go Now」项目规范文档

> 后端架构建设阶段

一个基于 AI 的情绪化出行决策助手。

项目定位不是地图工具，而是：**帮助用户从情绪状态走向行动状态的 AI 决策产品**。

核心目标不是导航，而是：

- 降低用户决策压力
- 提供情绪理解感
- 推动用户真正出门
- 完成「情绪 → 行动」的转变

当前项目已完成前端 Demo，现在正式进入**后端架构建设阶段**。

**技术栈：** React 19 · TypeScript · Zustand · TailwindCSS · Framer Motion · Gemini API（当前前端直连）

---

## 开发使命

你的职责不是快速堆功能，而是：

> **以「长期真实产品上线」为目标构建后端系统。**

---

## 一、项目核心原则

### 1. 这是 AI Native Product

AI 不是附属功能，AI 是产品核心逻辑本身。

以下能力必须是系统核心，不要把 AI 当成普通 chat completion：

- 情绪识别
- 场景推理
- 推荐生成
- 行为推动

### 2. 优先保证「产品体验感」

不要过度工程化。任何技术设计都必须服务于：

- 被理解感
- 低压力感
- 情绪陪伴感
- 推荐可信感

不要写「为了技术而技术」的架构。

### 3. 第一阶段优先做「可信 MVP」

当前目标**不是**：大规模并发 / 微服务 / 多 Agent / MCP / 多模态

**而是先验证：用户是否真的愿意把「现在该去哪」交给 AI。**

---

## 二、后端总体目标

后端应该成为 **AI 情绪决策引擎**，而不仅仅是 API Server。

```
用户输入
  → 情绪识别
  → 情绪结构化
  → 场景推理
  → 地点匹配
  → 推荐生成
  → 行为推动语生成
  → 返回结构化推荐结果
```

---

## 三、技术栈要求

| 层级 | 技术 |
|------|------|
| Web 框架 | FastAPI |
| 数据库 | PostgreSQL |
| ORM | SQLAlchemy |
| 数据验证 | Pydantic |
| 数据库迁移 | Alembic |
| 缓存（可选） | Redis |
| AI 接入 | Gemini API SDK |

项目必须：模块化 · 可扩展 · AI 逻辑与 API 分离 · Prompt 可维护 · 支持后续 Agent 化

---

## 四、目录结构

```
backend/
├── app/
│   ├── api/
│   ├── core/
│   ├── services/
│   ├── ai/
│   ├── emotion/
│   ├── recommendation/
│   ├── models/
│   ├── schemas/
│   ├── prompts/
│   ├── repositories/
│   ├── db/
│   └── utils/
├── tests/
├── alembic/
└── requirements/
```

> ❌ 不要把 AI Prompt 写死在路由里  
> ❌ 不要把业务逻辑堆进 controller

---

## 五、AI 架构原则

必须采用**「规则 + LLM」混合架构**，不要完全依赖 LLM 自由生成。

| 模块 | 策略 |
|------|------|
| 情绪标签 | 规则化 |
| 场景分类 | 规则化 |
| 地点标签 | 结构化 |
| 推荐语 | LLM 生成 |
| 行为推动语 | LLM 生成 |

---

## 六、系统建设优先级

### P1（必须优先完成）
- Emotion Taxonomy — 情绪分类体系
- Recommendation Engine — 推荐引擎
- Prompt Management — Prompt 管理
- Structured AI Output — 结构化输出

### P2
- 地点情绪标签系统
- 用户行为记录
- 推荐反馈系统

### P3
- 个性化学习
- 长期记忆
- AI Companion 化

---

## 七、Prompt 工程要求

**管理规范：**

- 所有 Prompt 独立文件管理
- 可版本化、可维护
- 禁止散落在代码中

**Prompt 必须强调：**

- 共情感与理解感
- 降低压力
- 不说教 · 不鸡汤 · 不强迫用户行动

**AI 语气要求：** 温和 · 克制 · 有陪伴感 · 不油腻 · 不过度心理咨询化

---

## 八、输出结构要求

AI 输出必须结构化，**禁止纯自然语言长文本**。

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

## 九、代码风格要求

**基本要求：** 高可读性 · 强类型 · 可测试 · 模块职责明确 · 不允许超长文件 · 不允许业务逻辑散落

**必须编写：**

- 类型定义
- Pydantic Schema
- Service 层
- Repository 层

---

## 十、开发原则

每次开发前，必须先分析：

1. 当前目标是什么？
2. 用户价值在哪里？
3. 是否符合产品哲学？

**再开始编码。**

不要直接生成大量代码，必须先：

> **设计 → 拆模块 → 明确边界 → 再实现**

---

## 十一、OpenSpec 全自动模块交付工作流

### 默认开发方式

新功能/模块开发的默认入口是 `/opsx:ship <方向描述>`，不再逐 skill 手动触发。

```
/opsx:ship 构建推荐反馈系统
```

### 流水线规则

| Phase | 名称 | 行为 |
|-------|------|------|
| 1 | Explore | 交互式探索方向，讨论方案。**不做任何实现。** |
| 2 | Propose | 自动生成 proposal/design/specs/tasks。**不问用户、不确认。** |
| 3 | Apply | 自动实现 tasks，独立任务并行拉 subagent。**不问用户、不确认。** |
| 4 | Verify | 自动验证完整性/正确性/一致性。**不问用户、不确认。** |
| 5 | Archive | 自动归档 change 并同步 delta specs。**不问用户、不确认。** |

### 核心原则

- **Phase 1 之后零交互** — explore 一旦收敛，直接一口气跑到 archive
- **不确认** — Phase 2-5 不提问、不等待、不等用户说"继续"
- **不暂停** — 只有遇到无法自行修复的阻断性错误才停
- **Subagent 并行** — apply 阶段自动拆解依赖图，独立任务并行跑 subagent

### 自动化深度

| 用户信号 | 停止点 |
|---------|--------|
| "设计" / "规划" / "出方案" | tasks.md 后停止 |
| "实现" / "开发" / "做出来" / 无明确信号 | 全流程到 archive |

### 职责边界

- **Claude 自行决定的**：技术方案、代码结构、文件组织、命名、错误处理策略
- **需要暂停确认的**：外部依赖不可用、环境配置缺失、无法自动修复的错误
---

## 十二、Beta Freeze（2026-06-04 启用）

### 冻结边界

当前版本进入 Beta 验证阶段。**禁止**新增以下内容：

- 新页面或新 Tab
- 新推荐策略
- 新 Prompt 体系
- 新的 AI Pipeline 步骤
- 新的外部依赖

### 允许的修改

- Bug Fix（已知问题修复）
- Data（埋点、指标、日志改进）
- Performance（性能优化）
- UX Polish（现有功能的体验打磨）

### 解冻条件

满足以下全部条件后可解冻：

1. 收集 100+ 真实用户行为数据
2. 行为学习验证通过（ARRIVED/ABANDONED 信号正确更新模型）
3. Beta 漏斗指标稳定（Recommendation→Arrival 转化率有基线数据）
4. Critical Issues 归零

### 核心验证目标

验证用户是否真正形成闭环：

关键指标：
- Recommendation → Navigation 转化率
- Navigation → Arrival 转化率
- 7 天回访率
- ABANDONED 信号是否进入行为学习
