import { defineConfig, devices } from "@playwright/test";

/**
 * Smoke + visual QA. Needs the API running with demo data (see docs/QA.md) and a production build:
 *   NEXT_DIST_DIR=.next-e2e npm run build -w apps/web && npm run e2e -w apps/web
 * (own port 3200 + own build folder, so it never touches a running dev server)
 * Screenshots are written to docs/screenshots/.
 */
export default defineConfig({
  testDir: "./e2e",
  testIgnore: /api-down/,
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL: "http://localhost:3200", trace: "off", storageState: "e2e/.auth/consent-declined.json" },
  projects: [
    { name: "mobile", use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } } },
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } },
  ],
  webServer: {
    command: "npx next start -p 3200",
    url: "http://localhost:3200",
    env: { NEXT_DIST_DIR: ".next-e2e", NEXT_PUBLIC_API_URL: "http://localhost:8000/api/v1", REVALIDATE_SECRET: "e2e-revalidate-secret" },
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
