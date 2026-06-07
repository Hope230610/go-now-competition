# intent-aware-policy

## Overview

Intent-aware policy modifier — adjusts PolicyDecision based on IntentSignal using Dampen strategy. Inserts between `select_policy()` and `calibrate()` in the pipeline.

Design principle: Intent = WANT, Behavior = CAN, Policy = WANT × CAN.

## Interface

### Input
- `policy: PolicyDecision` — output from select_policy()
- `intent: IntentSignal` — output from detect_intent_signal()

### Output
- `PolicyDecision` — possibly modified policy with audit trail

## Requirements

### Requirement: Intent-aware policy modifier
The system SHALL provide an `apply_intent_modifier()` pure function that adjusts a `PolicyDecision` based on `IntentSignal`, inserted between `select_policy()` and `calibrate()` in the pipeline.

#### Scenario: STAY intent dampens aggressive policy
- **WHEN** IntentSignal.intent_type is STAY AND confidence >= 0.7 AND PolicyDecision.policy is "direct_suggestion"
- **THEN** the modifier SHALL downgrade policy to "neutral_suggestion" with reasoning logged

#### Scenario: STAY intent dampens adventure policy
- **WHEN** IntentSignal.intent_type is STAY AND confidence >= 0.7 AND PolicyDecision.policy is "adventure_prompt"
- **THEN** the modifier SHALL downgrade policy to "neutral_suggestion"

#### Scenario: STAY intent preserves already-low policies
- **WHEN** IntentSignal.intent_type is STAY AND confidence >= 0.7 AND PolicyDecision.policy is in ("memory_reinforce", "gentle_push", "empathy_only", "reduce_density")
- **THEN** the modifier SHALL NOT change the policy (intent and behavior are aligned)

#### Scenario: GO_OUT intent upgrades frozen empathy
- **WHEN** IntentSignal.intent_type is GO_OUT AND confidence >= 0.7 AND PolicyDecision.policy is "empathy_only"
- **THEN** the modifier SHALL upgrade policy to "gentle_push" with strength 0.5

#### Scenario: GO_OUT intent preserves non-empathy policies
- **WHEN** IntentSignal.intent_type is GO_OUT AND PolicyDecision.policy is NOT "empathy_only"
- **THEN** the modifier SHALL NOT change the policy

#### Scenario: Weak intent signal defers to behavior
- **WHEN** IntentSignal.confidence < 0.6
- **THEN** the modifier SHALL NOT change the policy regardless of intent_type

#### Scenario: Ambivalent intent uses gentle_push
- **WHEN** IntentSignal.ambivalence >= 0.6
- **THEN** the modifier SHALL set policy to "gentle_push" with strength 0.5, regardless of original policy

#### Scenario: UNKNOWN intent passes through
- **WHEN** IntentSignal.intent_type is UNKNOWN AND ambivalence < 0.6
- **THEN** the modifier SHALL NOT change the policy

### Requirement: Modifier is a pure function
`apply_intent_modifier()` SHALL be a pure function with no side effects, no DB access, and no LLM calls. Execution time SHALL be < 1ms.

#### Scenario: Pure function contract
- **WHEN** apply_intent_modifier() is called with identical inputs
- **THEN** it SHALL return identical PolicyDecision outputs

### Requirement: Modifier reasoning is auditable
The modifier SHALL append its reasoning to PolicyDecision.reasoning, preserving the original reasoning from select_policy().

#### Scenario: Reasoning chain preserved
- **WHEN** the modifier changes a policy
- **THEN** PolicyDecision.reasoning SHALL contain both the original reasoning and the modifier's reasoning, separated by "; "

#### Scenario: Policy source marked
- **WHEN** the modifier changes a policy
- **THEN** PolicyDecision.policy_source SHALL be set to "intent_modifier"

### Requirement: Pipeline integration
The SpecBoundAIPipeline SHALL call `apply_intent_modifier()` between Step 2.1 (policy selection) and Step 2.2 (intervention calibration).

#### Scenario: Modifier called in pipeline
- **WHEN** the pipeline executes Steps 2.1 through 2.2
- **THEN** apply_intent_modifier() SHALL be called with the PolicyDecision from select_policy() and the IntentSignal from Step 1.2

#### Scenario: Modifier failure is non-blocking
- **WHEN** apply_intent_modifier() raises an exception
- **THEN** the pipeline SHALL use the original PolicyDecision from select_policy() and log the error
