import { describe, it, expect, beforeEach } from 'vitest';
import { useAppStore } from '../useAppStore';

describe('useAppStore', () => {
  beforeEach(() => {
    // Reset store to initial state
    const store = useAppStore.getState();
    store.setUserInput('');
    store.setEmotionAnalysis(null);
    store.setRecommendations([]);
    store.setIsAnalyzing(false);
    store.setUserLocation(null);
    store.setLocationStatus('idle');
    store.setSessionId(null as any);
    store.setRecommendationItemIds([]);
    store.setPendingFeedback(null);
    store.setCollections([]);
  });

  it('should have initial state', () => {
    const state = useAppStore.getState();
    expect(state.userInput).toBe('');
    expect(state.emotionAnalysis).toBeNull();
    expect(state.recommendations).toEqual([]);
    expect(state.isAnalyzing).toBe(false);
    expect(state.userLocation).toBeNull();
    expect(state.locationStatus).toBe('idle');
    expect(state.sessionId).toBeNull();
    expect(state.collections).toEqual([]);
  });

  it('should update userInput', () => {
    useAppStore.getState().setUserInput('test input');
    expect(useAppStore.getState().userInput).toBe('test input');
  });

  it('should update emotionAnalysis', () => {
    const analysis = {
      primary_emotion: 'fatigue',
      secondary_emotion: null,
      intensity: 7,
      confidence: 0.85,
      raw_labels_matched: ['疲劳'],
    };
    useAppStore.getState().setEmotionAnalysis(analysis);
    expect(useAppStore.getState().emotionAnalysis).toEqual(analysis);
  });

  it('should update sessionId', () => {
    useAppStore.getState().setSessionId('session-123');
    expect(useAppStore.getState().sessionId).toBe('session-123');
  });

  it('should store request-scoped user location', () => {
    useAppStore.getState().setUserLocation({ lat: 31.23, lng: 121.47 });
    useAppStore.getState().setLocationStatus('granted');
    expect(useAppStore.getState().userLocation).toEqual({ lat: 31.23, lng: 121.47 });
    expect(useAppStore.getState().locationStatus).toBe('granted');
  });

  it('should manage collections', () => {
    const item = {
      id: 'col-1',
      place_id: 'place-1',
      place_name: 'Test Place',
      place_type: 'cafe',
      tags: ['quiet'],
      collected_at: '2026-05-22T00:00:00Z',
    };

    useAppStore.getState().addCollection(item);
    expect(useAppStore.getState().collections).toHaveLength(1);
    expect(useAppStore.getState().isCollected('place-1')).toBe(true);
    expect(useAppStore.getState().isCollected('place-999')).toBe(false);

    useAppStore.getState().removeCollection('place-1');
    expect(useAppStore.getState().collections).toHaveLength(0);
    expect(useAppStore.getState().isCollected('place-1')).toBe(false);
  });

  it('should set collections array', () => {
    const items = [
      { id: 'col-1', place_id: 'p1', place_name: 'A', place_type: null, tags: null, collected_at: '' },
      { id: 'col-2', place_id: 'p2', place_name: 'B', place_type: null, tags: null, collected_at: '' },
    ];
    useAppStore.getState().setCollections(items);
    expect(useAppStore.getState().collections).toHaveLength(2);
  });

  it('should add to history', () => {
    const recs = [{
      recommendation_item_id: 'r1',
      rank: 1,
      title: 'Test',
      description: '',
      reason: '',
      location_name: '',
      activity_type: '',
      estimated_time: '',
      motivation_message: '',
      emotion_match_score: 0,
      scenario_fit_score: 0,
    }];
    useAppStore.getState().addToHistory('tired', recs);
    expect(useAppStore.getState().history).toHaveLength(1);
    expect(useAppStore.getState().history[0].input).toBe('tired');
  });
});
