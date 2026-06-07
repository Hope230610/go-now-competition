import { test as base, expect } from '@playwright/test';

const API_BASE = 'http://localhost:8000/api/v1';

/**
 * Generate a unique device ID for test isolation.
 */
export function createTestDeviceId(): string {
  return `test-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Register a test device and return the device ID.
 */
export async function registerTestDevice(
  request: any,
  deviceId: string
): Promise<void> {
  await request.post(`${API_BASE}/device/register`, {
    headers: { 'X-Device-ID': deviceId },
    data: { device_id: deviceId, platform: 'web' },
  });
}

/**
 * Create an emotion analysis session and return the session ID.
 */
export async function createTestSession(
  request: any,
  deviceId: string,
  text: string = '今天感觉很累，不想动'
): Promise<string> {
  const response = await request.post(`${API_BASE}/sessions/analyze`, {
    headers: { 'X-Device-ID': deviceId },
    data: { text },
  });
  const body = await response.json();
  return body.session_id;
}

/**
 * Clean up test data (best-effort).
 */
export async function cleanupTestData(
  request: any,
  deviceId: string
): Promise<void> {
  // Best-effort cleanup — the test database should be reset between runs
}
