## ADDED Requirements

### Requirement: Directed need dependency graph
The system SHALL maintain a directed graph of need relationships defined in `openspec/emotion/need_graph.yaml`. Four base needs (recovery, exploration, connection, release) SHALL be connected by edges of three types: enables, conflicts, requires.

#### Scenario: Enablement chain
- **WHEN** the user has recovered (recovery need satisfied) and exploration need is detected
- **THEN** the system recognizes the enablement chain (recovery → enables → exploration) and can recommend exploration spaces with higher confidence

#### Scenario: Conflict detection
- **WHEN** the user has high connection need (0.8) and high recovery need (0.7) simultaneously
- **THEN** the system detects the conflict edge (connection ← conflicts → recovery) and activates compound need resolution

#### Scenario: No edge between needs
- **WHEN** two needs have no defined edge between them
- **THEN** the needs are treated as independent; both are scored separately with no interaction effect

### Requirement: Compound need expression matching
The system SHALL define compound need expressions in the need graph YAML. Each expression specifies component needs with weights and a resolution strategy (compromise, sequence, hybrid).

#### Scenario: "Quiet social" compound need
- **WHEN** need_vector shows recovery=0.6 + connection=0.4 with no single dominant need
- **THEN** the system matches compound expression "quiet_social" and searches for places with low social_pressure + moderate connection_affinity (e.g., bookshop cafe, small gallery)

#### Scenario: "Active solitude" compound need
- **WHEN** need_vector shows exploration=0.5 + recovery=0.4 (solitude variant)
- **THEN** the system matches compound expression "active_solitude" and searches for solo-friendly outdoor spaces with light physical demand

#### Scenario: No compound match
- **WHEN** need_vector shows recovery=0.9 (single dominant need, no compound)
- **THEN** the system uses standard single-need resolution without compound expression matching

### Requirement: Need tension explanation
When a conflict between needs is detected, the system SHALL generate a tension explanation that is included in the explainability output. The explanation identifies the conflicting needs and suggests compromise spaces.

#### Scenario: Tension explanation generated
- **WHEN** recovery=0.7 and connection=0.6 conflict is detected
- **THEN** explainability output includes tension_description: "你可能既想休息又想找人聊聊，推荐一个安静但有温和社交氛围的地方"

#### Scenario: No tension — single dominant need
- **WHEN** recovery=0.9 with no competing need above 0.4
- **THEN** no tension explanation is generated; standard need explanation applies

### Requirement: Need graph weight learning from outcomes
Edge weights in the need graph SHALL be updated from behavioral outcomes. When a user acts on a recommendation that resolves a compound need, the corresponding edge weight increases. Weights are aggregated per-city with anonymization.

#### Scenario: Compound need success updates graph
- **WHEN** a user with "quiet_social" compound need visits a recommended bookshop cafe and reports positive outcome
- **THEN** the edge "recovery + connection → quiet_social" weight increases by delta ≤ 0.05, bounded [0.0, 1.0]

#### Scenario: Conflict resolution success
- **WHEN** a compromise space resolves a recovery↔connection tension with positive outcome
- **THEN** the conflict edge's resolution_strategy confidence increases, and the specific compromise space type gets affinity boost
