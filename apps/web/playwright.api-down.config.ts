import { defineConfig, devices } from "@playwright/test";

/**
 * The public site must still render when the API is unreachable. Runs the dev server (renders every
 * page on demand, the case that used to 500) pointed at a dead API address:
 *   npx playwright test -c playwright.api-down.config.ts
 */
export default defineConfig({
  testDir: "./e2e",
  testMatch: /api-down\.spec\.ts/,
  timeout: 120_000,
  workers: 1,
  use: { baseURL: "http://localhost:3100", ...devices["Desktop Chrome"] },
  webServer: {
    command: "npx next dev -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: false,
    timeout: 120_000,
    env: { NEXT_DIST_DIR: ".next-apidown", NEXT_PUBLIC_API_URL: "http://127.0.0.1:9/api/v1", API_INTERNAL_URL: "http://127.0.0.1:9/api/v1" },
  },
});
