import { context, logs, propagation, trace } from "@opentelemetry/api";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRouteWithContext,
  createRoute,
  createRouter,
  notFound,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { createRoot } from "react-dom/client";
import { afterEach, expect, inject, test, vi } from "vitest";
import { page } from "vitest/browser";
import { listOwners } from "@/client";
import { routerDefaults } from "@/router";
import type { RouterContext } from "@/routes/__root";
import { PetsForm } from "@/test/pets-form";
import { renderWithQuery, testQueryClient } from "@/test/render";
import { initTelemetry, type TelemetryHandle } from "./init";
import { reportCaughtError, reportRecoverableError } from "./report";

type Received = {
  path: string;
  contentType: string;
  status: number;
  text: string;
  hex: string;
};
type KeyValue = {
  key: string;
  value: {
    stringValue?: string;
    intValue?: string | number;
    boolValue?: boolean;
  };
};
type OtlpSpan = { traceId: string; spanId: string; attributes?: KeyValue[] };
type OtlpLogRecord = { eventName?: string; attributes?: KeyValue[] };
type Traces = { resourceSpans: { scopeSpans: { spans: OtlpSpan[] }[] }[] };
type Logs = {
  resourceLogs: { scopeLogs: { logRecords: OtlpLogRecord[] }[] }[];
};

const receiver = inject("otlpReceiverUrl");
const config = {
  logsEndpoint: `${receiver}/v1/logs`,
  tracesEndpoint: `${receiver}/v1/traces`,
  serviceName: "browser-test",
};
const nativeFetch = globalThis.fetch;
let handle: TelemetryHandle | undefined;

async function received(): Promise<Received[]> {
  return (await (
    await nativeFetch(`${receiver}/records`)
  ).json()) as Received[];
}

function exported<T>(records: Received[], path: string): T[] {
  return records
    .filter(
      (r) => r.path === path && r.contentType.startsWith("application/json"),
    )
    .map((r) => JSON.parse(r.text) as T);
}

const spans = (records: Received[]) =>
  exported<Traces>(records, "/v1/traces").flatMap((b) =>
    b.resourceSpans.flatMap((r) => r.scopeSpans.flatMap((s) => s.spans)),
  );
const logRecords = (records: Received[]) =>
  exported<Logs>(records, "/v1/logs").flatMap((b) =>
    b.resourceLogs.flatMap((r) => r.scopeLogs.flatMap((s) => s.logRecords)),
  );
const attributes = (item: { attributes?: KeyValue[] }) =>
  Object.fromEntries(
    (item.attributes ?? []).map(({ key, value }) => [
      key,
      value.stringValue ?? value.intValue ?? value.boolValue,
    ]),
  );
const backendTraceHas = (records: Received[], ...hexIds: string[]) =>
  records.some(
    (r) =>
      r.path === "/v1/traces" &&
      r.contentType.startsWith("application/x-protobuf") &&
      hexIds.every((id) => r.hex.includes(id)),
  );

async function settle(): Promise<void> {
  // The fetch instrumentation ends a span after it has read a clone of the response body.
  await new Promise((resolve) => setTimeout(resolve, 100));
}

async function stop(): Promise<void> {
  await handle?.shutdown().catch(() => undefined); // rejects after failed exports; the application never awaits it
  handle = undefined;
}

afterEach(async () => {
  await nativeFetch(`${receiver}/status/200`, { method: "POST" }); // first, so retried exports succeed and shutdown is quick
  await stop();
  trace.disable();
  context.disable();
  propagation.disable();
  logs.disable();
  await nativeFetch(`${receiver}/records`, { method: "DELETE" });
  vi.restoreAllMocks();
});

const root = createRootRouteWithContext<RouterContext>()({ component: Outlet });
const failing = createRoute({
  getParentRoute: () => root,
  path: "/failing",
  component: function Failing(): never {
    throw new Error("boundary failure");
  },
});
const missing = createRoute({
  getParentRoute: () => root,
  path: "/missing",
  component: function Missing() {
    notFound({ throw: true }); // throws the plain not-found object, which only-throw-error rejects in a throw statement
    return null;
  },
  // Only the throwing route's own notFoundComponent catches a notFound() thrown while rendering.
  notFoundComponent: routerDefaults.defaultNotFoundComponent,
});

const routeTree = root.addChildren([failing, missing]);

function mount(path: string): () => void {
  const queryClient = testQueryClient();
  const router = createRouter({
    routeTree,
    context: { queryClient },
    history: createMemoryHistory({ initialEntries: [path] }),
    ...routerDefaults,
  });
  const container = document.body.appendChild(document.createElement("div"));
  const reactRoot = createRoot(container, {
    onCaughtError: reportCaughtError,
    onUncaughtError: reportCaughtError,
    onRecoverableError: reportRecoverableError,
  });
  reactRoot.render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return () => {
    reactRoot.unmount();
    container.remove();
  };
}

test("without a destination nothing starts, nothing is exported and the console still works", async () => {
  expect(initTelemetry(undefined)).toBeUndefined();
  expect(
    initTelemetry({
      logsEndpoint: null,
      tracesEndpoint: null,
      serviceName: "browser-test",
    }),
  ).toBeUndefined();
  expect(globalThis.fetch).toBe(nativeFetch);
  const errors = vi.spyOn(console, "error");
  reportCaughtError(new Error("nowhere to go"), { componentStack: "" });
  expect(errors).toHaveBeenCalledWith(new Error("nowhere to go"));
  await fetch("/healthz");
  await new Promise((resolve) => setTimeout(resolve, 1500)); // longer than the logs batch delay
  expect(spans(await received())).toEqual([]);
  expect(logRecords(await received())).toEqual([]);
});

