/**
 * Identity module — manages device_id for runtime continuity.
 *
 * Generates a UUID on first launch, persists in localStorage,
 * and provides it for API request headers.
 */

const DEVICE_ID_KEY = 'gonow_device_id';

/**
 * Get or create a device UUID.
 * Persists in localStorage across sessions.
 */
export function getOrCreateDeviceId(): string {
  let deviceId = localStorage.getItem(DEVICE_ID_KEY);
  if (!deviceId) {
    deviceId = crypto.randomUUID();
    localStorage.setItem(DEVICE_ID_KEY, deviceId);
  }
  return deviceId;
}

/**
 * Get the current device UUID (without creating).
 */
export function getDeviceId(): string | null {
  return localStorage.getItem(DEVICE_ID_KEY);
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

/**
 * Register device with the backend.
 * Returns { identity_id, user_id } or null on failure.
 */
export async function registerDevice(
  deviceId: string,
  platform?: string
): Promise<{ identity_id: number; user_id: number } | null> {
  try {
    const response = await fetch(`${API_BASE}/device/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: deviceId, platform }),
    });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}
