# Emotion Route Engine Polish — 端到端可演示化

## 背景

Emotion Route Intelligence 的后端核心 pipeline（V2）已全部完成：意图解析、情绪路由图、POI 双层检索、约束求解、路线优化、8 维评分、反馈学习闭环、行为洞察引擎。14 个服务文件均为生产级代码。

但当前系统距离**端到端可演示**仍存在 3 类关键缺口：

1. **数据密度** — POI 种子数据、UGC 特征向量、Place Emotion Profiles 未充分填充，导致检索候选池过小
2. **输出完整性** — V2 pipeline 不返回被淘汰 POI 的理由，新用户无冷启动默认画像
3. **前端交互** — 约束条件（时间/步行/排队/美食）硬编码，用户无法自定义；路线反馈按钮未连接

## 目标

在现有 V2 pipeline 基础上做 **最小改动** 实现端到端可演示：

| 目标 | 衡量标准 |
|------|---------|
| 候选 POI 池充足 | 上海核心区域 ≥50 个带 UGC 特征的 POI |
| 输出结构完整 | 路线 JSON 包含 eliminated_pois + 推荐理由 + 评分 |
| 冷启动可跑 | 新用户（无历史偏好）可直接生成有意义的路线 |
| 约束可配置 | 前端 UI 可设置时间/步行/排队/美食偏好 |
| 路线反馈闭环 | 用户可对路线点赞/踩，触发偏好学习 |

## 不在范围内

- 新的 AI Pipeline 步骤（Beta Freeze 限制）
- 新推荐策略
- 新页面或新 Tab
- 认证系统替换（仍使用 device_id）
- 生产级基础设施（Redis、队列等）

## 依赖

- 现有 V2 pipeline（RecoveryRouteGenerator.generate_v2）
- 高德 API（AmapClient）已接入
- PostgreSQL 数据库已就绪
- 前端 RouteResult 页面已存在
