import { rmSync } from "node:fs";
import { createServer } from "node:net";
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

// src/test/backend.ts starts the backend the contract tests call here.
const apiBaseUrl = `http://127.0.0.1:${await freePort()}`;
const otlpReceiverUrl = `http://127.0.0.1:${await freePort()}`;

// Overlapping runs rebuild a shared optimizer cache under each other and fail, so each process gets its own, removed on exit.
const cacheDir = `node_modules/.vite/browser-${process.pid}`;
process.on("exit", () => rmSync(cacheDir, { recursive: true, force: true }));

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
            cacheDir,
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
