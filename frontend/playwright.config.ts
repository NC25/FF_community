import { defineConfig, devices } from "@playwright/test";

/** End-to-end tests (PLAN.md Phase 3): a real browser, phone-sized, against the real API and a
 *  throwaway database. Locally this uses your installed Chrome; on GitHub, Playwright's Chromium. */
const CI = Boolean(process.env.CI);

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  retries: CI ? 1 : 0,
  reporter: CI ? "list" : [["list"], ["html", { open: "never" }]],
  use: { baseURL: "http://localhost:5174", trace: "retain-on-failure" },
  projects: [{ name: "phone", use: { ...devices["Pixel 7"], ...(CI ? {} : { channel: "chrome" }) } }],
  webServer: [
    { command: "bash e2e/start-backend.sh", url: "http://localhost:8001/health", timeout: 60_000, reuseExistingServer: false },
    {
      command: "npx vite --port 5174 --strictPort",
      url: "http://localhost:5174",
      env: { VITE_API_URL: "http://localhost:8001" },
      reuseExistingServer: false,
    },
  ],
});
