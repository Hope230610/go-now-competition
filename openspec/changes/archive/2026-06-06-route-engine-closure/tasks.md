## 1. Route Session State — Zustand Store

- [ ] 1.1 在 `go_now_frontend/src/store/useAppStore.ts` 新增 `RouteSessionStatus` 类型：`'idle' | 'selected' | 'in_progress' | 'completed' | 'abandoned'`
- [ ] 1.2 在 `AppStore` interface 新增 4 个状态字段：`activeRoute: RoutePlanData | null`、`routeSessionId: string | null`、`currentStopIndex: number`、`routeStatus: RouteSessionStatus`
- [ ] 1.3 在 `AppStore` interface 新增 4 个 setter：`setActiveRoute`、`setRouteSessionId`、`setCurrentStopIndex`、`setRouteStatus`
- [ ] 1.4 在 `AppStore` interface 新增 4 个 compound actions：`startRouteSession`、`arriveAtStop`、`completeRouteSession`、`abandonRouteSession`、`resetRouteSession`
- [ ] 1.5 实现 `startRouteSession(route: RoutePlanData)`：setActiveRoute + setRouteStatus('in_progress') + 调用 apiService.startRoute(route.route_id) + setRouteSessionId(response.event_id)，try/catch 包裹，失败时 toast 提示
- [ ] 1.6 实现 `arriveAtStop(stopIndex: number)`：setCurrentStopIndex(stopIndex)，记录 poi_arrive 事件（通过 submitRouteFeedback 或直接 fetch /route-actions/poi_arrive）
- [ ] 1.7 实现 `completeRouteSession(feedbackScore?: number)`：调用 apiService.completeRoute(routeSessionId, feedbackScore) + setRouteStatus('completed')，3 秒后 resetRouteSession()
- [ ] 1.8 实现 `abandonRouteSession(reason?: string)`：调用 apiService.abandonRoute(routeSessionId, reason) + setRouteStatus('abandoned')，3 秒后 resetRouteSession()
- [ ] 1.9 实现 `resetRouteSession()`：所有 route session 字段重置为初始值（null/0/'idle'）
- [ ] 1.10 导入 `RoutePlanData` 类型到 useAppStore.ts（从 apiService.ts）

## 2. RouteCard — "开始路线" 按钮

- [ ] 2.1 在 `go_now_frontend/src/components/route/RouteCard.tsx` 的 RouteCardProps 新增 `onStartRoute?: (route: RoutePlanData) => void` 和 `routeStatus?: RouteSessionStatus`、`isActive?: boolean` props
- [ ] 2.2 在展开区域底部（Adjustment Buttons 下方）新增"开始这条路线"按钮，主色渐变背景，仅在 routeStatus 为 'idle' 时显示
- [ ] 2.3 当 `isActive && routeStatus === 'in_progress'` 时，按钮区域替换为进度指示器："正在执行 · 第 {currentStopIndex + 1}/{stops.length} 站"
- [ ] 2.4 当 `!isActive && routeStatus === 'in_progress'` 时，显示"切换到此路线"次要按钮
- [ ] 2.5 按钮点击时调用 `onStartRoute(route)`，不直接调用 API（API 调用在 store action 中）
- [ ] 2.6 按钮样式：圆角、渐变背景（slate-700 → slate-600）、白色文字、hover 时亮度微增、disabled 状态半透明

## 3. RouteResult — 生命周期事件绑定

- [ ] 3.1 在 `go_now_frontend/src/pages/RouteResult.tsx` 从 useAppStore 解构 route session 状态：`activeRoute, routeStatus, currentStopIndex, startRouteSession, arriveAtStop, completeRouteSession, abandonRouteSession`
- [ ] 3.2 将 `startRouteSession` 作为 `onStartRoute` prop 传递给 RouteCard，将 `routeStatus` 和 `isActive` 也传入
- [ ] 3.3 新增"路线进行中"状态条组件（内联，不新建文件）：显示在页面顶部，包含当前站点名称 + "到达这里" 主按钮 + "完成路线" / "放弃路线" 次要按钮
- [ ] 3.4 "到达这里"按钮点击逻辑：调用 `arriveAtStop(currentStopIndex + 1)`，如果是最后一站，按钮文字变为"完成路线"
- [ ] 3.5 "放弃路线"按钮点击逻辑：弹出底部 Sheet（简单的 div overlay），提供预设原因选项（太累了 / 改主意了 / 天气不好 / 时间不够），选择后调用 `abandonRouteSession(reason)`，Sheet 右上角关闭按钮也可直接放弃（reason=null）
- [ ] 3.6 routeStatus 为 'completed' 或 'abandoned' 时，显示对应的反馈 toast（"路线已完成，感谢出行！" / "没关系，下次再出发"），3 秒后自动消失
- [ ] 3.7 路线进行中时，当前执行的 RouteCard 自动展开（expandedIndex 强制设为对应 index）
- [ ] 3.8 路线选择时（点击"开始这条路线"），如果已有 in_progress 的路线，先弹确认："当前路线将被放弃，确定切换？" 确认后 abandon 旧路线 + start 新路线

