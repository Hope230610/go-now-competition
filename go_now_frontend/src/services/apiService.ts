/**
 * Backend API service — replaces direct Gemini calls.
 * All AI logic now runs through the backend Spec pipeline.
 */

import { getDeviceId } from '../lib/identity';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

/**
 * Shared fetch wrapper that adds X-Device-ID header.
 */
async function fetchWithIdentity(
  url: string,
  init?: RequestInit
): Promise<Response> {
  const deviceId = getDeviceId();
  const headers = new Headers(init?.headers);
  if (deviceId) {
    headers.set('X-Device-ID', deviceId);
  }
  return fetch(url, { ...init, headers });
}

export interface EmotionAnalysis {
  primary_emotion: string;
  secondary_emotion: string | null;
  intensity: number; // 1-10
  confidence: number;
  raw_labels_matched: string[];
}

export interface ScenarioReasoning {
  scenario_type: string;
  strategy: string;
  time_context: string;
  confidence: number;
  matched_rules: string[];
}

export interface ExplainabilityData {
  psychological_need: string;
  behavior_goal: string;
  why_this_scene: string;
  why_low_pressure: string;
  expected_emotional_shift: string;
}

export interface VisualConfig {
  image_url: string;
  filter_intensity: number;
  color_temperature: number;
  saturation: number;
  blur_radius: number;
  brightness: number;
  contrast: number;
  overlay_colors: string[];
  overlay_opacity: number;
  grain_intensity: number;
  use_gradient_fallback: boolean;
  overlay_direction: string;
}

export interface RecommendationItem {
  recommendation_item_id: string;
  rank: number;
  title: string;
  description: string;
  reason: string;
  location_name: string;
  activity_type: string;
  estimated_time: string;
  motivation_message: string;
  place_name?: string | null;
  place_area?: string | null;
  place_address?: string | null;
  atmosphere_tags?: string[];
  atmosphere_description?: string | null;
  emotion_rationale?: string | null;
  map_search_query?: string | null;
  image_url?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  distance_km?: number | null;
  place_id?: number | null;
  emotion_match_score: number;
  scenario_fit_score: number;
  explainability?: ExplainabilityData | null;
  cold_start_note?: string | null;
  visual?: VisualConfig | null;
}

export interface PendingFeedbackContext {
  session_id: string;
  recommendation_item_id: string;
  title: string;
  location_name: string;
  completed_at: string;
  hours_since: number;
}

export interface AnalyzeResponse {
  session_id: string;
  emotion_analysis: EmotionAnalysis;
  scenario_reasoning: ScenarioReasoning;
  recommendations: RecommendationItem[];
  motivation_message: string;
  pending_feedback?: PendingFeedbackContext;
  runtime_mode?: string;
  crisis_resources?: {
    is_crisis: boolean;
    hotlines: Array<{ name: string; phone: string; description: string }>;
    message: string;
  } | null;
  degraded?: boolean;
  intervention_policy?: string;
  intervention_strength?: number;
  continuation_prompt?: string | null;
}

export async function analyzeEmotion(
  text: string,
  location?: { lat?: number; lng?: number; city?: string }
): Promise<AnalyzeResponse> {
  const body: Record<string, unknown> = { text };
  if (location?.lat != null) body.user_lat = location.lat;
  if (location?.lng != null) body.user_lng = location.lng;
  if (location?.city) body.user_city = location.city;

  const response = await fetchWithIdentity(`${API_BASE}/sessions/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error?.detail || `API error: ${response.status}`);
  }

  return response.json();
}

export async function submitFeedback(
  sessionId: string,
  payload: {
    recommendation_item_id: string;
    went_out: boolean;
    satisfaction?: number;
    mood_after?: string;
    selection_context?: {
      selected_rank: number;
      total_options: number;
      unselected_item_ids: string[];
      selection_type: 'chosen' | 'not_chosen';
    };
  }
): Promise<void> {
  const response = await fetchWithIdentity(`${API_BASE}/sessions/${sessionId}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error?.detail || `API error: ${response.status}`);
  }
}

// --- Memory API ---

export interface LastOutingContext {
  date: string;
  location: string | null;
  activity: string | null;
  satisfaction: number | null;
  mood_after: string | null;
}

export interface MemorySummary {
  last_outing: LastOutingContext | null;
  days_since_outing: number | null;
  total_outings: number;
  streak: number;
  trajectory_hint: string;
}

