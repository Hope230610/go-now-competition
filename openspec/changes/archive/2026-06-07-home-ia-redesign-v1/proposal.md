## Why

Home 页面当前信息架构过载：品牌、输入框、情绪标签、功能介绍卡片、导航同时争夺用户注意力，导致用户 3 秒内无法理解产品核心价值（"帮我决定去哪"）。AI 术语（"情绪引擎"、"AI 分析"、"智能推荐"）泛滥，用户感知为 GPT 套壳而非生活方式产品。情绪表达作为核心入口被弱化为辅助 Chip，CTA 使用系统语言（"开始推荐"）而非用户语言。

## What Changes

- **Hero 区重构**：删除品牌 LOGO + 旧标题，替换为用户视角标题（"今天想去哪待会？"）+ 降低决策压力的副标题，高度从 ~220px 压缩至 ~120px
- **情绪入口升级**：Chip 标签升级为 Emotion Card，提升为页面第一视觉重心，支持 hover/tap/selected 多态交互
- **输入框重构**：Placeholder 改为情绪化场景描述（"刚下班有点累"），高度增至 160px，成为第二视觉中心
- **CTA 重写**：删除"开始推荐"，替换为"帮我做决定"，高度 72px / 20px / 700 weight，成为唯一视觉焦点
- **功能介绍卡片删除**：移除"附近探索"、"情绪引擎"等 AI 术语卡片
- **替换为场景推荐**：底部展示"最近适合"真实场景（河边散步、安静咖啡馆等），增强真实世界感
- **底部导航微调**：选中态字号 +2px / weight 700 / scale 1.08 / 轻微上浮

## Capabilities

### New Capabilities
- `home-ia-redesign`: Home 页面信息架构重构，涵盖 Hero、情绪入口、输入区、CTA、场景推荐、底部导航的完整重设计

### Modified Capabilities

（无现有 spec 级需求变更——本次为纯前端 UI 重构，不涉及后端 API 或运行时行为变更）

## Impact

- **前端代码**：`Home.tsx` 主页面组件及子组件（Hero、EmotionChips → EmotionCard、InputArea、CTA、FeatureCards → SceneRecommendations、BottomNav）
- **样式**：TailwindCSS 类名调整，新增 Emotion Card 动画样式
- **状态管理**：Zustand store 中情绪选择状态结构可能微调
- **无后端影响**：不涉及 API 变更、数据库迁移或 AI prompt 修改
- **Governance**：纯前端变更，无运行时治理边界影响
