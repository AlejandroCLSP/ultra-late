/**
 * preview-export.spec.ts — E2E test for preview and export flow.
 *
 * T221: Playwright E2E test covering:
 *   1. Build a paper (or use existing draft)
 *   2. Click preview — verify it renders in the PreviewPanel
 *   3. Click export — select formats, trigger generation
 *   4. Wait for export to complete
 *   5. Download links appear and are downloadable
 *
 * Prerequisites:
 *   - Backend running on localhost:8000
 *   - Teacher user seeded: teacher@test.com / password123
 *   - At least one paper build in Draft status
 */

import { test, expect } from '@playwright/test';

const BASE_URL = process.env.E2E_BASE_URL || 'http://localhost:5173';
const API_URL = process.env.E2E_API_URL || 'http://localhost:8000';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function loginAsTeacher(page: import('@playwright/test').Page) {
  await page.goto(`${BASE_URL}/login`);
  await page.fill('[data-testid="email-input"]', 'teacher@test.com');
  await page.fill('[data-testid="password-input"]', 'password123');
  await page.click('[data-testid="login-button"]');
  await page.waitForURL('**/builder**', { timeout: 10_000 });
}

async function createDraftPaper(page: import('@playwright/test').Page): Promise<number> {
  // Create a paper via API directly (faster than UI for test setup)
  const response = await page.request.post(`${API_URL}/api/builder/papers`, {
    data: {
      title: 'E2E Preview Test Paper',
      subject: 'Mathematics',
      qualification_level: 'GCSE',
      duration_minutes: 60,
    },
  });
  expect(response.ok()).toBeTruthy();
  const paper = await response.json();
  return paper.id;
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

test.describe('Preview and Export Flow', () => {

  test.beforeEach(async ({ page }) => {
    await loginAsTeacher(page);
  });

  test('preview panel loads and shows paper HTML in iframe', async ({ page }) => {
    const paperId = await createDraftPaper(page);

    // Navigate to paper builder
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]', { timeout: 10_000 });

    // The preview iframe should be present
    const iframe = page.locator('[data-testid="preview-iframe"]');
    await expect(iframe).toBeVisible();

    // Wait for preview to load (loading indicator should disappear)
    await expect(page.locator('[data-testid="preview-loading"]')).toBeHidden({
      timeout: 15_000,
    });
  });

  test('zoom controls adjust preview scale', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    const zoomDisplay = page.locator('.zoom-display');
    await expect(zoomDisplay).toContainText('75%');

    // Zoom in
    await page.click('[data-testid="zoom-in"]');
    await expect(zoomDisplay).toContainText('90%');

    // Zoom out twice
    await page.click('[data-testid="zoom-out"]');
    await page.click('[data-testid="zoom-out"]');
    await expect(zoomDisplay).toContainText('67%');

    // Reset
    await page.click('[data-testid="zoom-reset"]');
    await expect(zoomDisplay).toContainText('75%');
  });

  test('print button triggers browser print dialog', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    // Intercept window.print call (we can't actually test the dialog)
    let printCalled = false;
    await page.exposeFunction('__onPrintCalled', () => {
      printCalled = true;
    });

    await page.evaluate(() => {
      // Mock the iframe's window.print
      const iframe = document.querySelector('[data-testid="preview-iframe"]') as HTMLIFrameElement;
      if (iframe?.contentWindow) {
        (iframe.contentWindow as any).print = () => {
          (window as any).__onPrintCalled();
        };
      }
    });

    await page.click('[data-testid="print-button"]');

    // Give a moment for the click to propagate
    await page.waitForTimeout(500);
    expect(printCalled).toBe(true);
  });

  test('export panel opens and shows format checkboxes', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    // Click the Export button to open export panel
    await page.click('[data-testid="open-export-panel"]');
    await page.waitForSelector('[data-testid="export-panel"]', { timeout: 5_000 });

    // All format checkboxes should be present
    await expect(page.locator('[data-testid="format-checkbox-pdf_print"]')).toBeVisible();
    await expect(page.locator('[data-testid="format-checkbox-pdf_screen"]')).toBeVisible();
    await expect(page.locator('[data-testid="format-checkbox-pdf_mark_scheme"]')).toBeVisible();
    await expect(page.locator('[data-testid="format-checkbox-pdf_interleaved"]')).toBeVisible();
    await expect(page.locator('[data-testid="format-checkbox-docx"]')).toBeVisible();
    await expect(page.locator('[data-testid="format-checkbox-json"]')).toBeVisible();
  });

  test('export generates JSON file and shows download link', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    // Open export panel
    await page.click('[data-testid="open-export-panel"]');
    await page.waitForSelector('[data-testid="export-panel"]');

    // Deselect all, then select only JSON (fast — no Playwright needed)
    await page.click('[data-testid="select-no-formats"]');
    await page.check('[data-testid="format-checkbox-json"]');

    // Trigger export
    await page.click('[data-testid="trigger-export"]');

    // Wait for export results
    await page.waitForSelector('[data-testid="export-results"]', { timeout: 30_000 });

    // Download link should appear for JSON
    await expect(page.locator('[data-testid="download-link-json"]')).toBeVisible();
  });

  test('live update: preview refreshes within 1 second of paper change', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    // Wait for initial load
    await expect(page.locator('[data-testid="preview-loading"]')).toBeHidden({ timeout: 15_000 });

    // Capture initial iframe src
    const initialSrc = await page.locator('[data-testid="preview-iframe"]').getAttribute('src');

    // Trigger a paper change (e.g., update title via paper settings)
    await page.fill('[data-testid="paper-title-input"]', 'Updated Paper Title E2E Test');
    await page.keyboard.press('Tab'); // blur to trigger save

    // The preview should reload within 1 second (debounced at 800ms)
    await page.waitForTimeout(1200);

    const updatedSrc = await page.locator('[data-testid="preview-iframe"]').getAttribute('src');
    // URL should have changed (cache-busted with timestamp)
    expect(updatedSrc).not.toBe(initialSrc);
  });

  test('export panel closes on backdrop click', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    await page.click('[data-testid="open-export-panel"]');
    await page.waitForSelector('[data-testid="export-panel"]');

    // Click the backdrop overlay
    await page.click('[data-testid="export-panel-overlay"]', {
      position: { x: 10, y: 10 }, // corner of overlay, outside modal
    });

    await expect(page.locator('[data-testid="export-panel"]')).toBeHidden();
  });

  test('export panel closes on X button click', async ({ page }) => {
    const paperId = await createDraftPaper(page);
    await page.goto(`${BASE_URL}/builder/${paperId}`);
    await page.waitForSelector('[data-testid="preview-panel"]');

    await page.click('[data-testid="open-export-panel"]');
    await page.waitForSelector('[data-testid="export-panel"]');

    await page.click('[data-testid="close-export-panel"]');
    await expect(page.locator('[data-testid="export-panel"]')).toBeHidden();
  });
});
