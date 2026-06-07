import { test, expect } from '@playwright/test';
import { createTestDeviceId, registerTestDevice } from './fixtures';

test.describe('Analysis Flow', () => {
  let deviceId: string;

  test.beforeEach(async ({ request }) => {
    deviceId = createTestDeviceId();
    await registerTestDevice(request, deviceId);
  });

  test('happy path: emotion input renders result', async ({ page }) => {
    await page.goto('/');
    await page.click('text=出发');

    // Type emotion input
    await page.fill('textarea', '今天感觉很累，不想动');
    await page.click('button[type="submit"]');

    // Should show loading state
    await expect(page.locator('.animate-pulse')).toBeVisible();

    // Should navigate to result page
    await page.waitForURL('/result', { timeout: 15000 });

    // Result page should render
    await expect(page.locator('text=情绪分析')).toBeVisible({ timeout: 10000 });
  });

  test('empty input shows validation', async ({ page }) => {
    await page.goto('/');
    await page.click('text=出发');

    // Try to submit empty form
    await page.click('button[type="submit"]');

    // Should not navigate away
    await expect(page).toHaveURL('/');
  });
});
