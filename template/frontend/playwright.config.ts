import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:5173" },
  projects: [
    { name: "dev", testIgnore: ["packaged/**"] },
    { name: "packaged", testDir: "./e2e/packaged" },
  ],
});
