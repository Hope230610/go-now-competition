## Context

Home 页面 (`go_now_frontend/src/pages/Home.tsx`) 是一个单体组件，当前 IA 从上到下依次为：定位 toast → 危机遮罩 → 反馈提示 → 恢复卡片 → 问候语 → 情绪 Chip 行 → 输入框 → CTA 按钮 → 功能介绍卡片（附近探索 / 情绪引擎）。

问题：信息密度过高、AI 术语泛滥、情绪入口被弱化为辅助 Chip、CTA 使用系统语言。用户 3 秒内无法建立"这是帮我决定去哪的产品"的认知。

现有代码状态：
- 无独立子组件 — Hero/Chips/Input/CTA/FeatureCards 全部内联在 `Home.tsx`
- 情绪定义为 `const emotions = [{ label, icon }]` 数组（5 项）
- Zustand store (`useAppStore`) 管理 `userInput`、分析状态、推荐结果
- Layout 组件提供顶部 Header（LOGO + 标题）和底部导航

约束：纯前端 UI 重构，不涉及后端 API、数据库或 AI prompt 变更。

## Goals / Non-Goals

**Goals:**
- 用户 3 秒内理解产品核心价值："帮我决定去哪"
- 情绪表达成为首页第一视觉重心
- CTA 使用用户语言，成为唯一视觉焦点
- 消除 AI 术语，强化生活感
- 底部导航选中态更明确

**Non-Goals:**
- 不改动后端 API 或数据流
- 不新增 AI 分析进度、情绪雷达图等增强 AI 感的元素
- 不改动 `/analysis` 页面或结果页
- 不重构 Layout Header（LOGO 保留，仅调整 Home 页面内部结构）
- 不引入新依赖（Framer Motion 已有）

## Decisions

### D1: 拆分 Home.tsx 为独立子组件

**决策**：将内联 JSX 提取为 5 个独立组件文件。

**理由**：当前 `Home.tsx` 是单体组件，本次重构涉及 6 个区域的大幅修改。拆分后每个区域可独立开发和测试，减少合并冲突。

**组件拆分方案**：
| 新组件 | 职责 |
|--------|------|
| `HeroSection` | 标题 + 副标题 |
| `EmotionCardGrid` | 情绪卡片网格（替代 Chip 行） |
| `InputArea` | 输入框 + placeholder |
| `PrimaryCTA` | 主 CTA 按钮 |
| `SceneRecommendations` | 底部场景推荐（替代功能卡片） |

**替代方案**：保持单体组件直接修改 — 拒绝，因为 6 个区域同时改动会导致文件难以 review。

### D2: 情绪卡片采用 Emotion Card 而非增强 Chip

**决策**：将 Chip 升级为 Card 样式（更大点击区域、更强视觉存在感），支持 hover/tap/selected 三态。

**理由**：Chip 是辅助 UI 模式，Card 是内容承载模式。情绪表达是产品核心入口，需要 Card 级别的视觉权重。

**交互规格**：
- Hover: `transform: scale(1.03)`
- Tap (active): `transform: scale(0.97)`
- Selected: 阴影增强 + 边框高亮 + 背景色变化
- 使用 Framer Motion `whileTap` / `whileHover` 实现

### D3: CTA 不再依赖输入非空才可点击

**决策**：CTA 按钮始终可点击。无输入时点击 → 使用默认情绪上下文进入分析流程。

**理由**：当前 `disabled={userInput.trim() === ""}` 制造了不必要的摩擦。产品哲学是"降低决策压力"，用户可能只想点一下看看。

### D4: 场景推荐使用静态数据（V1）

**决策**：底部"最近适合"区域使用静态场景数据，不调用后端 API。

**理由**：V1 目标是验证 IA 重构的视觉效果和用户认知。动态推荐需要后端支持，属于后续迭代。静态数据足以建立"真实世界感"。

### D5: 底部导航选中态增强

**决策**：修改 `Layout.tsx` 中底部导航的选中样式 — 字号 +2px、weight 700、scale 1.08、translateY(-2px)。

**理由**：当前仅颜色变化在小屏设备上不够明显。轻量级改动，不影响其他页面。

## Risks / Trade-offs

| 风险 | 缓解 |
|------|------|
| 场景推荐静态数据缺乏个性化感 | V1 验证 IA 效果；V2 接入后端动态推荐 |
| CTA 始终可点击可能导致空输入分析 | 后端已有空输入兜底逻辑；或前端传入默认上下文 |
| 拆分组件增加文件数量 | 每个组件职责单一，< 100 行，可维护性提升 |
| 删除功能卡片可能丢失"附近探索"入口 | 该功能可通过底部导航"发现"Tab 访问 |
