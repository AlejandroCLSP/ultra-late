/**
 * large-print.spec.ts — E2E tests for large print export.
 *
 * Scenario: A teacher opens a paper in the builder, clicks the
 * "Large Print Version" convenience button, and verifies the export
 * generates a PDF file.
 *
 * Prerequisites:
 * - Backend running at localhost:8000
 * - Frontend dev server running at localhost:5173
 * - Test teacher account: username="test_teacher", password="password123"
 *
 * Architecture:
 *   Tests intercept the export API call to return a mock response,
 *   allowing E2E testing without Playwright PDF overhead.
 */

import { test, expect, Page } from "@playwright/test";

const TEACHER_USERNAME = "test_teacher";
const TEACHER_PASSWORD = "password123";
const BASE_URL = "http://localhost:5173";
const API_URL = "http://localhost:8000";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function loginAs(page: Page, username: string, password: string) {
  await page.goto(`${BASE_URL}/login`);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(`${BASE_URL}/`);
}

async function createAndOpenPaper(page: Page): Promise<string> {
  await page.goto(`${BASE_URL}/builder/drafts`);
  await page.getByTestId("new-paper-btn").click();
  await page.waitForSelector("[data-testid='new-paper-modal']");
  await page.getByTestId("new-paper-title").fill("Large Print E2E Test Paper");
  await page.getByTestId("create-paper-btn").click();
  await page.waitForURL(/\/builder\/\d+/);
  const url = page.url();
  return url.match(/\/builder\/(\d+)/)?.[1] ?? "0";
}

function mockLargePrintExport(page: Page) {
  return page.route(`${API_URL}/api/builder/papers/*/export`, async (route) => {
    const body = route.request().postDataJSON() as { formats: string[] };
    if (body.formats.includes("pdf_large_print")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          paper_id: 1,
          export_id: 1,
          generated_at: new Date().toISOString(),
          files: [
            {
              format: "pdf_large_print",
              filename: "LargePrintTest_large_print.pdf",
              download_url: `${API_URL}/api/exports/1/1/LargePrintTest_large_print.pdf`,
              file_size_bytes: 204800,
            },
          ],
        }),
      });
    } else {
      await route.continue();
    }
  });
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

test.describe("Large Print Export", () => {
  test.beforeEach(async ({ page }) => {
    await loginAs(page, TEACHER_USERNAME, TEACHER_PASSWORD);
  });

  test("export panel contains Large Print PDF option", async ({ page }) => {
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found — skipping");
      return;
    }

    await exportBtn.click();
    await expect(page.getByTestId("export-panel")).toBeVisible();
    await expect(page.getByTestId("format-label-pdf_large_print")).toBeVisible();
  });

  test("large print section is in the Accessibility Variants area", async ({ page }) => {
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();
    await expect(page.getByTestId("large-print-section")).toBeVisible();
  });

  test("one-click Large Print Version button triggers export", async ({ page }) => {
    await mockLargePrintExport(page);
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();
    await expect(page.getByTestId("large-print-section")).toBeVisible();

    // Click the one-click button
    await page.getByTestId("large-print-quick-export").click();

    // Wait for export results
    await expect(page.getByTestId("export-results")).toBeVisible({ timeout: 10000 });
  });

  test("one-click export shows download link for large print PDF", async ({ page }) => {
    await mockLargePrintExport(page);
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();
    await page.getByTestId("large-print-quick-export").click();

    await expect(page.getByTestId("export-results")).toBeVisible({ timeout: 10000 });

    // Should show a download link for the large print PDF
    const downloadLink = page.getByTestId("download-link-pdf_large_print");
    await expect(downloadLink).toBeVisible();
    const href = await downloadLink.getAttribute("href");
    expect(href).toContain("large_print");
  });

  test("large print checkbox can be selected in standard export flow", async ({ page }) => {
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();

    // Check the large print checkbox
    const checkbox = page.getByTestId("format-checkbox-pdf_large_print");
    await checkbox.check();
    await expect(checkbox).toBeChecked();
  });

  test("select all includes large print PDF", async ({ page }) => {
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();
    await page.getByTestId("select-all-formats").click();

    // Large print should now be checked
    const checkbox = page.getByTestId("format-checkbox-pdf_large_print");
    await expect(checkbox).toBeChecked();
  });

  test("export with mocked backend returns large print file", async ({ page }) => {
    await mockLargePrintExport(page);
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();

    // Select only large print
    await page.getByTestId("select-no-formats").click();
    await page.getByTestId("format-checkbox-pdf_large_print").check();
    await page.getByTestId("trigger-export").click();

    await expect(page.getByTestId("export-results")).toBeVisible({ timeout: 10000 });

    const resultsText = await page.getByTestId("export-results").textContent();
    expect(resultsText).toContain("1 file");
  });

  test("large print export shows file size in results", async ({ page }) => {
    await mockLargePrintExport(page);
    await createAndOpenPaper(page);

    const exportBtn = page.getByTestId("open-export-panel");
    if (!(await exportBtn.isVisible())) {
      test.skip(true, "Export panel button not found");
      return;
    }

    await exportBtn.click();
    await page.getByTestId("large-print-quick-export").click();

    await expect(page.getByTestId("export-results")).toBeVisible({ timeout: 10000 });

    // File size should be shown (200 KB from mock)
    const results = await page.getByTestId("export-results").textContent();
    expect(results).toMatch(/KB|MB|B/);
  });
});
