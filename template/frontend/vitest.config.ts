import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import path from "node:path";
import { playwright } from "@vitest/browser-playwright";
import { defineConfig, mergeConfig } from "vitest/config";
import viteConfig, { backendProxy } from "./vite.config.ts";

function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address() as { port: number };
      server.close(() => resolve(port));
    });
  });
}

// API_BASE_URL targets a running instance (SP4's packaged contract run); otherwise src/test/backend.ts starts one here.
const apiBaseUrl =
  process.env.API_BASE_URL ?? `http://127.0.0.1:${await freePort()}`;

// A shared optimizer cache goes stale when a test adds an import and is rebuilt under a concurrent run, so each run gets its own.
const viteCache = path.join(import.meta.dirname, "node_modules/.vite");
mkdirSync(viteCache, { recursive: true });
const browserCacheDir = mkdtempSync(path.join(viteCache, "browser-"));
process.on("exit", () =>
  rmSync(browserCacheDir, { recursive: true, force: true }),
);

export default defineConfig((configEnv) =>
  mergeConfig(
    viteConfig(configEnv),
    defineConfig({
      test: {
        coverage: {
          provider: "v8",
          include: ["src/**"],
          exclude: [
            "src/client/**",
            "src/routeTree.gen.ts",
            "src/test/**",
            "src/**/*.test.{ts,tsx}",
          ],
        },
        projects: [
          {
            test: {
              name: "unit",
              environment: "node",
              include: ["src/**/*.test.ts"],
            },
          },
          {
            // strictPort: false lets a second run take the next browser API port; the dev server keeps strictPort.
            server: { proxy: backendProxy(apiBaseUrl), strictPort: false },
            cacheDir: browserCacheDir,
            test: {
              name: "browser",
              include: ["src/**/*.test.tsx"],
              provide: { apiBaseUrl },
              globalSetup: ["src/test/backend.ts"],
              browser: {
                enabled: true,
                headless: true,
                provider: playwright(),
                instances: [{ browser: "chromium" }],
              },
            },
          },
        ],
      },
    }),
  ),
);
