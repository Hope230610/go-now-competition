## 1. Domain Models & Schemas

- [x] 1.1 Create Pydantic schemas for RoutePlan, RouteStop, RouteLeg, ConstraintSet, RouteScore, RouteExplanation in `backend/app/schemas/route.py`
- [x] 1.2 Create request/response schemas: RoutePlanRequest, RoutePlanResponse, RouteAdjustRequest, RouteAdjustResponse
- [x] 1.3 Create recovery sequence mapping data structure in `backend/app/services/route_planner/recovery_sequences.py`
- [x] 1.4 Create stop-type to scene-id mapping in `backend/app/services/route_planner/stop_scene_mapping.py`

## 2. Intent & Constraint Parsing

- [x] 2.1 Implement IntentParser service to extract structured intent from user natural language in `backend/app/services/route_planner/intent_parser.py`
- [x] 2.2 Implement ConstraintParser to convert parsed intent to ConstraintSet with defaults in `backend/app/services/route_planner/constraint_parser.py`
- [ ] 3.3 Add unit tests for intent parsing with various input patterns
- [ ] 2.4 Add unit tests for constraint parsing and default handling

## 3. Route Composition Engine

- [x] 3.1 Implement RouteBuilder service that composes routes from candidate POIs in `backend/app/services/route_planner/route_builder.py`
- [x] 3.2 Add POI candidate retrieval logic using ScenePlaceMatcher with stop-to-scene mapping
- [x] 3.3 Implement duplicate POI prevention within routes
- [x] 3.4 Implement distance and time budget enforcement
- [x] 3.5 Implement route diversity logic to produce 2–3 distinct routes
- [ ] 3.6 Add unit tests for route composition with various constraint combinations

## 4. Route Scoring Engine

- [x] 4.1 Implement RouteScorer service with seven-dimension weighted scoring in `backend/app/services/route_planner/route_scorer.py`
- [x] 4.2 Implement Emotion Fit dimension scoring
- [x] 4.3 Implement Distance Cost and Time Cost dimension scoring
- [x] 4.4 Implement Crowd Risk dimension scoring
- [x] 4.5 Implement Preference Match and Novelty dimension scoring
- [x] 4.6 Implement Recovery Value dimension scoring
- [x] 4.7 Implement RouteExplanation generator for human-readable score explanations
- [ ] 4.8 Add unit tests for each scoring dimension and overall score computation

## 5. ScenePlaceMatcher Extensions

- [x] 5.1 Add `exclude_place_ids` parameter to ScenePlaceMatcher
- [x] 5.2 Extend ScenePlaceMatcher to support `limit > 1` up to 10 candidates
- [ ] 5.3 Add unit tests for multi-candidate and exclude functionality

## 6. Route API Endpoints

- [x] 6.1 Create route planning router in `backend/app/api/v1/routes.py` with POST /api/v1/routes/plan
- [x] 6.2 Implement route planning endpoint handler that orchestrates intent parsing → constraint extraction → candidate retrieval → route composition → scoring → response
- [x] 6.3 Create POST /api/v1/routes/adjust endpoint with adjustment type handling
- [x] 6.4 Add structured error handling with appropriate HTTP status codes
- [ ] 6.5 Add API integration tests for route planning and adjustment endpoints

## 7. Route Feedback Integration

- [x] 7.1 Create POST /api/v1/routes/{route_id}/feedback endpoint for route-level feedback
- [x] 7.2 Implement route feedback aggregation (completion_rate, avg_stops_visited, route_sentiment)
- [x] 7.3 Create GET /api/v1/routes/{route_id}/feedback/stats endpoint
- [ ] 7.4 Add unit tests for route feedback collection and aggregation

## 8. Frontend Route Result Page

- [x] 8.1 Create EmotionRouteResult page component in `frontend/src/pages/`
- [x] 8.2 Create RouteCard component with route summary (title, time, distance, score)
- [x] 8.3 Create RouteTimeline component with vertical timeline of stops
- [x] 8.4 Create StopDetail component with stop name, type icon, arrival time, dwell duration, reason
- [x] 8.5 Implement recommendation reason display from RouteExplanation
- [x] 8.6 Implement risk warning display (crowd, distance, time)
- [x] 8.7 Create dynamic adjustment buttons ("少走路", "少排队", "美食优先", "放松优先")
- [x] 8.8 Implement adjustment API integration with loading state
- [x] 8.9 Implement route card expand/collapse interaction
- [x] 8.10 Add route planning API client functions in `frontend/src/api/routes.ts`

## 9. Integration & Polish

- [x] 9.1 Wire route planning into existing recommendation flow (trigger when user intent suggests multi-stop)
- [x] 9.2 Add end-to-end integration test: user input → route planning → route display
- [x] 9.3 Add logging and observability for route planning pipeline
- [ ] 9.4 Performance testing: verify route planning completes within 10 seconds
