## Context

Result Page 的灰色占位区域（`Result.tsx:169`）是推荐体验中最显眼的视觉空白。后端已具备丰富的情绪数据（valence、arousal、intensity、7类情绪分类、5维空间词汇表）和地点数据（place_type、contextual_attrs），但推荐响应完全不含视觉信息。

当前数据流：

```
EmotionAnalysis(valence, arousal, intensity)
  + Scenario(scenario_type, time_of_day)
  + Place(place_type, contextual_attrs)
      │
      ▼
  RecommendationItemResponse (纯文本，无视觉)
      │
      ▼
  Result.tsx → 灰色占位 + 硬编码 emoji
```

目标数据流：

```
EmotionAnalysis + Scenario + Place
      │
      ▼
  EmotionVisualMapper (新增)
      │
      ▼
  VisualConfig { image_url, filter_params }
      │
      ├──▶ RecommendationItemResponse.visual (API 扩展)
      │
      ▼
  EmotionSpacePortal (前端组件)
      │
      ▼
  多层渲染: 底图 + CSS filter + gradient overlay + noise texture
```

## Goals / Non-Goals

**Goals:**
- 将情绪数据映射为可消费的视觉配置（VisualConfig），作为推荐响应的一部分返回
- 替换 Result.tsx 灰色占位区域为情绪化实景渲染
- 建立情绪→视觉的映射规则体系，可在后续迭代中扩展
- 保持零新增外部依赖（CSS filter + gradient overlay 纯前端实现）

**Non-Goals:**
- 不做 AI 实时生图（V4 阶段）
- 不做粒子系统 / 动态天气 / 时间感覆盖层（V2 阶段）
- 不做用户个性化视觉偏好学习（V3 阶段）
- 不做地图集成作为主体视觉
- 不修改 EmotionAnalysis 或 Scenario 的数据模型
- 不新增数据库表或迁移

## Decisions

### D1: EmotionVisualMapper 为纯函数服务，无状态

**选择：** 无类实例化的纯函数模块，输入数据结构 → 输出 VisualConfig。

**替代方案：** 有状态的 class，缓存历史映射结果。

**理由：** 与 `policy_engine.py` 一致的模块风格。VisualConfig 是确定性计算（规则映射），无需缓存。每次请求独立，无副作用。符合现有架构的无状态服务模式。

### D2: VisualConfig 在后端生成，前端只负责渲染

**选择：** 后端 EmotionVisualMapper 计算完整 VisualConfig（含 image_url + 所有滤镜参数），通过 API 返回。前端 EmotionSpacePortal 组件只消费 VisualConfig，不做额外计算。

**替代方案 A：** 前端自行计算滤镜参数（后端只返回原始情绪数据）。
**替代方案 B：** 后端生成合成图片（服务端图片处理）。

**理由：**
- 替代方案 A 导致视觉逻辑分散在前后端，难以维护一致性，且未来接入 AI 生图时前端无法承担。
- 替代方案 B 延迟高（图片处理 + CDN 上传），MVP 阶段成本不合理。
- 推荐方案将"决策"（选什么图、用什么参数）留在后端，"渲染"（怎么叠加 CSS）交给前端。职责清晰。

### D3: 图库采用确定性选择策略，不用随机

**选择：** `(place_type, mood_category)` → 固定图库索引映射。同一情绪 + 同一地点类型，每次返回相同的图片。

**替代方案：** 从候选池中随机选择。

**理由：**
- 确定性行为便于测试和调试。
- 用户反复看到相同场景不会感到不一致（"上次推荐的咖啡馆也是这张图"反而是信任锚点）。
- 避免随机选图导致的情绪错配风险（随机到一张暗调图片配积极情绪）。

### D4: 滤镜强度有安全上限，防止过度美化

**选择：`filter_intensity` 以 0.6 为上限（MVP 阶段），不允许超过此阈值。

