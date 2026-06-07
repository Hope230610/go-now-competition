## ADDED Requirements

### Requirement: Route planning API endpoint
The system SHALL expose `POST /api/v1/routes/plan` that accepts user intent and returns 2–3 scored route options. The endpoint SHALL be async and SHALL complete within 10 seconds.

#### Scenario: Successful route planning
- **WHEN** a valid request is submitted with emotion="fatigue", time_budget_minutes=240, location coordinates
- **THEN** the system SHALL return 200 OK with a response containing `routes` array of 2–3 RoutePlan objects, each with stops, scores, and explanations

#### Scenario: Route planning with minimal input
- **WHEN** a request contains only emotion="stress" and no constraints
- **THEN** the system SHALL use default constraints and return valid routes

#### Scenario: Insufficient POI data
- **WHEN** the system cannot find enough candidate POIs to compose even 1 route
- **THEN** the system SHALL return 200 OK with `routes: []` and a `fallback_message` suggesting the user try a different area or time

#### Scenario: Invalid emotion value
- **WHEN** the request contains an emotion value not in the emotion taxonomy
- **THEN** the system SHALL return 422 Unprocessable Entity with an error indicating the invalid emotion

### Requirement: Route planning request structure
The request SHALL contain: emotion (string, required), user_location (lat/lng, required), time_budget_minutes (int, optional, default 120), constraints (ConstraintSet object, optional), user_text (string, optional, raw user input for intent parsing).

#### Scenario: Full request
- **WHEN** request contains emotion, user_location, time_budget_minutes, constraints, and user_text
- **THEN** the system SHALL use user_text for intent parsing and merge with explicit constraints

#### Scenario: Request with only emotion and location
- **WHEN** request contains only emotion and user_location
- **THEN** the system SHALL apply default constraints: time_budget=120, queue_tolerance=moderate, pace=normal

### Requirement: Route planning response structure
The response SHALL contain: routes (array of RoutePlan), emotion_context (parsed emotion analysis), constraints_applied (ConstraintSet used), generation_time_ms (int).

Each RoutePlan SHALL contain: route_id (string), stops (array of RouteStop), legs (array of RouteLeg), total_distance_meters (int), estimated_total_minutes (int), route_score (RouteScore), explanation (RouteExplanation), risk_notes (array of string).

#### Scenario: Response with full route details
- **WHEN** the system generates 2 routes
- **THEN** each route contains route_id, 3–5 stops, legs between consecutive stops, total distance, estimated time, score breakdown, and explanation

#### Scenario: Risk notes included
- **WHEN** a route includes a stop with high crowd risk
- **THEN** risk_notes SHALL include a note like "xxx地点周末下午可能较拥挤"

### Requirement: Route adjustment API endpoint
The system SHALL expose `POST /api/v1/routes/adjust` that accepts a route_id and adjustment preferences, and returns the re-scored routes.

#### Scenario: Adjust for less walking
- **WHEN** a request is submitted with route_id and adjustment="less_walking"
- **THEN** the system SHALL re-rank routes prioritizing Distance Cost, returning routes with shorter total distance

#### Scenario: Adjust for food priority
- **WHEN** a request is submitted with route_id and adjustment="food_priority"
- **THEN** the system SHALL re-rank routes prioritizing food-related stops, potentially swapping non-food stops

#### Scenario: Adjust for time priority
- **WHEN** a request is submitted with route_id and adjustment="time_priority"
- **THEN** the system SHALL re-rank routes prioritizing Time Cost, returning routes closest to time budget

#### Scenario: Adjust for relaxation priority
- **WHEN** a request is submitted with route_id and adjustment="relaxation_priority"
- **THEN** the system SHALL re-rank routes prioritizing Emotion Fit and Recovery Value

#### Scenario: Invalid route_id for adjustment
- **WHEN** the route_id does not exist or has expired
- **THEN** the system SHALL return 404 Not Found

### Requirement: Route adjustment request structure
The request SHALL contain: route_id (string, required), adjustment_type (enum: less_walking/less_queuing/time_priority/food_priority/relaxation_priority), additional_constraints (ConstraintSet, optional).

#### Scenario: Adjustment with additional constraints
- **WHEN** adjustment_type is "less_walking" and additional_constraints.max_walking_distance_meters is 800
- **THEN** the system SHALL combine the adjustment weighting with the new distance constraint

### Requirement: Route adjustment response structure
The response SHALL contain: routes (re-scored array of RoutePlan), adjustment_applied (string describing what changed), original_route_id (string).

#### Scenario: Adjustment produces better routes
- **WHEN** user requests "less_walking" adjustment
- **THEN** the returned routes SHALL have lower total_distance_meters than the original route

### Requirement: Route API error handling
The system SHALL return appropriate HTTP status codes: 400 for malformed requests, 404 for unknown route_ids, 422 for validation errors, 500 for internal errors. All error responses SHALL contain a structured error object with code, message, and details.

#### Scenario: Malformed request body
- **WHEN** the request body is not valid JSON
- **THEN** the system SHALL return 400 with error code "INVALID_REQUEST_BODY"

#### Scenario: Missing required fields
- **WHEN** the request is missing the "emotion" field
- **THEN** the system SHALL return 422 with error code "MISSING_FIELD" and details indicating which field is missing
