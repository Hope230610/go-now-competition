import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const API_BASE = 'http://localhost:8000/api/v1';

export const handlers = [
  // Analyze endpoint
  http.post(`${API_BASE}/sessions/analyze`, () => {
    return HttpResponse.json({
      session_id: 'test-session-001',
      emotion_analysis: {
        primary_emotion: 'fatigue',
        secondary_emotion: 'loneliness',
        intensity: 7,
        confidence: 0.85,
        raw_labels_matched: ['疲劳', '孤独'],
      },
      scenario_reasoning: {
        scenario_type: 'tired_evening',
        strategy: 'emotional_comfort',
        time_context: 'evening',
        confidence: 0.7,
        matched_rules: ['fatigue_evening_rule'],
      },
      recommendations: [
        {
          recommendation_item_id: 'rec-item-001',
          title: '去附近的咖啡馆坐坐',
          description: '一家安静的咖啡馆，适合放松',
          reason: '安静的环境适合放松',
          location_name: '静心咖啡',
          activity_type: '休息',
          estimated_time: '40分钟',
          motivation_message: '累了就去坐坐',
          emotion_match_score: 0.8,
          scenario_fit_score: 0.9,
        },
      ],
      motivation_message: '累了就别回家了，找个地方坐坐。',
    });
  }),

  // Discovery feed
  http.get(`${API_BASE}/discovery/feed`, () => {
    return HttpResponse.json({
      space_curation: [
        {
          space_type: 'quiet_cafe',
          title: '静心咖啡',
          emotion_match_reason: '安静的环境适合放松',
          tags: ['安静', '舒适'],
          place_id: 1,
          coordinates: { lat: 31.23, lng: 121.47 },
          match_score: 0.85,
        },
        {
          space_type: 'slow_walk',
          title: '散步空间',
          emotion_match_reason: '轻度活动有助于舒缓',
          tags: ['户外', '轻松'],
        },
      ],
      ambient_memory: null,
      contextual_suggestion: { text: '夜晚适合找一个安静的地方坐一会儿' },
      nearby_places: [
        {
          id: 1,
          public_id: 'place-001',
          name: '静心咖啡',
          address: '上海市浦东新区',
          latitude: 31.23,
          longitude: 121.47,
          place_type: 'cafe',
          avg_stay_minutes: 40,
          city_id: 1,
          distance_km: 0.5,
          emotion_match_score: 0.8,
          ranking_score: 0.85,
          primary_emotion: '安慰',
          emotion_reason: '安静的环境适合放松',
        },
      ],
    });
  }),

  // Places nearby
  http.post(`${API_BASE}/places/nearby`, () => {
    return HttpResponse.json({
      places: [
        {
          id: 1,
          public_id: 'place-001',
          name: '静心咖啡',
          address: '上海市浦东新区',
          latitude: 31.23,
          longitude: 121.47,
          place_type: 'cafe',
          avg_stay_minutes: 40,
          city_id: 1,
          distance_km: 0.5,
          emotion_match_score: 0.8,
          ranking_score: 0.85,
          primary_emotion: '安慰',
          emotion_reason: '安静的环境适合放松',
        },
      ],
      total: 1,
      city_id: 1,
    });
  }),

  // Collections
  http.get(`${API_BASE}/user/collections`, () => {
    return HttpResponse.json({
      collections: [],
      total: 0,
    });
  }),

  http.post(`${API_BASE}/sessions/:sessionId/collections`, () => {
    return HttpResponse.json(
      {
        id: 'col-001',
        place_id: 'place-001',
        place_name: '静心咖啡',
        place_type: 'cafe',
        tags: ['安静'],
        collected_at: new Date().toISOString(),
      },
      { status: 201 }
    );
  }),

  http.delete(`${API_BASE}/sessions/:sessionId/collections/:collectionId`, () => {
    return new HttpResponse(null, { status: 204 });
  }),

  // Events
  http.post(`${API_BASE}/sessions/:sessionId/events`, () => {
    return HttpResponse.json({ acknowledged: true }, { status: 202 });
  }),

  // Memory
  http.get(`${API_BASE}/user/memory/summary`, () => {
    return HttpResponse.json({
      last_outing: null,
      days_since_outing: null,
      total_outings: 0,
      streak: 0,
      trajectory_hint: 'new',
    });
  }),

  http.get(`${API_BASE}/user/memory/timeline`, () => {
    return HttpResponse.json({
      entries: [],
      page: 1,
      limit: 20,
      has_more: false,
    });
  }),

  // Device registration
  http.post(`${API_BASE}/device/register`, () => {
    return HttpResponse.json({
      identity_id: 'identity-001',
      user_id: 'user-001',
    });
  }),
];

export const server = setupServer(...handlers);
