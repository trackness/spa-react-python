import { type ChildProcess, spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { setTimeout } from "node:timers/promises";
import type { TestProject } from "vitest/node";

declare module "vitest" {
  export interface ProvidedContext {
    apiBaseUrl: string;
  }
}

declare global {
  // Process-wide, as watch mode can rerun the setup from a fresh module instance: undefined until the first run, null after a teardown.
  var contractBackend: { group?: number; dataDir: string } | null | undefined;
}

function signalGroup(group: number, signal: NodeJS.Signals) {
  try {
    process.kill(-group, signal);
  } catch {
    // The group is gone; macOS reports a group left with only a zombie as EPERM.
  }
}

export default async function setup(project: TestProject) {
  const url = project.getProvidedContext().apiBaseUrl;
  const dataDir = mkdtempSync(path.join(tmpdir(), "backend-"));
  // An interrupted Vitest exits without the teardown, and a terminal's Ctrl-C does not reach the detached backend.
  if (globalThis.contractBackend === undefined)
    process.on("exit", () => {
      const left = globalThis.contractBackend;
      if (left?.group !== undefined) signalGroup(left.group, "SIGKILL");
      if (left) rmSync(left.dataDir, { recursive: true, force: true });
    });
  const backend: { group?: number; dataDir: string } = { dataDir };
  globalThis.contractBackend = backend;
  // A developer's exported OTEL_* variables must not reach the test backend, as the backend's own pytest suite also ensures.
  const env = {
    ...Object.fromEntries(
      Object.entries(process.env).filter(
        ([name]) => !/^(FRONTEND_)?OTEL_/.test(name),
      ),
    ),
    UVICORN_HOST: "127.0.0.1",
    UVICORN_PORT: new URL(url).port,
    UVICORN_TIMEOUT_GRACEFUL_SHUTDOWN: "10",
    DATABASE_PATH: path.join(dataDir, "app.db"),
    PYTHON_DOTENV_DISABLED: "1",
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: `${project.getProvidedContext().otlpReceiverUrl}/v1/traces`,
    OTEL_BSP_SCHEDULE_DELAY: "100",
  };
  const cwd = path.resolve(import.meta.dirname, "../../../backend");
  let server: ChildProcess | undefined;

  async function teardown() {
    if (server?.exitCode === null && server.signalCode === null) {
      const exited = once(server, "exit");
      // SIGTERM to the whole group: uv forwards it as well, and Uvicorn treats only a second SIGINT as a forced exit.
      signalGroup(server.pid!, "SIGTERM");
      // A backend still in lifespan startup ignores SIGTERM; 30 s outlasts its default 25 s shutdown budget.
      if (
        (await Promise.race([
          exited,
          setTimeout(30_000, "timeout", { ref: false }),
        ])) === "timeout"
      ) {
        signalGroup(server.pid!, "SIGKILL");
        await exited;
      }
    }
    rmSync(dataDir, { recursive: true, force: true });
    globalThis.contractBackend = null;
  }

  try {
    const migration = spawnSync("uv", ["run", "alembic", "upgrade", "head"], {
      cwd,
      env,
      stdio: "inherit",
    });
    if (migration.status !== 0) {
      throw new Error(
        `alembic upgrade head failed: ${migration.error?.message ?? (migration.signal ? `killed by ${migration.signal}` : `exit status ${migration.status}`)}`,
      );
    }

    server = spawn(
      "uv",
      ["run", "uvicorn", "app.main:create_app", "--factory"],
      {
        cwd,
        env,
        stdio: "inherit",
        detached: true,
      },
    );
    // The teardown or the exit hook stops it; it alone must not keep Vitest running.
    server.unref();
    backend.group = server.pid;
    await once(server, "spawn");
    const deadline = Date.now() + 60_000;
    while (
      !(await fetch(`${url}/healthz`, {
        signal: AbortSignal.timeout(5_000),
      }).then(
        (response) => response.ok,
        () => false,
      ))
    ) {
      if (server.exitCode !== null || server.signalCode !== null) {
        throw new Error(
          `The backend exited with ${server.exitCode ?? server.signalCode} before ${url}/healthz answered`,
        );
      }
      if (Date.now() >= deadline) {
        throw new Error(
          `The backend did not answer ${url}/healthz within 60 s`,
        );
      }
      await setTimeout(200);
    }
  } catch (error) {
    await teardown();
    throw error;
  }

  return teardown;
}