test("one span per API request, propagated to the backend, with sensitive parameters redacted", async () => {
  handle = initTelemetry(config);
  const response = await fetch(
    "/healthz?code=SENTINEL-CODE&state=SENTINEL-STATE",
  );
  expect(await response.json()).toEqual({ status: "ok" });
  await settle();
  await stop();
  const healthz = spans(await received()).filter((s) =>
    String(attributes(s)["url.full"]).includes("/healthz"),
  );
  expect(healthz).toHaveLength(1);
  expect(attributes(healthz[0])["url.full"]).toMatch(
    /\/healthz\?code=REDACTED&state=REDACTED$/,
  );
  expect(
    spans(await received()).some((s) =>
      String(attributes(s)["url.full"]).startsWith(receiver),
    ),
  ).toBe(false);
  await expect
    .poll(
      async () =>
        backendTraceHas(
          await received(),
          healthz[0].traceId,
          healthz[0].spanId,
        ),
      { timeout: 5000 },
    )
    .toBe(true);
  expect((await received()).some((r) => r.text.includes("SENTINEL"))).toBe(
    false,
  );
});

test("uncaught errors and unhandled rejections each produce one exception record", async () => {
  handle = initTelemetry(config);
  window.dispatchEvent(
    new ErrorEvent("error", {
      error: new TypeError("uncaught failure"),
      message: "uncaught failure",
    }),
  );
  const rejection = Promise.reject(new Error("unhandled rejection"));
  rejection.catch(() => undefined);
  window.dispatchEvent(
    new PromiseRejectionEvent("unhandledrejection", {
      promise: rejection,
      reason: new Error("unhandled rejection"),
    }),
  );
  await stop();
  const records = logRecords(await received());
  expect(
    records.map((r) => [
      r.eventName,
      attributes(r)["exception.type"],
      attributes(r)["exception.message"],
    ]),
  ).toEqual([
    ["exception", "TypeError", "uncaught failure"],
    ["exception", "Error", "unhandled rejection"],
  ]);
  expect(
    records.every((r) =>
      String(attributes(r)["exception.stacktrace"]).includes("Error"),
    ),
  ).toBe(true);
});

test("a boundary-caught error gives one record and still reaches the console", async () => {
  handle = initTelemetry(config);
  const errors = vi.spyOn(console, "error");
  const unmount = mount("/failing");
  await expect
    .element(page.getByRole("status"))
    .toHaveTextContent("Something went wrong.");
  unmount();
  await stop();
  const records = logRecords(await received());
  expect(records).toHaveLength(1);
  expect(attributes(records[0])).toMatchObject({
    "exception.type": "Error",
    "exception.message": "boundary failure",
  });
  expect(String(attributes(records[0])["react.component_stack"])).toContain(
    "Failing",
  );
  expect(errors).toHaveBeenCalledWith(new Error("boundary failure"));
});

test("a notFound() thrown by a route component gives no record", async () => {
  handle = initTelemetry(config);
  const errors = vi.spyOn(console, "error");
  const unmount = mount("/missing");
  await expect
    .element(page.getByRole("heading", { name: "Page not found" }))
    .toBeVisible();
  unmount();
  await stop();
  expect(logRecords(await received())).toEqual([]);
  expect(errors).not.toHaveBeenCalled();
});

test("an error React recovers from gives one record of the original error", async () => {
  handle = initTelemetry(config);
  vi.spyOn(console, "error");
  let calls = 0;
  function FlakyOnce() {
    calls += 1;
    if (calls === 1) throw new Error("first render failed");
    return <p>Recovered</p>;
  }
  const container = document.body.appendChild(document.createElement("div"));
  const reactRoot = createRoot(container, {
    onCaughtError: reportCaughtError,
    onUncaughtError: reportCaughtError,
    onRecoverableError: reportRecoverableError,
  });
  reactRoot.render(<FlakyOnce />);
  await expect.element(page.getByText("Recovered")).toBeVisible();
  reactRoot.unmount();
  container.remove();
  await stop();
  const records = logRecords(await received());
  expect(records).toHaveLength(1);
  expect(attributes(records[0])).toMatchObject({
    "exception.message": "first render failed",
  });
  expect(attributes(records[0])["react.component_stack"]).toBeDefined();
});

test("a failing receiver leaves the application and the console working", async () => {
  await nativeFetch(`${receiver}/status/503`, { method: "POST" });
  handle = initTelemetry(config);
  const log = vi.spyOn(console, "log");
  reportCaughtError(new Error("reported while the receiver fails"), {
    componentStack: "",
  });
  await expect
    .poll(
      async () =>
        (await received()).some(
          (r) => r.path === "/v1/logs" && r.status === 503,
        ),
      { timeout: 5000 },
    )
    .toBe(true);
  expect(await (await fetch("/healthz")).json()).toEqual({ status: "ok" });
  console.log("still here");
  expect(log).toHaveBeenCalledWith("still here");
});

test("form values never reach an export", async () => {
  handle = initTelemetry(config);
  const name = `Form value ${crypto.randomUUID()}`;
  await renderWithQuery(<PetsForm clientValidation={false} name={name} />);
  await page.getByLabelText("Lives").fill("3");
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(async () =>
      (await listOwners({ throwOnError: true })).data.some(
        (owner) => owner.name === name,
      ),
    )
    .toBe(true);
  await settle();
  await stop();
  const post = spans(await received()).find(
    (s) => attributes(s)["http.request.method"] === "POST",
  );
  expect(post).toBeDefined();
  await expect
    .poll(async () => backendTraceHas(await received(), post!.traceId), {
      timeout: 5000,
    })
    .toBe(true);
  expect((await received()).some((r) => r.text.includes(name))).toBe(false);
});
