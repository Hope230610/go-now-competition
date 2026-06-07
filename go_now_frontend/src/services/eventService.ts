/**
 * Event emission service — fire-and-forget pattern.
 * Events are best-effort: failure should never block user flow.
 */

import { getDeviceId } from '../lib/identity';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

export async function emitEvent(
  sessionId: string,
  eventType: string,
  eventData: Record<string, unknown> = {},
  recommendationItemId?: string
): Promise<void> {
  try {
    const deviceId = getDeviceId();
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (deviceId) {
      headers['X-Device-ID'] = deviceId;
    }

    await fetch(`${API_BASE}/sessions/${sessionId}/events`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        event_type: eventType,
        recommendation_item_id: recommendationItemId,
        event_data: eventData,
      }),
    });
  } catch {
    // Silent fail — events are observational, never blocking
  }
}

export const trackDelivered = (sid: string) =>
  emitEvent(sid, 'recommendation_delivered');

export const trackClicked = (sid: string, itemId: string) =>
  emitEvent(sid, 'recommendation_clicked', {}, itemId);

export const trackSaved = (sid: string, itemId: string) =>
  emitEvent(sid, 'recommendation_saved', {}, itemId);

// --- MBAL: Action lifecycle events ---

export const trackNavigationOpened = (sid: string, itemId: string, actionSessionId: string) =>
  emitEvent(sid, 'navigation_opened', { action_session_id: actionSessionId }, itemId);

export const trackDepartureStarted = (sid: string, itemId: string, actionSessionId: string) =>
  emitEvent(sid, 'departure_started', { action_session_id: actionSessionId }, itemId);

export const trackArrivalConfirmed = (sid: string, itemId: string, actionSessionId: string) =>
  emitEvent(sid, 'arrival_confirmed', { action_session_id: actionSessionId }, itemId);

export const trackActionAbandoned = (sid: string, itemId: string, actionSessionId: string) =>
  emitEvent(sid, 'action_abandoned', { action_session_id: actionSessionId }, itemId);

export const trackReturnAfterAction = (sid: string, actionSessionId: string) =>
  emitEvent(sid, 'return_after_action', { action_session_id: actionSessionId });

export const trackDelayedReflection = (sid: string, itemId: string, actionSessionId: string) =>
  emitEvent(sid, 'delayed_reflection', { action_session_id: actionSessionId }, itemId);

// --- Beta Telemetry Events ---

export const trackDiscoverOpen = (sid?: string | null) =>
  sid ? emitEvent(sid, 'discover_open') : Promise.resolve();

export const trackDiscoverCardClick = (sid: string, placeId: number) =>
  emitEvent(sid, 'discover_card_click', { place_id: placeId });

export const trackDiscoverNavigationStart = (sid: string, placeId: number) =>
  emitEvent(sid, 'discover_navigation_start', { place_id: placeId });

export const trackEmotionSubmit = (sid: string, inputLength: number) =>
  emitEvent(sid, 'emotion_submit', { input_length: inputLength });

export const trackAnalysisComplete = (sid: string, recommendationCount: number) =>
  emitEvent(sid, 'analysis_complete', { recommendation_count: recommendationCount });

export const trackRecommendationExpand = (sid: string) =>
  emitEvent(sid, 'recommendation_expand');

export const trackReflectionOpen = (sid: string) =>
  emitEvent(sid, 'reflection_open');

export const trackReflectionSubmit = (sid: string, emotionSelected: string) =>
  emitEvent(sid, 'reflection_submit', { emotion_selected: emotionSelected });

export const trackReflectionSkip = (sid: string) =>
  emitEvent(sid, 'reflection_skip');

export const trackProfileOpen = () =>
  emitBehaviorEvent('global', 'profile_open');

export const trackEncouragementView = () =>
  emitBehaviorEvent('global', 'encouragement_view');

/**
 * Record a behavior event via the behaviors endpoint (BehaviorEventService).
 * Used for retention funnel events that go through UserBehaviorEvent, not InteractionLog.
 */
export async function emitBehaviorEvent(
  sessionId: string,
  eventType: string,
  eventData: Record<string, unknown> = {},
): Promise<void> {
  try {
    const deviceId = getDeviceId();
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (deviceId) {
      headers['X-Device-ID'] = deviceId;
    }

    await fetch(`${API_BASE}/sessions/${sessionId}/behaviors`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        event_type: eventType,
        event_data: eventData,
      }),
    });
  } catch {
    // Silent fail — events are observational, never blocking
  }
}
