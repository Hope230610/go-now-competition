import { describe, it, expect } from 'vitest';
import { http, HttpResponse } from 'msw';
import { server } from '../../test/handlers';
import {
  analyzeEmotion,
  getCollections,
  createCollection,
  deleteCollection,
  getDiscoveryFeed,
  getNearbyPlaces,
} from '../apiService';

// MSW is set up in the test setup file

describe('apiService', () => {
  it('analyzeEmotion sends correct payload', async () => {
    const result = await analyzeEmotion('今天感觉很累');
    expect(result.session_id).toBe('test-session-001');
    expect(result.emotion_analysis.primary_emotion).toBe('fatigue');
    expect(result.recommendations).toHaveLength(1);
  });

  it('analyzeEmotion sends current location payload', async () => {
    server.use(
      http.post('http://localhost:8000/api/v1/sessions/analyze', async ({ request }) => {
        const body = await request.json() as Record<string, unknown>;
        expect(body.text).toBe('今天感觉很累');
        expect(body.user_lat).toBe(31.23);
        expect(body.user_lng).toBe(121.47);
        return HttpResponse.json({
          session_id: 'test-session-001',
          emotion_analysis: {
            primary_emotion: 'fatigue',
            secondary_emotion: null,
            intensity: 7,
            confidence: 0.85,
            raw_labels_matched: [],
          },
          scenario_reasoning: null,
          recommendations: [],
          motivation_message: '',
        });
      })
    );

    await analyzeEmotion('今天感觉很累', { lat: 31.23, lng: 121.47 });
  });

  it('getDiscoveryFeed returns feed data', async () => {
    const result = await getDiscoveryFeed();
    expect(result.space_curation).toHaveLength(2);
    expect(result.space_curation[0].place_id).toBe(1);
    expect(result.nearby_places[0].id).toBe(1);
    expect(result.ambient_memory).toBeNull();
    expect(result.contextual_suggestion).not.toBeNull();
  });

  it('getDiscoveryFeed sends current location query params', async () => {
    server.use(
      http.get('http://localhost:8000/api/v1/discovery/feed', ({ request }) => {
        const url = new URL(request.url);
        expect(url.searchParams.get('lat')).toBe('31.23');
        expect(url.searchParams.get('lng')).toBe('121.47');
        expect(url.searchParams.get('limit')).toBe('20');
        return HttpResponse.json({
          space_curation: [],
          ambient_memory: null,
          contextual_suggestion: null,
          nearby_places: [],
        });
      })
    );

    await getDiscoveryFeed(undefined, undefined, {
      location: { lat: 31.23, lng: 121.47 },
      limit: 20,
    });
  });

  it('getNearbyPlaces returns places', async () => {
    const result = await getNearbyPlaces(31.23, 121.47);
    expect(result.places).toHaveLength(1);
    expect(result.places[0].name).toBe('静心咖啡');
  });

  it('getCollections returns empty list', async () => {
    const result = await getCollections();
    expect(result.collections).toEqual([]);
    expect(result.total).toBe(0);
  });

  it('createCollection returns collection item', async () => {
    const result = await createCollection('session-1', 'place-001');
    expect(result.id).toBe('col-001');
    expect(result.place_name).toBe('静心咖啡');
  });

  it('deleteCollection succeeds', async () => {
    await expect(
      deleteCollection('session-1', 'col-001')
    ).resolves.toBeUndefined();
  });
});
