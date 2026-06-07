import { test, expect } from '@playwright/test';
import { createTestDeviceId, registerTestDevice } from './fixtures';

test.describe('Discovery Feed', () => {
  let deviceId: string;

  test.beforeEach(async ({ request }) => {
    deviceId = createTestDeviceId();
    await registerTestDevice(request, deviceId);
  });

  test('feed renders all sections', async ({ page }) => {
    await page.goto('/discover');

    // Should show loading state first
    await expect(page.locator('.animate-pulse')).toBeVisible();

    // Wait for feed to load
    await expect(page.locator('text=情绪空间')).toBeVisible({ timeout: 10000 });

    // Space curation cards should render
    await expect(page.locator('text=安静咖啡馆')).toBeVisible();
    await expect(page.locator('text=散步空间')).toBeVisible();
  });

  test('view toggle switches between map and feed', async ({ page }) => {
    await page.goto('/discover');

    await expect(page.locator('text=情绪空间')).toBeVisible({ timeout: 10000 });

    // Click feed toggle
    await page.click('text=卡片');
    await expect(page.locator('text=卡片')).toHaveClass(/bg-slate-800/);

    // Click map toggle
    await page.click('text=地图');
    await expect(page.locator('text=地图')).toHaveClass(/bg-slate-800/);
  });
});
