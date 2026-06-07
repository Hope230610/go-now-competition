## Why

aggressive-lifestyle-v2 的 Verification Report 暴露了 7 个 Critical 问题和影响行为学习闭环的 Warning。当前版本在功能层面已完成四大页面，但存在三个系统性风险：(1) 行为数据闭环不完整（ABANDONED 信号未进入学习），(2) 缺乏行为埋点无法回答"用户为什么没出门"，(3) 无漏斗指标无法验证产品核心假设。Beta Readiness 的目标是修复稳定性问题、建立观测体系、验证行为学习是否真正工作，然后冻结功能边界进入真实用户验证阶段。

## What Changes

- **P0 Bug Fix**: 修复 5 个验证问题（C1 days_since_last_outing、C2 冷启动鼓励语、C3 危机安全路径、W1 ABANDONED 行为重算、W6 IndexError），无 Breaking Change、无 Schema Migration
- **Behavior Telemetry**: 新增 18 个行为埋点事件覆盖 Discovery/GoNow/Action/Reflection/Profile 全链路，所有事件携带 user_id/timestamp/emotion/scene/location/session_id
- **Beta Funnel Dashboard**: 新增 `GET /api/v1/metrics/beta` 端点，计算 Emotion→Recommendation→Navigation→Departure→Arrival→Reflection 全漏斗转化率 + 7 天回访率
- **Behavior Learning Verification**: 验证 BehaviorAggregator/PreferenceProfile/MotivationalContext 在 ARRIVED 和 ABANDONED 信号下是否正确变化
- **Beta Freeze**: 完成后冻结功能边界，仅允许 Bug/Data/Performance 修改

## Capabilities

### New Capabilities
- `p0-stability-fixes`: 修复 Verification Report 中 5 个 P0 问题（C1/C2/C3/W1/W6）
- `behavior-telemetry`: 全链路行为埋点体系，18 个事件覆盖用户完整行为路径
- `beta-funnel-dashboard`: Beta 漏斗指标 API，计算全链路转化率和回访率
- `behavior-learning-verification`: 行为学习系统验证测试，确认信号→模型→推荐的完整管道工作

### Modified Capabilities
- `action-arrival-closure`: ABANDONED 信号必须触发 BehaviorAggregator.compute() 重算（W1 修复）

## Impact

**后端**: `session.py`(W1)、`encouragement_service.py`(C2/C3)、`user_profile_service.py`(C1)、`memory.py`(W6)、新增 `metrics.py` API、新增 telemetry event 定义
**前端**: `Discover.tsx`/`Home.tsx`/`Result.tsx`/`Footprint.tsx`/`Profile.tsx` 增加埋点调用、新增 `eventService.ts` 事件函数
**数据**: 无 Schema Migration，所有修改基于现有模型
**Governance**: 埋点数据遵循数据最小化原则，不采集用户输入原文，仅采集情绪标签和行为类型
