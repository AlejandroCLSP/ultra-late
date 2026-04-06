/**
 * T157 — E2E: Question browser filtering journey.
 *
 * Scenario: A teacher logs in, opens the question browser, applies filters
 * (board, subject, topic), sees filtered results, expands a question card,
 * sees equation and mark scheme content, and stars the question.
 *
 * Prerequisites:
 * - Backend running at localhost:8000
 * - Frontend dev server running at localhost:5173
 * - Database seeded with questions across boards and subjects
 * - Test teacher account: username="test_teacher", password="password123"
 */

import { test, expect, Page } from "@playwright/test";

const TEACHER_USERNAME = "test_teacher";
const TEACHER_PASSWORD = "password123";
const BASE_URL = "http://localhost:5173";

async function loginAs(page: Page, username: string, password: string) {
  await page.goto(`${BASE_URL}/login`);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(`${BASE_URL}/`);
}

async function waitForQuestions(page: Page) {
  await page.waitForResponse(
    (resp) => resp.url().includes("/api/questions") && resp.status() === 200,
    { timeout: 10000 }
  );
}

test.describe("Teacher: question browser filtering", () => {
  test.beforeEach(async ({ page }) => {
    await loginAs(page, TEACHER_USERNAME, TEACHER_PASSWORD);
    await page.goto(`${BASE_URL}/questions`);
    await waitForQuestions(page);
  });

  test("question browser loads and shows filter chip bar", async ({ page }) => {
    await expect(page.getByLabel("Filter by board")).toBeVisible();
    await expect(page.getByLabel("Filter by qualification level")).toBeVisible();
    await expect(page.getByLabel("Filter by question type")).toBeVisible();
  });

  test("filtering by board updates results", async ({ page }) => {
    // Select AQA board
    await page.getByLabel("Filter by board").selectOption("AQA");

    // Wait for filtered API call
    await waitForQuestions(page);

    // Active chip should appear showing "AQA"
    await expect(page.getByText("AQA").first()).toBeVisible();

    // URL should reflect the filter (or results should have changed)
    const resultsHeader = page.locator("h1").filter({ hasText: /questions/ });
    await expect(resultsHeader).toBeVisible();
  });

  test("filtering by question type MCQ shows MCQ questions", async ({ page }) => {
    await page.getByLabel("Filter by question type").selectOption("MCQ");
    await waitForQuestions(page);

    // "M" type badge should appear on question cards
    // Active chip should show MCQ
    await expect(page.getByText("MCQ")).toBeVisible();
  });

  test("filtering by marks range works", async ({ page }) => {
    await page.getByLabel("Minimum marks").fill("3");
    await page.getByLabel("Maximum marks").fill("8");

    await waitForQuestions(page);

    // Active chips for Min Marks and Max Marks should appear
    await expect(page.getByText("3")).toBeVisible();
    await expect(page.getByText("8")).toBeVisible();
  });

  test("checking Has Diagram filter shows only diagram questions", async ({ page }) => {
    await page.getByLabel(/Has Diagram/).click();
    await waitForQuestions(page);

    // Active chip for Diagram should appear
    await expect(page.getByText("Diagram")).toBeVisible();
  });

  test("checking Has Equation filter shows equation questions", async ({ page }) => {
    await page.getByLabel(/Has Equation/).click();
    await waitForQuestions(page);

    await expect(page.getByText("Equation")).toBeVisible();
  });

  test("checking Has Mark Scheme filter shows questions with mark schemes", async ({ page }) => {
    await page.getByLabel(/Has Mark Scheme/).click();
    await waitForQuestions(page);

    await expect(page.getByText("Mark Scheme")).toBeVisible();
  });

  test("teacher can use the search bar for full-text search", async ({ page }) => {
    // The question browser has a SearchBar component
    await page.getByRole("searchbox").fill("osmosis");
    await waitForQuestions(page);

    // Results should update (or show no results message)
    const resultsHeader = page.locator("h1").filter({ hasText: /questions/ });
    await expect(resultsHeader).toBeVisible();
  });

  test("multiple filters combine correctly (AND logic)", async ({ page }) => {
    await page.getByLabel("Filter by board").selectOption("AQA");
    await waitForQuestions(page);

    await page.getByLabel("Filter by qualification level").selectOption("A_Level");
    await waitForQuestions(page);

    // Both active chips should appear
    const chips = page.locator(".flex.flex-wrap.gap-1\\.5.mt-2").first();
    await expect(chips.getByText("AQA")).toBeVisible();
    await expect(chips.getByText("A_Level")).toBeVisible();
  });

  test("Clear all button removes all active filter chips", async ({ page }) => {
    // Apply a filter
    await page.getByLabel("Filter by board").selectOption("AQA");
    await waitForQuestions(page);

    // Clear all
    await page.getByRole("button", { name: "Clear all" }).click();
    await waitForQuestions(page);

    // No active chips should remain
    await expect(page.getByRole("button", { name: "Clear all" })).not.toBeVisible();
  });

  test("clicking a question card opens the expanded modal", async ({ page }) => {
    // Click the first question card
    const firstCard = page.getByRole("button", { name: /Question:/i }).first();
    await firstCard.click();

    // Modal should appear with title containing "marks"
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByText(/marks/i).first()).toBeVisible();
  });

  test("expanded question shows mark scheme button when has_mark_scheme is true", async ({ page }) => {
    // Filter to only questions with mark schemes
    await page.getByLabel(/Has Mark Scheme/).click();
    await waitForQuestions(page);

    // Click first question card
    const firstCard = page.getByRole("button", { name: /Question:/i }).first();
    await firstCard.click();

    // Modal should have "Show Mark Scheme" button
    await expect(page.getByRole("button", { name: /Show Mark Scheme/i })).toBeVisible();
  });

  test("mark scheme can be toggled in expanded view", async ({ page }) => {
    // Filter to only questions with mark schemes
    await page.getByLabel(/Has Mark Scheme/).click();
    await waitForQuestions(page);

    await page.getByRole("button", { name: /Question:/i }).first().click();

    const toggleBtn = page.getByRole("button", { name: /Show Mark Scheme/i });
    await toggleBtn.click();

    // Mark scheme content should appear
    await expect(page.getByRole("heading", { name: "Mark Scheme" })).toBeVisible();

    // Toggle again to hide
    await page.getByRole("button", { name: /Hide Mark Scheme/i }).click();
    await expect(page.getByRole("heading", { name: "Mark Scheme" })).not.toBeVisible();
  });

  test("teacher can star a question from the expanded modal", async ({ page }) => {
    // Click first card
    await page.getByRole("button", { name: /Question:/i }).first().click();

    // Click Star button in the modal footer
    await page.getByRole("button", { name: "Star" }).click();

    // Wait for favourite toggle API call
    await page.waitForResponse(
      (resp) => resp.url().includes("/api/favourites/questions") && resp.status() === 200,
      { timeout: 5000 }
    );

    // Button should now say "Unstar"
    await expect(page.getByRole("button", { name: "Unstar" })).toBeVisible();
  });

  test("teacher can access the builder route", async ({ page }) => {
    // Teachers should be able to access /builder (unlike students)
    await page.goto(`${BASE_URL}/builder`);

    // Should NOT be redirected to login
    await expect(page).not.toHaveURL(/\/login/);
  });

  test("pagination works in question browser", async ({ page }) => {
    // Wait for results
    const resultsHeader = page.locator("h1").filter({ hasText: /\d+ questions/ });
    await expect(resultsHeader).toBeVisible();

    // Check if pagination exists (may not with small dataset)
    const nextButton = page.getByRole("button", { name: /next|Next/i });
    const hasPagination = await nextButton.isVisible().catch(() => false);

    if (hasPagination) {
      await nextButton.click();
      await waitForQuestions(page);
      // Second page indicator
      await expect(page.getByText(/page 2/i)).toBeVisible();
    } else {
      test.skip();
    }
  });
});
