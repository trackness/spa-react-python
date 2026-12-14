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
import type { ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, inject, test, vi } from "vitest";
import { page } from "vitest/browser";
import { routerDefaults } from "@/router";
import type { RouterContext } from "@/routes/__root";
import { testQueryClient } from "@/test/render";
import { productionErrorHandlers, startTelemetry } from "./start";

type Received = {
  path: string;
  contentType: string;
  text: string;
  hex: string;
};
type Exported = {
  traceId?: string;
  spanId?: string;
  attributes?: { key: string; value: { stringValue?: string } }[];
};
type Traces = { resourceSpans: { scopeSpans: { spans: Exported[] }[] }[] };
type Logs = {
  resourceLogs: { scopeLogs: { logRecords: Exported[] }[] }[];
};

const receiver = inject("otlpReceiverUrl");
const config = {
  logsEndpoint: `${receiver}/v1/logs`,
  tracesEndpoint: `${receiver}/v1/traces`,
  serviceName: "browser-test",
};
const nativeFetch = globalThis.fetch;
let sdk: ReturnType<typeof startTelemetry>;

async function received(path: string): Promise<Received[]> {
  const records = (await (
    await nativeFetch(`${receiver}/records`)
  ).json()) as Received[];
  return records.filter((record) => record.path === path);
}

// The browser exports JSON, the backend protobuf.
const fromBrowser = (record: Received) =>
  record.contentType.startsWith("application/json");

const spans = async () =>
  (await received("/v1/traces"))
    .filter(fromBrowser)
    .flatMap((record) => (JSON.parse(record.text) as Traces).resourceSpans)
    .flatMap((resource) => resource.scopeSpans.flatMap((s) => s.spans));

const exceptions = async () =>
  (await received("/v1/logs"))
    .filter(fromBrowser)
    .flatMap((record) => (JSON.parse(record.text) as Logs).resourceLogs)
    .flatMap((resource) => resource.scopeLogs.flatMap((s) => s.logRecords))
    .map((record) => attribute(record, "exception.message"));

const attribute = (item: Exported, name: string) =>
  item.attributes?.find(({ key }) => key === name)?.value.stringValue;

async function request(url: string): Promise<void> {
  await (await fetch(url)).text();
  // The fetch instrumentation ends a span after it has read a clone of the response body.
  await new Promise((resolve) => setTimeout(resolve, 100));
}

async function stop(): Promise<void> {
  await sdk?.shutdown();
  sdk = undefined;
}

afterEach(async () => {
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

function render(node: ReactNode): () => void {
  const container = document.body.appendChild(document.createElement("div"));
  const reactRoot = createRoot(container, productionErrorHandlers);
  reactRoot.render(node);
  return () => {
    reactRoot.unmount();
    container.remove();
  };
}

function mount(path: string): () => void {
  const queryClient = testQueryClient();
  const router = createRouter({
    routeTree,
    context: { queryClient },
    history: createMemoryHistory({ initialEntries: [path] }),
    ...routerDefaults,
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

test("without an address nothing starts", () => {
  expect(startTelemetry(undefined)).toBeUndefined();
  expect(
    startTelemetry({ ...config, logsEndpoint: null, tracesEndpoint: null }),
  ).toBeUndefined();
  expect(globalThis.fetch).toBe(nativeFetch);
});

test.each([
  ["logs", { ...config, tracesEndpoint: null }, ["only one"], 0],
  ["traces", { ...config, logsEndpoint: null }, [], 1],
])(
  "with only an address for %s the other signal is sent nowhere",
  async (_, oneSignal, messages, spanCount) => {
    sdk = startTelemetry(oneSignal);
    await request("/healthz");
    reportError(new Error("only one"));
    await stop();
    expect(await exceptions()).toEqual(messages);
    expect(await spans()).toHaveLength(spanCount);
    const requested = performance
      .getEntriesByType("resource")
      .map(({ name }) => new URL(name).origin);
    expect(new Set(requested)).not.toContain("http://localhost:4318");
  },
);

test("a request gives one span, in the backend's trace, without its secrets", async () => {
  sdk = startTelemetry(config);
  await request("/api/owners?code=SECRET&sig=SECRET&page=1");
  await stop();
  const [span, ...others] = await spans();
  expect(others).toEqual([]);
  expect(attribute(span, "url.full")).toBe(
    `${location.origin}/api/owners?code=REDACTED&sig=REDACTED&page=1`,
  );
  await expect
    .poll(
      async () =>
        (await received("/v1/traces")).some(
          (record) =>
            !fromBrowser(record) &&
            record.hex.includes(span.traceId!) &&
            record.hex.includes(span.spanId!),
        ),
      { timeout: 5000 },
    )
    .toBe(true);
});

test("an unhandled error and an unhandled rejection are each recorded once", async () => {
  sdk = startTelemetry(config);
  reportError(new TypeError("uncaught failure"));
  void Promise.reject(new Error("unhandled rejection"));
  await new Promise((resolve) => setTimeout(resolve, 100)); // the browser reports a rejection in a later task
  await stop();
  expect(await exceptions()).toEqual([
    "uncaught failure",
    "unhandled rejection",
  ]);
});

test("an error a boundary catches is recorded once", async () => {
  sdk = startTelemetry(config);
  const unmount = mount("/failing");
  await expect
    .element(page.getByRole("status"))
    .toHaveTextContent("Something went wrong.");
  unmount();
  await stop();
  expect(await exceptions()).toEqual(["boundary failure"]);
});

test("a page that is not found is no error", async () => {
  sdk = startTelemetry(config);
  const unmount = mount("/missing");
  await expect
    .element(page.getByRole("heading", { name: "Page not found" }))
    .toBeVisible();
  unmount();
  await stop();
  expect(await exceptions()).toEqual([]);
});

test("an error React recovers from is recorded once, as the original", async () => {
  sdk = startTelemetry(config);
  let calls = 0;
  function FlakyOnce() {
    calls += 1;
    if (calls === 1) throw new Error("first render failed");
    return <p>Recovered</p>;
  }
  const unmount = render(<FlakyOnce />);
  await expect.element(page.getByText("Recovered")).toBeVisible();
  unmount();
  await stop();
  expect(await exceptions()).toEqual(["first render failed"]);
});
