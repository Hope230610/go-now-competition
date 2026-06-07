import { test, expect } from '@playwright/test';
import { createTestDeviceId, registerTestDevice, createTestSession } from './fixtures';

test.describe('Collection Flow', () => {
  let deviceId: string;

  test.beforeEach(async ({ request }) => {
    deviceId = createTestDeviceId();
    await registerTestDevice(request, deviceId);
  });

  test('view collections on Footprint page', async ({ page }) => {
    // First create a session to get a valid sessionId
    const request = page.request;
    const sessionId = await createTestSession(request, deviceId);

    // Navigate to footprint page
    await page.goto('/footprint');

    // Should show empty state
    await expect(page.locator('text=足迹')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=你还没有出行记录')).toBeVisible();
  });

  test('collection section hidden when no collections', async ({ page }) => {
    await page.goto('/footprint');

    await expect(page.locator('text=足迹')).toBeVisible({ timeout: 10000 });

    // Collection section should not be visible
    await expect(page.locator('text=收藏地点')).not.toBeVisible();
  });
});
