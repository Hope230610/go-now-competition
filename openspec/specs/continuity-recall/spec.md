## ADDED Requirements

### Requirement: Successful outing definition for recall
The system SHALL define a "successful outing" as a `Recommendation` record where `went_outcome = True` AND `mood_after NOT IN ('worse', None)`. This definition SHALL be used exclusively for memory recall filtering and SHALL NOT modify the existing success definition used by `behavior-statistics` or `minimal-scoring`.

#### Scenario: Positive outing qualifies for recall
- **WHEN** a Recommendation has `went_outcome=True` and `mood_after='better'`
- **THEN** the outing qualifies as a successful outing for memory recall

#### Scenario: Neutral outing qualifies for recall
- **WHEN** a Recommendation has `went_outcome=True` and `mood_after='same'`
- **THEN** the outing qualifies as a successful outing for memory recall

#### Scenario: Negative outcome excluded from recall
- **WHEN** a Recommendation has `went_outcome=True` and `mood_after='worse'`
- **THEN** the outing SHALL NOT qualify as a successful outing for memory recall

#### Scenario: No mood feedback excluded from recall
- **WHEN** a Recommendation has `went_outcome=True` and `mood_after=None`
- **THEN** the outing SHALL NOT qualify as a successful outing for memory recall

#### Scenario: Failed outing excluded from recall
- **WHEN** a Recommendation has `went_outcome=False`
- **THEN** the outing SHALL NOT qualify as a successful outing for memory recall

### Requirement: Memory recall query
The system SHALL query the single most recent successful outing for a given user within a 14-day lookback window. The query SHALL join `EmotionAnalysis` (via `EmotionSession`) to obtain the user's emotion state at the time of the outing.

#### Scenario: Recent successful outing found
- **WHEN** a user has a successful outing 3 days ago with `mood_after='better'` and `EmotionAnalysis.primary_emotion='anxious'`
- **THEN** the recall query returns one result with time_delta, emotion_state, activity_type, location_name, and outcome

#### Scenario: No qualifying outing within 14 days
- **WHEN** a user's most recent successful outing was 20 days ago
- **THEN** the recall query returns no results

#### Scenario: Cold start — no outings
- **WHEN** a user has no completed recommendations with `went_outcome=True`
- **THEN** the recall query returns no results

### Requirement: Memory snippet as string-appended field
The memory snippet SHALL be a formatted STRING appended to the final output of `format_behavioral_context_for_prompt()`. The memory snippet SHALL NOT be a structured field in the `behavioral_context` dict. The `build_memory_context()` function SHALL return an optional string. The `format_behavioral_context_for_prompt()` function SHALL accept this string as a parameter and concatenate it to the statistics output.

#### Scenario: Memory appended to formatted string
- **WHEN** `build_memory_context()` returns a non-empty string
- **THEN** `format_behavioral_context_for_prompt()` appends it after the statistics block with a blank line separator

#### Scenario: No structured key in context dict
- **WHEN** memory enrichment is active
- **THEN** `context.behavioral_context` dict SHALL NOT contain a `memory_snippet` key
- **AND** the memory string SHALL only exist in the formatted output string

#### Scenario: Prompt receives flat string
- **WHEN** the formatted behavioral context is rendered into the motivation prompt
- **THEN** the LLM receives a single flat string containing statistics + optional memory block
- **AND** no JSON structure or dict nesting is visible to the LLM

### Requirement: Memory snippet formatting
The system SHALL format a qualifying memory recall into a natural language snippet. The snippet SHALL include: time reference, emotion state, activity, and outcome. The snippet SHALL be a plain text string, not JSON.

#### Scenario: Standard memory snippet
- **WHEN** the recall query returns `time_delta="3 days ago"`, `emotion="anxious"`, `activity="a quiet walk by the waterfront"`, `outcome="felt better"`
- **THEN** the formatted snippet is: `[Memory]\n3 days ago, when you felt anxious, you went for a quiet walk by the waterfront. You felt better afterward.`

#### Scenario: Missing location falls back to activity type
- **WHEN** the recall query returns no `location_name` but has `activity_type="walk"`
- **THEN** the snippet uses the activity type description without a specific location name

