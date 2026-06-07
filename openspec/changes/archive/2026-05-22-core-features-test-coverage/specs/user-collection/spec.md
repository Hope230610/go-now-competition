## ADDED Requirements

### Requirement: Collection API endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/collections` to allow users to collect (bookmark) a POI. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: Successful collection
- **WHEN** user sends `POST /sessions/{id}/collections` with `place_id: "poi_123"`
- **THEN** system creates a `UserCollection` row with user_id, place_id, session_id, and returns `201 Created` with the collection record

#### Scenario: Duplicate collection is idempotent
- **WHEN** user sends a collection request for a place_id they have already collected
- **THEN** system returns `200 OK` with the existing collection record (no duplicate row)

#### Scenario: Collection emits place_collected event
- **WHEN** a new collection is created
- **THEN** system records a `place_collected` event in the interaction log

### Requirement: Collection retrieval endpoint
The system SHALL expose `GET /api/v1/user/collections` to list all collected places for the current user.

#### Scenario: User with collections
- **WHEN** user requests their collections and has 3 collected places
- **THEN** response contains an array of 3 collection records with place_id, place details, and collected_at timestamp, sorted by collected_at DESC

#### Scenario: User with no collections
- **WHEN** user requests their collections and has none
- **THEN** response contains an empty array `[]`

### Requirement: Uncollection endpoint
The system SHALL expose `DELETE /api/v1/sessions/{session_id}/collections/{collection_id}` to remove a collection.

#### Scenario: Successful uncollection
- **WHEN** user sends DELETE for a valid collection_id they own
- **THEN** system soft-deletes the collection record and records a `place_uncollected` event

#### Scenario: Collection not found
- **WHEN** user sends DELETE for a non-existent collection_id
- **THEN** system returns `404 Not Found`

### Requirement: Collection state on feed items
The discovery feed API SHALL include a `collected` boolean on each feed item that has a `place_id`.

#### Scenario: Feed item with collected place
- **WHEN** the discovery feed returns space curation cards and the user has collected one of the places
- **THEN** that card's `collected` field is `true`

#### Scenario: Feed item with uncollected place
- **WHEN** the discovery feed returns space curation cards and the user has not collected a place
- **THEN** that card's `collected` field is `false`

### Requirement: Behavior state transition on collection
The system SHALL update `UserBehaviorState` when a `place_collected` event is recorded, transitioning toward higher activation.

#### Scenario: Frozen user collects a place
- **WHEN** a user with behavior_state="frozen" collects a place
- **THEN** behavior_state transitions to "resistant" and activation_capacity increments by 1

#### Scenario: Resistant user collects a place
- **WHEN** a user with behavior_state="resistant" collects a second place
- **THEN** behavior_state transitions to "activated"

#### Scenario: Activated user collects a place
- **WHEN** a user with behavior_state="activated" collects a place
- **THEN** behavior_state transitions to "exploring"

#### Scenario: Already exploring
- **WHEN** a user with behavior_state="exploring" collects a place
- **THEN** behavior_state remains "exploring" and momentum increments

### Requirement: Collection frontend UI
The frontend SHALL display a collection button on place detail views and feed cards that have a `place_id`.

#### Scenario: Uncollected place shows outline icon
- **WHEN** a place detail modal renders for an uncollected place
- **THEN** a bookmark outline icon button is displayed

#### Scenario: Collected place shows filled icon
- **WHEN** a place detail modal renders for a collected place
- **THEN** a bookmark filled icon button is displayed with a subtle accent color

#### Scenario: Toggle collection
- **WHEN** user taps the collection button
- **THEN** the system sends the appropriate API call (POST to collect or DELETE to uncollect) and toggles the icon state

### Requirement: Collection list on Footprint page
The Footprint page SHALL display collected places in a separate section above the outing timeline.

#### Scenario: Collected places section
- **WHEN** user navigates to Footprint page and has collected places
- **THEN** a "收藏地点" section renders above the timeline showing place cards with name, tags, and collected_at

#### Scenario: Empty collection section
- **WHEN** user has no collected places
- **THEN** the collection section is hidden (no empty placeholder)

### Requirement: Collection backend tests
The backend test suite SHALL include unit tests for all collection endpoints and integration tests for behavior state transitions.

#### Scenario: Collection endpoint unit tests
- **WHEN** backend tests run
- **THEN** tests cover: create collection, duplicate idempotency, retrieve collections, uncollection, uncollection not found, feed item collected state

#### Scenario: Behavior state transition tests
- **WHEN** backend tests run
- **THEN** tests cover: frozen→resistant, resistant→activated, activated→exploring, exploring stays exploring, momentum increment

### Requirement: Collection frontend tests
The frontend test suite SHALL include unit tests for the collection button component and collection state in the Zustand store.

#### Scenario: Collection button renders correctly
- **WHEN** frontend tests run
- **THEN** tests verify: uncollected state renders outline icon, collected state renders filled icon, toggle triggers correct API call

#### Scenario: Collection state in store
- **WHEN** frontend tests run
- **THEN** tests verify: collection updates store state, collection list fetches and populates store