export interface TimelineEntry {
  date: string;
  location: string | null;
  emotion_before: string | null;
  satisfaction: number | null;
  mood_after: string | null;
  visit_status?: string;
}

export interface MemoryTimeline {
  entries: TimelineEntry[];
  page: number;
  limit: number;
  has_more: boolean;
}

export async function getMemorySummary(): Promise<MemorySummary> {
  const response = await fetchWithIdentity(`${API_BASE}/user/memory/summary`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function getMemoryTimeline(
  page = 1,
  limit = 20
): Promise<MemoryTimeline> {
  const response = await fetchWithIdentity(
    `${API_BASE}/user/memory/timeline?page=${page}&limit=${limit}`
  );
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

// --- User Profile API ---

export interface FootprintPlace {
  place_name: string;
  latitude: number;
  longitude: number;
  visit_date: string;
  emotion_before: string | null;
  satisfaction: number | null;
  place_type: string | null;
}

export interface FootprintPlacesResponse {
  places: FootprintPlace[];
  total: number;
}

export interface WeeklySummary {
  total_outings: number;
  most_visited_type: string | null;
  avg_satisfaction: number | null;
  mood_trend: string;
  narrative: string | null;
}

export async function getFootprintPlaces(): Promise<FootprintPlacesResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/user/memory/footprint/places`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function getWeeklySummary(): Promise<WeeklySummary> {
  const response = await fetchWithIdentity(`${API_BASE}/user/memory/weekly-summary`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export interface BehaviorStateSummary {
  current_state: string;
  momentum: number;
  resistance_level: number;
  fatigue_level: number;
}

export interface PreferenceSummary {
  signal_key: string;
  value: number;
  confidence: number;
}

export interface RecoverySummary {
  recovery_velocity: number;
  resilience_score: number;
  stabilization_window: number;
}

export interface TemporalSummary {
  preferred_time_slots: string[];
  preferred_days: string[];
  session_frequency: number;
}

export interface SummaryStats {
  total_sessions: number;
  total_outings: number;
  avg_satisfaction: number | null;
  streak_days: number;
}

export interface MotivationalContext {
  recent_emotion_trend: string;
  days_since_last_outing: number | null;
  recovery_phase: string;
  highlight: string | null;
}

export interface UserProfile {
  behavior_state: BehaviorStateSummary | null;
  preferences: PreferenceSummary[];
  recovery: RecoverySummary | null;
  temporal: TemporalSummary | null;
  summary_stats: SummaryStats;
  motivational_context: MotivationalContext;
  cold_start: boolean;
}

export interface Encouragement {
  message: string;
  context_type: string;
}

export async function getUserProfile(): Promise<UserProfile> {
  const response = await fetchWithIdentity(`${API_BASE}/user/profile`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function getEncouragement(): Promise<Encouragement> {
  const response = await fetchWithIdentity(`${API_BASE}/user/encouragement`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

// --- Discovery API ---

export interface SpaceCurationCard {
  space_type: string;
  title: string;
  emotion_match_reason: string;
  tags: string[];
  place_id?: number;
  coordinates?: { lat: number; lng: number };
  collected?: boolean;
  emotion_rationale?: string | null;
  match_score?: number | null;
  image_url?: string | null;
  atmosphere_description?: string | null;
}

export interface AmbientMemory {
  narrative: string;
}

export interface ContextualSuggestion {
  text: string;
  place_id?: number | null;
  coordinates?: { lat: number; lng: number } | null;
}

export interface NearbyPlace {
  id: number;
  public_id: string;
  name: string;
  address: string | null;
  latitude: number;
  longitude: number;
  place_type: string;
  avg_stay_minutes: number | null;
  city_id: number | null;
  distance_km: number;
  emotion_match_score: number;
  ranking_score: number;
  primary_emotion: string | null;
  emotion_reason: string | null;
  image_url?: string | null;
  atmosphere_description?: string | null;
}

export interface DiscoveryFeed {
  space_curation: SpaceCurationCard[];
  ambient_memory: AmbientMemory | null;
  contextual_suggestion: ContextualSuggestion | null;
  nearby_places: NearbyPlace[];
}

export interface DiscoveryFeedOptions {
  location?: { lat: number; lng: number };
  radius_km?: number;
  city_id?: number;
  limit?: number;
}

export async function getDiscoveryFeed(
  emotion?: string,
  intensity?: number,
  options?: DiscoveryFeedOptions
): Promise<DiscoveryFeed> {
  const params = new URLSearchParams();
  if (emotion) params.set('emotion', emotion);
  if (intensity) params.set('intensity', String(intensity));
  if (options?.location) {
    params.set('lat', String(options.location.lat));
    params.set('lng', String(options.location.lng));
  }
  if (options?.radius_km) params.set('radius_km', String(options.radius_km));
  if (options?.city_id) params.set('city_id', String(options.city_id));
  if (options?.limit) params.set('limit', String(options.limit));
  const query = params.toString() ? `?${params.toString()}` : '';
  const response = await fetchWithIdentity(`${API_BASE}/discovery/feed${query}`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

// --- Places API ---

export interface NearbyResponse {
  places: NearbyPlace[];
  total: number;
  city_id: number | null;
}

export interface TieredNearbyResponse {
  close: NearbyPlace[];
  nearby: NearbyPlace[];
  accessible: NearbyPlace[];
}

export async function getNearbyPlaces(
  lat: number,
  lng: number,
  options?: {
    radius_km?: number;
    emotion_filter?: string;
    city_id?: number;
    limit?: number;
  }
): Promise<NearbyResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/places/nearby`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ lat, lng, ...options }),
  });
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function getNearbyPlacesTiered(
  lat: number,
  lng: number,
  options?: { emotion_filter?: string; city_id?: number }
): Promise<TieredNearbyResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/places/nearby/tiered`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ lat, lng, ...options }),
  });
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

// --- Collection API ---

export interface CollectionItem {
  id: string;
  place_id: string;
  place_name: string | null;
  place_type: string | null;
  tags: string[] | null;
  collected_at: string;
}

export interface CollectionListResponse {
  collections: CollectionItem[];
  total: number;
}

export async function createCollection(
  sessionId: string,
  placeId: string
): Promise<CollectionItem> {
  const response = await fetchWithIdentity(
    `${API_BASE}/sessions/${sessionId}/collections`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ place_id: placeId }),
    }
  );
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function getCollections(): Promise<CollectionListResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/user/collections`);
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  return response.json();
}

