/**
 * Playwright E2E test configuration.
 *
 * Tests require both the backend (port 8000) and frontend dev server (port 5173)
 * to be running. Start with:
 *   make dev   (or cd backend && uvicorn app.main:app --reload & cd frontend && npm run dev)
 *
 * Run E2E tests with:
 *   npx playwright test
 */

import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./src/__tests__/e2e",
  testMatch: "**/*.spec.ts",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: 1,
  reporter: "html",
  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  // Start the dev server automatically if not already running
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
    timeout: 30000,
  },
});
