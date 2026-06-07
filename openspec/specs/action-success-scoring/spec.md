## ADDED Requirements

### Requirement: ActionSuccessScore 数据模型
系统 SHALL 定义 `ActionSuccessScore`，包含六因子：accept_rate（float）、start_rate（float）、completion_rate（float）、repeat_rate（float）、avg_stay_duration（float）、avg_feedback_score（float）。所有因子范围 [0.0, 1.0]。

#### Scenario: 模型字段完整性
- **WHEN** 计算 ActionSuccessScore
- **THEN** MUST 包含全部六因子，每因子范围 [0.0, 1.0]

### Requirement: ActionSuccessScore 加权计算
系统 SHALL 提供加权计算方法：final_score = accept_rate × 0.25 + start_rate × 0.20 + completion_rate × 0.25 + repeat_rate × 0.10 + stay_duration_factor × 0.10 + feedback_factor × 0.10。

#### Scenario: 全部满分
- **WHEN** 所有因子均为 1.0
- **THEN** final_score MUST = 1.0

#### Scenario: 全部零分
- **WHEN** 所有因子均为 0.0
- **THEN** final_score MUST = 0.0

#### Scenario: 部分因子
- **WHEN** accept_rate=0.8, start_rate=0.6, completion_rate=0.9, repeat_rate=0.3, stay_duration_factor=0.7, feedback_factor=0.5
- **THEN** final_score MUST = 0.8×0.25 + 0.6×0.20 + 0.9×0.25 + 0.3×0.10 + 0.7×0.10 + 0.5×0.10 = 0.68

### Requirement: accept_rate 计算
accept_rate = route_select_count / route_view_count。无历史时返回 0.5（中性默认值）。

#### Scenario: 高接受率
- **WHEN** 用户查看 10 条路线，接受 8 条
- **THEN** accept_rate MUST = 0.8

#### Scenario: 无历史
- **WHEN** route_view_count = 0
- **THEN** accept_rate MUST = 0.5

### Requirement: start_rate 计算
start_rate = route_start_count / route_select_count。无历史时返回 0.5。

#### Scenario: 接受后全部开始
- **WHEN** 用户接受 5 条路线，全部开始
- **THEN** start_rate MUST = 1.0

### Requirement: completion_rate 计算
completion_rate = route_complete_count / route_start_count。无历史时返回 0.5。

#### Scenario: 部分完成
- **WHEN** 用户开始 6 条路线，完成 3 条
- **THEN** completion_rate MUST = 0.5

### Requirement: stay_duration_factor 归一化
stay_duration_factor = min(avg_stay_minutes / 120, 1.0)。120 分钟为满分基准。

#### Scenario: 长时间停留
- **WHEN** avg_stay_minutes = 150
- **THEN** stay_duration_factor MUST = 1.0（clamp 上限）

#### Scenario: 短时间停留
- **WHEN** avg_stay_minutes = 30
- **THEN** stay_duration_factor MUST = 0.25

### Requirement: feedback_factor 归一化
feedback_factor = avg_feedback_score / 5.0。feedback_score 范围 1-5。

#### Scenario: 高反馈
- **WHEN** avg_feedback_score = 4.5
- **THEN** feedback_factor MUST = 0.9