export async function deleteCollection(
  sessionId: string,
  collectionId: string
): Promise<void> {
  const response = await fetchWithIdentity(
    `${API_BASE}/sessions/${sessionId}/collections/${collectionId}`,
    { method: 'DELETE' }
  );
  if (!response.ok) throw new Error(`API error: ${response.status}`);
}

// --- Action Session API (MBAL) ---

export interface ActionSessionResponse {
  action_session_id: string;
  action_state: string;
  place_name: string | null;
  navigation_opened_at: string | null;
  departure_confirmed_at: string | null;
  arrival_confirmed_at: string | null;
  abandoned_at: string | null;
  reflected_at: string | null;
}

export async function createActionSession(
  sessionId: string,
  payload: {
    place_name?: string;
    latitude?: number;
    longitude?: number;
    place_id?: string;
    recommendation_item_id?: string;
  }
): Promise<ActionSessionResponse> {
  const response = await fetchWithIdentity(
    `${API_BASE}/sessions/${sessionId}/action`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }
  );
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error?.detail || `API error: ${response.status}`);
  }
  return response.json();
}

export async function updateActionState(
  actionSessionId: string,
  targetState: string
): Promise<ActionSessionResponse> {
  const response = await fetchWithIdentity(
    `${API_BASE}/action/${actionSessionId}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action_state: targetState }),
    }
  );
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error?.detail || `API error: ${response.status}`);
  }
  return response.json();
}

export async function submitReflection(
  actionSessionId: string,
  text?: string
): Promise<ActionSessionResponse> {
  const response = await fetchWithIdentity(
    `${API_BASE}/action/${actionSessionId}/reflection`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    }
  );
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error?.detail || `API error: ${response.status}`);
  }
  return response.json();
}

// --- Re-entry API ---

export interface ReentrySession {
  session_id: string;
  action_state: string;
  place_name: string | null;
  place_id: string | null;
  resume_priority: string;
  priority_score: number;
  pending_intervention: string | null;
  intervention_copy: string | null;
  minutes_since_last_activity: number;
  navigation_opened_at: string | null;
}

export interface ReentryResponse {
  has_unresolved: boolean;
  sessions: ReentrySession[];
}

export async function fetchReentrySessions(): Promise<ReentryResponse> {
  const response = await fetchWithIdentity(
    `${API_BASE}/action/reentry/current`
  );
  if (!response.ok) {
    return { has_unresolved: false, sessions: [] };
  }
  return response.json();
}

export async function dismissReentry(sessionId: string): Promise<{ suppressed: boolean }> {
  const response = await fetchWithIdentity(
    `${API_BASE}/action/${sessionId}/reentry/dismiss`,
    { method: 'POST' }
  );
  if (!response.ok) {
    return { suppressed: false };
  }
  return response.json();
}


// ---------------------------------------------------------------------------
// Route Planner API
// ---------------------------------------------------------------------------

export const RECOVERY_GOAL_LABELS: Record<string, string> = {
  restore_energy: '恢复能量',
  reduce_stimulation: '降低刺激',
  light_social: '轻度社交',
  release_pressure: '释放压力',
  seek_novelty: '寻找新鲜',
};

export interface RouteStop {
  place_id: number;
  place_name: string;
  stop_type: string;
  scene_id: string;
  latitude: number;
  longitude: number;
  address: string | null;
  estimated_arrival_minutes: number;
  estimated_dwell_minutes: number;
  stop_reason: string;
  crowd_risk: number;
}

export interface RouteLeg {
  from_place_id: number;
  to_place_id: number;
  distance_meters: number;
  estimated_walk_minutes: number;
}

export interface RouteScoreBreakdown {
  emotion_fit: number;
  distance_cost: number;
  time_cost: number;
  crowd_risk: number;
  preference_match: number;
  novelty: number;
  recovery_value: number;
  history_affinity?: number;
}

export interface RouteExplanation {
  overall_summary: string;
  dimension_explanations: Record<string, string>;
  tradeoff_notes: string[];
}

export interface RouteScore {
  final_score: number;
  breakdown: RouteScoreBreakdown;
  explanation: RouteExplanation;
}

export interface RoutePlanData {
  route_id: string;
  title: string;
  stops: RouteStop[];
  legs: RouteLeg[];
  total_distance_meters: number;
  estimated_total_minutes: number;
  route_score: RouteScore;
  risk_notes: string[];
  recovery_narrative: RecoveryStepNarrative[];
  departure_probability?: number;
  tradeoff?: TradeoffResult | null;
  why_this_route: string[];
  constraint_satisfaction: Record<string, Record<string, unknown>>;
  tradeoffs: Array<Record<string, unknown>>;
  source?: string;
  degraded?: boolean;
  reality_verified?: boolean;
  execution_level?: string;
}

export interface RecoveryStepNarrative {
  step_number: number;
  scene_type: string;
  place_name: string;
  duration_minutes: number;
  description: string;
}

export interface TradeoffTag {
  dimension: string;
  direction: string;
  label: string;
  delta: number;
}

export interface TradeoffResult {
  gains: TradeoffTag[];
  sacrifices: TradeoffTag[];
  explanation: string;
  route_label: string;
}

export interface EmotionNeedResult {
  emotion: string;
  need: string;
  route_style: string;
  recovery_sequence: string[];
}

export interface ConstraintSet {
  time_budget_minutes: number;
  max_walking_distance_meters: number;
  queue_tolerance: string;
  food_preference: string;
  pace: string;
  budget_level?: string;
}

export interface EliminatedPOI {
  place_id: string;
  place_name: string;
  reason: string;
  reason_category: string;
}

export interface RoutePlanResponse {
  routes: RoutePlanData[];
  emotion_context: EmotionNeedResult;
  constraints_applied: ConstraintSet;
  generation_time_ms: number;
  fallback_message: string | null;
  recovery_goal: string | null;
  recovery_goal_label: string | null;
  recovery_goal_description: string | null;
  recovery_narrative: RecoveryStepNarrative[];
  timeline?: Array<Record<string, unknown>> | null;
  departure_time?: string;
  emotion_map_confidence?: number;
  eliminated_pois?: EliminatedPOI[];
  cold_start?: boolean;
  route_plan_id?: string;
  source?: string;
  degraded?: boolean;
  degraded_reasons?: string[];
  dependency_status?: Record<string, string>;
  reality_verified?: boolean;
  execution_level?: string;
}

export interface RoutePlanRequest {
  emotion: string;
  user_lat: number;
  user_lng: number;
  time_budget_minutes?: number;
  constraints?: Partial<ConstraintSet>;
  user_text?: string;
  poi_names?: string[];
  departure_time?: string;
  weather?: string;
}

export interface RouteAdjustResponse {
  routes: RoutePlanData[];
  adjustment_applied: string;
  original_route_id: string;
}

export async function planRoutes(request: RoutePlanRequest): Promise<RoutePlanResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/routes/plan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    throw new Error(`Route planning failed: ${response.status}`);
  }
  return response.json();
}

export async function adjustRoute(
  routeId: string,
  adjustmentType: string,
): Promise<RouteAdjustResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/routes/adjust`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      route_id: routeId,
      adjustment_type: adjustmentType,
    }),
  });
  if (!response.ok) {
    throw new Error(`Route adjustment failed: ${response.status}`);
  }
  return response.json();
}

