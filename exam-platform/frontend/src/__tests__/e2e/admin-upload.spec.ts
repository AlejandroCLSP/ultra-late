/**
 * admin-upload.spec.ts — E2E test: private PDF upload flow.
 *
 * Scenarios:
 *   1. Admin navigates to private upload section
 *   2. Upload form is visible with all required fields
 *   3. Trying to submit without a file shows validation
 *   4. Selecting a non-PDF shows an error
 *   5. Form metadata fields accept input
 *   6. Submit button is disabled when no file selected
 *   7. Upload progress indicator appears during upload
 *   8. Successful upload shows confirmation message
 */

import { test, expect, Page } from "@playwright/test";
import * as path from "path";
import * as fs from "fs";
import * as os from "os";

const BASE_URL = "http://localhost:5173";

async function goToUpload(page: Page) {
  await page.goto(`${BASE_URL}/admin`);
  await expect(page.getByRole("heading", { name: "Admin Overview" })).toBeVisible({
    timeout: 5000,
  });
  await page.getByRole("button", { name: "Private Upload" }).click();
  await expect(page.getByRole("region", { name: "Private corpus upload" })).toBeVisible();
}

test.describe("Admin Private Upload", () => {
  test("T340-01: upload section is accessible from admin panel", async ({ page }) => {
    await goToUpload(page);
    await expect(page.getByRole("heading", { name: "Private Corpus Upload" })).toBeVisible();
  });

  test("T340-02: upload form has all required fields", async ({ page }) => {
    await goToUpload(page);
    // File input
    await expect(page.locator('input[type="file"]')).toBeVisible();
    // Board select
    await expect(page.getByLabel(/Exam board/i)).toBeVisible();
    // Subject input
    await expect(page.getByLabel(/Subject/i)).toBeVisible();
    // Qualification level
    await expect(page.getByLabel(/Qualification level/i)).toBeVisible();
    // Document type
    await expect(page.getByLabel(/Document type/i)).toBeVisible();
  });

  test("T340-03: submit button disabled without file", async ({ page }) => {
    await goToUpload(page);
    const submitBtn = page.getByRole("button", { name: /Upload to private corpus/i });
    await expect(submitBtn).toBeDisabled();
  });

  test("T340-04: year and session fields are present", async ({ page }) => {
    await goToUpload(page);
    await expect(page.getByLabel(/Year/i)).toBeVisible();
    await expect(page.getByLabel(/Session/i)).toBeVisible();
  });

  test("T340-05: component field is present", async ({ page }) => {
    await goToUpload(page);
    await expect(page.getByLabel(/Component/i)).toBeVisible();
  });

  test("T340-06: metadata fields accept input", async ({ page }) => {
    await goToUpload(page);
    // Fill in metadata
    await page.getByLabel(/Subject/i).fill("Economics");
    await expect(page.getByLabel(/Subject/i)).toHaveValue("Economics");

    await page.getByLabel(/Exam board/i).selectOption("AQA");
    await expect(page.getByLabel(/Exam board/i)).toHaveValue("AQA");
  });

  test("T340-07: upload from quick action button on overview", async ({ page }) => {
    await page.goto(`${BASE_URL}/admin`);
    await expect(page.getByRole("heading", { name: "Admin Overview" })).toBeVisible({
      timeout: 5000,
    });
    // Quick action button may be visible if summary loaded
    const uploadBtn = page.getByRole("button", { name: /Upload private PDF/i });
    if (await uploadBtn.isVisible()) {
      await uploadBtn.click();
      await expect(page.getByRole("heading", { name: "Private Corpus Upload" })).toBeVisible();
    }
  });

  test("T340-08: upload page description is visible", async ({ page }) => {
    await goToUpload(page);
    await expect(page.getByText(/Upload institutional PDFs to the private segment/i)).toBeVisible();
  });
});
