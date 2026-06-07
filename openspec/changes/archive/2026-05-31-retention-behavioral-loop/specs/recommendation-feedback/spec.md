## MODIFIED Requirements

### Requirement: In-card reaction UI (added from tiny-behavioral-loop)
The frontend SHALL render three reaction buttons (positive / neutral / negative) on each recommendation card in the Result page. These buttons SHALL call the existing explicit feedback endpoint and additionally fire `feedback_tapped` events via the behavior event service.

#### Scenario: Reaction button renders on card
- **WHEN** a recommendation card is displayed in the Result page
- **THEN** three reaction buttons are visible: a heart icon (positive), a neutral face icon (neutral), and a dismiss icon (negative)

#### Scenario: Single-tap reaction with visual feedback
- **WHEN** the user taps a reaction button
- **THEN** the tapped button provides immediate visual state change (filled/highlighted) and the API calls fire without blocking the UI

#### Scenario: Reaction records both feedback and behavior event
- **WHEN** the user taps a reaction button on a recommendation card
- **THEN** the frontend calls both `POST /sessions/{id}/recommendations/{item_id}/feedback` (existing endpoint) and `POST /sessions/{id}/behaviors` with `event_type: "feedback_tapped"` (existing endpoint), and both calls are fire-and-forget
