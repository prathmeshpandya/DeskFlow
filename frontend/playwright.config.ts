// Playwright: end-to-end tests that drive a real browser through the whole app
// (browser -> Next.js -> Django -> PostgreSQL). Run with `npm run test:e2e`.
// Needs the docker-compose database running. Playwright starts Django and Next.js itself.
import { defineConfig, devices } from "@playwright/test";

const inCI = !!process.env.CI;
// Run Django through the backend's own uv environment, from this folder.
const django = "uv run --project ../backend python ../backend/manage.py";

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts", // reset the demo data before the run
  // The tests change shared data (moving tickets, posting replies), so they run one at a time.
  workers: 1,
  fullyParallel: false,
  retries: inCI ? 1 : 0,
  reporter: inCI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: "http://localhost:3000",
    trace: "retain-on-failure", // a step-by-step recording of any failing test, for debugging
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `${django} runserver 127.0.0.1:8000 --noreload`,
      url: "http://127.0.0.1:8000/api/health/",
      reuseExistingServer: !inCI, // locally, reuse a server you already started
      timeout: 120_000,
    },
    {
      // The production build, not `next dev`: it's what users get, and it's faster to click through.
      command: "npm run build && npm run start",
      url: "http://localhost:3000/login",
      reuseExistingServer: !inCI,
      timeout: 300_000,
    },
  ],
});