export async function submitRouteFeedback(
  routeId: string,
  feedbackAction: string,
  stopsVisited?: number,
): Promise<void> {
  await fetchWithIdentity(`${API_BASE}/routes/${routeId}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      feedback_action: feedbackAction,
      stops_visited: stopsVisited,
    }),
  });
}

// --- Action Intelligence ---

export interface ActionProfileData {
  user_id: string;
  archetype: string;
  accept_rate: number;
  start_rate: number;
  completion_rate: number;
  total_routes_viewed: number;
  total_routes_accepted: number;
  total_routes_completed: number;
}

export interface ActionInsightsData {
  total_routes_viewed: number;
  total_routes_accepted: number;
  total_routes_started: number;
  total_routes_completed: number;
  total_routes_abandoned: number;
  accept_rate: number;
  start_rate: number;
  completion_rate: number;
  avg_completion_rate: number;
  peak_action_hours: number[];
  preferred_scenes: string[];
  abandonment_triggers: string[];
  streak_current: number;
  streak_longest: number;
}

export async function startRoute(routeId: string): Promise<{ event_id: string; created: boolean }> {
  const response = await fetchWithIdentity(`${API_BASE}/route-actions/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ route_id: routeId }),
  });
  if (!response.ok) throw new Error(`Start route failed: ${response.status}`);
  return response.json();
}

