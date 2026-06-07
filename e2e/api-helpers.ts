const API_BASE = 'http://localhost:8000/api/v1';

/**
 * Helper functions for E2E tests to interact with the backend API directly.
 */

export async function apiRequest(
  method: string,
  path: string,
  deviceId: string,
  body?: any
): Promise<any> {
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      'X-Device-ID': deviceId,
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }

  if (response.status === 204) return null;
  return response.json();
}

export async function analyzeEmotion(
  deviceId: string,
  text: string
): Promise<any> {
  return apiRequest('POST', '/sessions/analyze', deviceId, { text });
}

export async function getDiscoveryFeed(
  deviceId: string
): Promise<any> {
  return apiRequest('GET', '/discovery/feed', deviceId);
}

export async function getNearbyPlaces(
  deviceId: string,
  lat: number,
  lng: number
): Promise<any> {
  return apiRequest('POST', '/places/nearby', deviceId, { lat, lng });
}

export async function createCollection(
  deviceId: string,
  sessionId: string,
  placeId: string
): Promise<any> {
  return apiRequest(
    'POST',
    `/sessions/${sessionId}/collections`,
    deviceId,
    { place_id: placeId }
  );
}

export async function getCollections(
  deviceId: string
): Promise<any> {
  return apiRequest('GET', '/user/collections', deviceId);
}

export async function submitEvent(
  deviceId: string,
  sessionId: string,
  eventType: string,
  eventData?: any
): Promise<any> {
  return apiRequest(
    'POST',
    `/sessions/${sessionId}/events`,
    deviceId,
    { event_type: eventType, event_data: eventData || {} }
  );
}
