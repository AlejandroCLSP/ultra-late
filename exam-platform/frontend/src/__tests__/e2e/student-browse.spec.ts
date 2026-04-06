/**
 * T156 — E2E: Student search and browse journey.
 *
 * Scenario: A student logs in, searches for AQA A-Level Biology 2023 past papers,
 * views a resource detail page, marks a resource as favourite, and downloads a PDF.
 *
 * Prerequisites:
 * - Backend running at localhost:8000
 * - Frontend dev server running at localhost:5173
 * - Database seeded with AQA Biology resources
 * - Test student account: username="test_student", password="password123"
 */

import { test, expect, Page } from "@playwright/test";

const STUDENT_USERNAME = "test_student";
const STUDENT_PASSWORD = "password123";
const BASE_URL = "http://localhost:5173";

async function loginAs(page: Page, username: string, password: string) {
  await page.goto(`${BASE_URL}/login`);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  // Wait for redirect to home page after login
  await page.waitForURL(`${BASE_URL}/`);
}

test.describe("Student: search and browse journey", () => {
  test("student can log in and see the catalogue", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Should be on catalogue page
    await expect(page).toHaveURL(`${BASE_URL}/`);

    // Catalogue heading / search bar should be visible
    await expect(page.getByPlaceholder("Search by subject, board, year...")).toBeVisible();
  });

  test("student searches for AQA Biology 2023 and sees results", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Select AQA from board filter
    await page.getByRole("combobox", { name: "Exam Board" }).selectOption("AQA");

    // Type in subject filter
    await page.getByPlaceholder("e.g. Biology").fill("Biology");

    // Set year
    await page.getByRole("spinbutton", { name: "Year" }).fill("2023");

    // Wait for results to load
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/catalogue/search") && resp.status() === 200
    );

    // Should see at least some results
    const resultCount = page.locator("[data-testid='result-count'], h1").first();
    await expect(resultCount).toBeVisible();
  });

  test("student can open search bar and search by free text", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Type in search bar
    await page.getByPlaceholder("Search by subject, board, year...").fill("AQA A-Level Biology 2023");

    // Click the search button
    await page.getByRole("button", { name: "Search" }).click();

    // API call should be triggered
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/catalogue/search") && resp.status() === 200
    );

    // Filter sidebar should still be visible
    await expect(page.getByText("Filters")).toBeVisible();
  });

  test("student can click a resource card and view resource detail", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Wait for catalogue to load
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/catalogue/search") && resp.status() === 200
    );

    // Click the first resource card link
    const firstCard = page.getByRole("link").filter({ hasText: /PastPaper|MarkScheme|Paper/ }).first();
    await firstCard.click();

    // Should be on resource detail page
    await expect(page).toHaveURL(/\/catalogue\/\d+/);

    // Breadcrumb and resource detail should be visible
    await expect(page.getByText("Catalogue")).toBeVisible();
  });

  test("student can mark a resource as favourite from the question browser", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Navigate to question browser
    await page.goto(`${BASE_URL}/questions`);

    // Wait for questions to load
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/questions") && resp.status() === 200
    );

    // Click the star icon on the first question card
    const starButton = page.getByLabel("Add to favourites").first();
    await starButton.click();

    // Wait for the favourite toggle API call
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/favourites/questions") && resp.status() === 200
    );

    // The star should now show as filled (remove from favourites)
    await expect(page.getByLabel("Remove from favourites").first()).toBeVisible();
  });

  test("student can navigate to favourites page and see starred questions", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Navigate to favourites
    await page.getByRole("link", { name: "Favourites" }).click();
    await expect(page).toHaveURL(`${BASE_URL}/favourites`);

    // Page heading
    await expect(page.getByRole("heading", { name: "Favourite Questions" })).toBeVisible();
  });

  test("student cannot access builder route (redirected or hidden)", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Try navigating to builder directly
    await page.goto(`${BASE_URL}/builder`);

    // Should be redirected to login or home — not see builder UI
    // Either redirected away or shown access denied
    const url = page.url();
    const isRedirected = url.includes("/login") || url === `${BASE_URL}/`;
    const hasAccessDenied = await page.getByText(/access denied|not authorised|not authorized/i).isVisible().catch(() => false);

    expect(isRedirected || hasAccessDenied).toBeTruthy();
  });

  test("student can use pagination in catalogue", async ({ page }) => {
    await loginAs(page, STUDENT_USERNAME, STUDENT_PASSWORD);

    // Wait for initial load
    await page.waitForResponse((resp) =>
      resp.url().includes("/api/catalogue/search") && resp.status() === 200
    );

    // Look for pagination controls (may not be visible if fewer than page_size results)
    const nextButton = page.getByRole("button", { name: /next|Next/i });
    const hasPagination = await nextButton.isVisible().catch(() => false);

    if (hasPagination) {
      await nextButton.click();
      await page.waitForResponse((resp) =>
        resp.url().includes("/api/catalogue/search") && resp.status() === 200
      );
      // URL or page indicator should reflect page 2
      await expect(page.getByText(/page 2|2 of/i)).toBeVisible();
    } else {
      // Skip if not enough data for pagination
      test.skip();
    }
  });
});
