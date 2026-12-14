import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  // Below the jobs' 15-minute limit, so Playwright stops first and still writes its report.
  globalTimeout: process.env.CI ? 5 * 60 * 1000 : undefined,
  // Only in CI: after a local failure the HTML reporter serves its report and waits.
  reporter: process.env.CI ? [["failures"], ["html"]] : "list",
  use: {
    baseURL:
      process.env.BASE_URL ??
      `http://localhost:${process.env.FRONTEND_PORT || 5173}`,
    trace: "on-first-retry",
  },
  projects: [
    { name: "dev", testIgnore: ["packaged/**"] },
    { name: "packaged", testDir: "./e2e/packaged" },
  ],
});
