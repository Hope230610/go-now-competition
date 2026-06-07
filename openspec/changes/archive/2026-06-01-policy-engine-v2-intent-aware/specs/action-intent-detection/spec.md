## MODIFIED Requirements

### Requirement: Intent Detection Output
从用户输入文本中检测行动意图，输出 `IntentSignal` 结构化信号（替代原 `ActionIntent`）。

#### Scenario: Strong GO_OUT detection
- **WHEN** user input contains explicit GO_OUT pattern (想出去, 想透气, 想出门)
- **THEN** output IntentSignal with intent_type=GO_OUT, confidence=0.95, ambivalence=0.0

#### Scenario: Strong STAY detection
- **WHEN** user input contains explicit STAY pattern (不想出门, 不想出去, 想躺着)
- **THEN** output IntentSignal with intent_type=STAY, confidence=0.95, ambivalence=0.0

#### Scenario: Weak GO_OUT detection
- **WHEN** user input contains hedged GO_OUT language (好像想出去, 有点想走走, 可能想出门)
- **THEN** output IntentSignal with intent_type=GO_OUT, confidence=0.55, ambivalence=0.0

#### Scenario: Weak STAY detection
- **WHEN** user input contains hedged STAY language (有点不太想动, 好像不太想出去)
- **THEN** output IntentSignal with intent_type=STAY, confidence=0.55, ambivalence=0.0

#### Scenario: Ambivalent detection
- **WHEN** user input contains both GO_OUT and STAY signals (想出去但不想动, 又想走又不想出门)
- **THEN** output IntentSignal with intent_type=STAY (negation takes priority), confidence=0.5, ambivalence=0.8

#### Scenario: No intent signal
- **WHEN** user input matches neither GO_OUT nor STAY patterns
- **THEN** output IntentSignal with intent_type=UNKNOWN, confidence=0.0, ambivalence=0.0

#### Scenario: Backward compatibility
- **WHEN** existing code accesses IntentSignal.intent_type
- **THEN** it SHALL behave identically to ActionIntent.intent_type (same enum values)

## ADDED Requirements

### Requirement: Weak signal pattern detection
The intent detector SHALL recognize hedged/uncertain language patterns and assign lower confidence scores.

#### Scenario: Hedged GO_OUT patterns
- **WHEN** input matches patterns like "好像想出去", "有点想走走", "可能想出门"
- **THEN** confidence SHALL be 0.55 (vs 0.95 for explicit patterns)

#### Scenario: Hedged STAY patterns
- **WHEN** input matches patterns like "有点不太想动", "好像不太想出去", "大概不想出门"
- **THEN** confidence SHALL be 0.55

### Requirement: Ambivalence detection
The intent detector SHALL detect when user input contains conflicting intent signals.

#### Scenario: Mixed signals detected
- **WHEN** input matches both a GO_OUT pattern and a STAY pattern
- **THEN** ambivalence SHALL be >= 0.8 AND intent_type SHALL be STAY (negation priority)

#### Scenario: Ambivalence with no clear winner
- **WHEN** input contains uncertainty markers (不知道要不要, 有点矛盾, 纠结)
- **THEN** intent_type SHALL be UNKNOWN AND ambivalence SHALL be >= 0.6

### Requirement: IntentSignal data model
The system SHALL define an `IntentSignal` dataclass as the output of intent detection.

#### Scenario: IntentSignal fields
- **WHEN** intent detection completes
- **THEN** output SHALL contain: intent_type (ActionIntentType), confidence (float 0.0-1.0), ambivalence (float 0.0-1.0), matched_patterns (list[str])

#### Scenario: Backward compatibility with ActionIntent
- **WHEN** code checks IntentSignal.intent_type == ActionIntentType.GO_OUT
- **THEN** behavior SHALL be identical to checking ActionIntent.intent_type