### Requirement: Behavioral context enrichment
The system SHALL call `build_memory_context()` in `pipeline_adapter.py` AFTER `load_behavioral_context()` and pass the result to `format_behavioral_context_for_prompt()` as a string parameter. The formatter SHALL concatenate the memory string to the statistics output. When no qualifying memory exists, `format_behavioral_context_for_prompt()` SHALL accept an empty string and output statistics only.

#### Scenario: Memory block appended to context
- **WHEN** a qualifying memory recall exists and `behavioral_context` contains statistical summary
- **THEN** the formatted output contains the statistical summary followed by a `[Memory]` block

#### Scenario: No memory — context unchanged
- **WHEN** no qualifying memory recall exists
- **THEN** `format_behavioral_context_for_prompt()` returns only the statistical summary (current behavior)

#### Scenario: Recommendation prompt unaffected
- **WHEN** memory enrichment is active
- **THEN** the recommendation prompt receives no memory data (recommendation remains stateless)

### Requirement: Recall safety boundary
The system SHALL enforce a hard boundary: no outing with `mood_after='worse'` SHALL ever appear in a memory snippet, regardless of other positive signals. If the only available outings are negative or have no mood data, the system SHALL inject no memory block.

#### Scenario: Only negative history — no memory injected
- **WHEN** a user has only outings with `mood_after='worse'` or `mood_after=None`
- **THEN** no memory snippet is injected into `behavioral_context`

#### Scenario: Mixed history — only positive recalled
- **WHEN** a user has outings with both `mood_after='better'` and `mood_after='worse'`
- **THEN** only the most recent outing with `mood_after != 'worse'` is recalled

### Requirement: Memory priority rule
The system SHALL enforce a priority rule for the motivation prompt when both behavioral statistics and memory snippet are present: memory_snippet SHALL influence narrative tone (what the LLM says), BUT behavioral statistics SHALL govern emotional intensity calibration (how strongly the LLM responds). The prompt instruction SHALL explicitly state: "Use the memory snippet for narrative tone only. Use behavioral statistics for emotional intensity calibration."

#### Scenario: Stats and memory both present
- **WHEN** behavioral_context contains both statistics (success_rate: 30%) and memory ("you felt better after going out")
- **THEN** the LLM uses the memory for narrative warmth but calibrates emotional intensity based on the low success rate

#### Scenario: Stats override memory for intensity
- **WHEN** behavioral_context shows "Momentum trend: downward" and memory shows "felt better"
- **THEN** the LLM SHALL NOT express optimistic intensity — the downward trend governs intensity

### Requirement: Cold-start neutral continuity
The system SHALL prevent personality discontinuity between memory-active and memory-inactive sessions. When no memory snippet is available, `format_behavioral_context_for_prompt()` SHALL append a neutral continuity phrase: "最近几天你主要在处理日常状态。" This phrase SHALL NOT contain personalization, inference, or emotional judgment. It serves as a presence anchor to maintain system "aliveness."

#### Scenario: Cold start — neutral phrase appended
- **WHEN** no qualifying memory exists and `build_memory_context()` returns empty string
- **THEN** `format_behavioral_context_for_prompt()` appends the neutral continuity phrase after statistics

#### Scenario: Memory exists — no neutral phrase
- **WHEN** a qualifying memory exists
- **THEN** the neutral continuity phrase SHALL NOT appear (memory replaces it)

#### Scenario: Neutral phrase is not personalization
- **WHEN** the neutral continuity phrase is rendered
- **THEN** it SHALL NOT reference specific user data, emotions, or behaviors
- **AND** it SHALL be identical for all users in cold-start state

### Requirement: Memory recall observability
The system SHALL log memory recall events via structlog with fields: `user_id`, `recall_found` (bool), `memory_injected` (bool), `outings_eligible` (int). Additionally, when an experiment suppresses memory injection, the system SHALL log an `experiment.memory_suppressed` event with `user_id` and `variant`.

#### Scenario: Recall event logged
- **WHEN** the memory enrichment function executes
- **THEN** a structlog event `pipeline.memory_recall` is emitted with the fields above

#### Scenario: Experiment suppression logged
- **WHEN** the session has `experiment_context.variant="Control"` and a qualifying memory recall was suppressed
- **THEN** a structlog event `experiment.memory_suppressed` is emitted with `user_id` and `variant="Control"`
