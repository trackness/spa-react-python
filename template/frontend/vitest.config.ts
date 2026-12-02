import { mkdirSync, readdirSync, rmSync } from "node:fs";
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

// API_BASE_URL targets a running instance; otherwise src/test/backend.ts starts one here.
const apiBaseUrl =
  process.env.API_BASE_URL ?? `http://127.0.0.1:${await freePort()}`;
const otlpReceiverUrl = `http://127.0.0.1:${await freePort()}`;

function running(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    // EPERM: the process exists but belongs to another user.
    return (error as NodeJS.ErrnoException).code === "EPERM";
  }
}

declare global {
  // Process-wide, as Vitest evaluates this file more than once per process, each time as a fresh module.
  var browserCacheReady: boolean | undefined;
}

// A shared optimizer cache goes stale when a test adds an import and is rebuilt under a concurrent run, so each Vitest process gets its own.
const viteCache = path.join(import.meta.dirname, "node_modules/.vite");
const browserCacheDir = path.join(viteCache, `browser-${process.pid}`);
if (!globalThis.browserCacheReady) {
  globalThis.browserCacheReady = true;
  mkdirSync(viteCache, { recursive: true });
  // Also this process's own name, which a reused PID could have left with a stale cache.
  for (const name of readdirSync(viteCache)) {
    const pid = /^browser-(\d+)$/.exec(name)?.[1];
    if (pid && (Number(pid) === process.pid || !running(Number(pid))))
      rmSync(path.join(viteCache, name), { recursive: true, force: true });
  }
  process.on("exit", () =>
    rmSync(browserCacheDir, { recursive: true, force: true }),
  );
}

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
              provide: { apiBaseUrl, otlpReceiverUrl },
              globalSetup: ["src/test/backend.ts", "src/test/otlp-receiver.ts"],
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