## 4. Seed Data Fix

- [ ] 4.1 在 `backend/app/db/seed_places.py` 的 SEED_DATA 中新增"购物中心中庭"：上海黄浦区，place_type=shopping_mall，lat=31.2360/lng=121.4810，tags=[社交, 室内, 热闹, 观察]，emotions=[{孤独, 社交充电}, {无聊, 社交充电}]
- [ ] 4.2 新增"市集广场"：上海静安区，place_type=market，lat=31.2310/lng=121.4500，tags=[探索, 户外, 热闹, 美食]，emotions=[{无聊, 文化探索}, {想散心, 社交充电}]
- [ ] 4.3 新增"深夜食堂"：上海徐汇区，place_type=food，lat=31.2050/lng=121.4400，tags=[美食, 温暖, 深夜, 安静]，emotions=[{疲惫, 美食治愈}, {孤独, 安静放松}]
- [ ] 4.4 新增"艺术展览馆"：上海浦东新区，place_type=museum，lat=31.2280/lng=121.4950，tags=[艺术, 室内, 安静, 拍照]，emotions=[{无聊, 文化探索}, {想散心, 文化探索}]
- [ ] 4.5 新增"独立书店"：上海长宁区，place_type=bookstore，lat=31.2180/lng=121.4200，tags=[安静, 室内, 文化, 独处]，emotions=[{低落, 安静放松}, {压力大, 安静放松}]
- [ ] 4.6 新增"城市骑行道"：上海浦东新区，place_type=park，lat=31.2150/lng=121.5050，tags=[运动, 户外, 骑行, 开阔]，emotions=[{压力大, 运动释放}, {想散心, 自然疗愈}]
- [ ] 4.7 新增"河畔咖啡"：上海普陀区，place_type=cafe，lat=31.2450/lng=121.4180，tags=[安静, 咖啡, 河景, 独处]，emotions=[{压力大, 安静放松}, {疲惫, 安静放松}]
- [ ] 4.8 验证 seed_place_scenes.py 中所有 13 条引用在 seed_places.py 中都有对应的 place name（grep 验证）

## 5. AMAP_API_KEY 验证

- [ ] 5.1 检查 `backend/.env.dev` 中 AMAP_API_KEY 是否已配置（非空、非占位符）
- [ ] 5.2 检查 `backend/app/core/config.py`（或对应配置文件）中 Settings 和 POIConfig 两处都声明了 AMAP_API_KEY（参考 MEMORY.md: amap_env_architecture）
- [ ] 5.3 运行一个 dry-run 测试：调用 poi_client 的搜索方法验证 API key 是否有效（不写入数据库）
- [ ] 5.4 如果 key 无效或未配置，在 tasks 完成报告中记录，不自动修改

## 6. Integration & Verification

- [ ] 6.1 端到端手动验证：首页输入情绪 → 路线规划结果 → 展开 RouteCard → 点击"开始这条路线" → 状态条出现 → 逐站"到达这里" → "完成路线" → 反馈 toast
- [ ] 6.2 验证放弃流程：路线进行中 → "放弃路线" → 原因 Sheet → 选择原因 → abandon 事件记录 → 状态重置
- [ ] 6.3 验证路线切换：路线 A 进行中 → 展开路线 B → 点击"切换到此路线" → 确认弹窗 → A abandon + B start
- [ ] 6.4 验证 seed 数据：运行 seed_places 后，检查所有 13 个 scene_id 在 place-scene 关联表中都有有效记录
- [ ] 6.5 验证 Zustand 状态：路线进行中切换到其他页面（如首页），再切回 RouteResult，路线状态应保留
