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

export default async function setup(project: TestProject) {
  if (process.env.API_BASE_URL !== undefined) return;
  const url = project.getProvidedContext().apiBaseUrl;
  const dataDir = mkdtempSync(path.join(tmpdir(), "backend-"));
  const env = {
    ...process.env,
    HOST: "127.0.0.1",
    PORT: new URL(url).port,
    DATABASE_PATH: path.join(dataDir, "app.db"),
    PYTHON_DOTENV_DISABLED: "1",
  };
  const cwd = path.resolve(import.meta.dirname, "../../../backend");
  let server: ChildProcess | undefined;

  async function teardown() {
    if (server?.exitCode === null && server.signalCode === null) {
      const exited = once(server, "exit");
      server.kill("SIGINT");
      // A backend still in lifespan startup ignores SIGINT; 30 s outlasts its default 25 s shutdown budget.
      if (
        (await Promise.race([
          exited,
          setTimeout(30_000, "timeout", { ref: false }),
        ])) === "timeout"
      ) {
        // uv cannot pass SIGKILL on, so its children are killed by PID first.
        const children = spawnSync("pgrep", ["-P", String(server.pid)], {
          encoding: "utf8",
        });
        for (const pid of (children.stdout ?? "").split("\n").filter(Boolean))
          process.kill(Number(pid), "SIGKILL");
        server.kill("SIGKILL");
        await exited;
      }
    }
    rmSync(dataDir, { recursive: true, force: true });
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

    server = spawn("uv", ["run", "python", "-m", "app.launcher"], {
      cwd,
      env,
      stdio: "inherit",
    });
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