**替代方案：** 无上限，完全由情绪强度驱动。

**理由：** explore 阶段识别的核心风险是"滤镜过度 → 用户到现场发现落差 → 信任崩塌"。0.6 上限确保滤镜是"氛围增强"而非"失真美化"。高情绪强度（intensity > 0.7）时滤镜强度不线性增长，而是对数增长，趋近但不超过上限。

### D5: fallback 使用品牌色渐变，不使用外部占位图

**选择：** 当图库无匹配或图片加载失败时，回退到基于情绪类别的品牌色渐变背景（从现有 EmotionLegend 颜色体系推导）。

**替代方案：** 使用通用占位图（如纯灰色、通用风景图）。

**理由：**
- 品牌色渐变已在 ResumeCard、ReflectionPrompt 中验证过视觉效果。
- 渐变可由情绪类别确定性推导，无外部依赖。
- 比灰色占位有更强的情绪传达。

### D6: 多层渲染管线采用 CSS-only 方案

**选择：** 前端渲染使用 CSS `filter` + `background` + `::after` pseudo-element overlay，不引入 Canvas 或 WebGL。

**替代方案：** Canvas 2D 合成或 WebGL shader。

**理由：**
- MVP 阶段效果需求（blur、brightness、contrast、色相旋转、渐变叠加）完全在 CSS filter 能力范围内。
- CSS 方案可被 Framer Motion 动画驱动，实现卡片切换时的平滑过渡。
- 零新增依赖。
- 性能：CSS filter 由 GPU 加速，不阻塞主线程。

### D7: Image URL 使用相对路径指向前端 public 目录

**选择：** 精选图库存放在 `go_now_frontend/public/images/emotion-spaces/`，VisualConfig 中 image_url 为相对路径（如 `/images/emotion-spaces/cafe_warm_01.jpg`）。

**替代方案：** 外部 CDN 或对象存储。

**理由：**
- MVP 阶段图片总量约 60-100 张，不需要 CDN。
- 避免引入外部图片服务依赖。
- 本地路径便于开发调试。
- V2 阶段可平滑迁移到 CDN（只改 URL 前缀）。

## Risks / Trade-offs

**[滤镜强度校准] →** 0.6 上限是经验值，缺乏数据支撑。缓解：通过 feedback 系统收集"地点与预期一致性"数据，后续用数据校准。MVP 阶段保守优先。

**[图库覆盖不足] →** 60-100 张图可能无法覆盖所有 place_type × mood 组合（7 情绪 × ~10 地点类型 = 70 种组合）。缓解：fallback 渐变确保任何组合都有可用视觉，不会出现空白。

**[情绪-图片映射主观性] →** 哪张咖啡馆图片代表"疲惫时的温暖"，这带有主观判断。缓解：由产品/设计人工标注初始图库，不做自动化映射。

**[前端 CSS filter 浏览器兼容性] →** `backdrop-filter` 和 `filter` 在旧浏览器上可能不支持。缓解：MVP 目标用户为移动端现代浏览器，兼容性风险低。降级方案为纯渐变背景。

**[图片加载性能] →** 1:1 aspect-ratio 图片在移动端可能较大。缓解：图片预处理为 WebP 格式 + 适当压缩（~100-200KB/张），使用 `loading="lazy"` 和 `srcset` 响应式加载。

## Open Questions

1. **图库标注工作流：** 初始 60-100 张图片由谁筛选和标注？是设计团队人工处理，还是需要建立标注工具？
2. **多推荐卡片切换时的视觉过渡：** 用户在横向滑动切换推荐时，视觉区域是否需要平滑过渡动画？如果是，需要设计跨卡片的色彩/图片过渡策略。
3. **图片与 recommend item 的绑定时机：** VisualConfig 在推荐生成时一并计算（增加推荐延迟），还是在推荐返回后由独立 service 计算（串行请求）？前者更一致但增加单次延迟，后者可并行但引入额外请求。