export async function completeRoute(
  routeId: string,
  feedbackScore?: number,
): Promise<{ event_id: string; created: boolean }> {
  const response = await fetchWithIdentity(`${API_BASE}/route-actions/complete`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ route_id: routeId, feedback_score: feedbackScore }),
  });
  if (!response.ok) throw new Error(`Complete route failed: ${response.status}`);
  return response.json();
}

export async function abandonRoute(
  routeId: string,
  reason?: string,
): Promise<{ event_id: string; created: boolean }> {
  const response = await fetchWithIdentity(`${API_BASE}/route-actions/abandon`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ route_id: routeId, reason }),
  });
  if (!response.ok) throw new Error(`Abandon route failed: ${response.status}`);
  return response.json();
}

export interface ReplanRequest {
  original_route_id: string;
  completed_poi_ids: string[];
  updated_constraints?: Partial<ConstraintSet>;
  replan_reason?: string;
  user_lat?: number;
  user_lng?: number;
}

export interface ReplanResponse {
  route: RoutePlanData;
  replan_status: string;
  adjustments_applied: string[];
  completed_stops_count: number;
  new_stops_count: number;
  remaining_time_minutes: number;
}

export async function replanRoute(request: ReplanRequest): Promise<ReplanResponse> {
  const response = await fetchWithIdentity(`${API_BASE}/routes/replan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error(`Replan failed: ${response.status}`);
  return response.json();
}

export async function getActionProfile(): Promise<ActionProfileData> {
  const response = await fetchWithIdentity(`${API_BASE}/users/action-profile`);
  if (!response.ok) throw new Error(`Get action profile failed: ${response.status}`);
  return response.json();
}

export async function getActionInsights(): Promise<ActionInsightsData> {
  const response = await fetchWithIdentity(`${API_BASE}/users/action-insights`);
  if (!response.ok) throw new Error(`Get action insights failed: ${response.status}`);
  return response.json();
}
