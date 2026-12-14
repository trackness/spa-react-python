import { spawn } from "node:child_process";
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
  const url = project.getProvidedContext().apiBaseUrl;
  const dataDir = mkdtempSync(path.join(tmpdir(), "backend-"));
  // A developer's exported OTEL_* variables must not reach the test backend, as the backend's own pytest suite also ensures.
  const env = {
    ...Object.fromEntries(
      Object.entries(process.env).filter(
        ([name]) => !/^(FRONTEND_)?OTEL_/.test(name),
      ),
    ),
    UVICORN_HOST: "127.0.0.1",
    UVICORN_PORT: new URL(url).port,
    DATABASE_PATH: path.join(dataDir, "app.db"),
    PYTHON_DOTENV_DISABLED: "1",
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: `${project.getProvidedContext().otlpReceiverUrl}/v1/traces`,
    OTEL_BSP_SCHEDULE_DELAY: "100",
  };
  const server = spawn(
    "uv run alembic upgrade head && uv run uvicorn app.main:create_app --factory",
    {
      cwd: path.resolve(import.meta.dirname, "../../../backend"),
      env,
      stdio: "inherit",
      shell: true,
      detached: true,
    },
  );
  // Nothing of this backend is kept, so its whole process group is killed, as Playwright's webServer does.
  function stop() {
    process.off("exit", stop);
    if (server.exitCode === null && server.signalCode === null)
      process.kill(-server.pid!, "SIGKILL");
    rmSync(dataDir, { recursive: true, force: true });
  }
  // An interrupted Vitest and a failed setup exit without the teardown.
  process.on("exit", stop);

  const deadline = AbortSignal.timeout(60_000);
  while (
    !(await fetch(`${url}/healthz`, { signal: deadline }).then(
      (response) => response.ok,
      () => false,
    ))
  ) {
    if (server.exitCode !== null || deadline.aborted)
      throw new Error(
        `The backend exited or did not answer ${url}/healthz within 60 s`,
      );
    await setTimeout(200);
  }
  return stop;
}
