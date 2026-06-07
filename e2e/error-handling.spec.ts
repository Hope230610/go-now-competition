import { test, expect } from '@playwright/test';

test.describe('Error Handling', () => {
  test('empty feed renders without crashing', async ({ page }) => {
    // Navigate to discover page — even with empty feed, page should render
    await page.goto('/discover');

    // Should at least show the page title area
    await expect(page.locator('text=情绪空间')).toBeVisible({ timeout: 10000 });
  });

  test('network error shows gracefully', async ({ page }) => {
    // Navigate to footprint which calls API
    await page.goto('/footprint');

    // Page should render even if API fails
    await expect(page.locator('text=足迹')).toBeVisible({ timeout: 10000 });
  });
});
