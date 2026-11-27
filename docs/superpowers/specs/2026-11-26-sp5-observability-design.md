# SP5 — Observability: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** BE-25–BE-38, BE-40–BE-47, FE-39, FE-41–FE-56.
- **Depends on:**
  - SP2: the `configure_logging()` pipeline, `create_app` lifespan composition, the shutdown deadline (D0-10), the shared outbound client, and `SessionDep` and the engine.
  - SP3: `src/main.tsx`, the router error component, and the `browser` Vitest project with its `globalSetup` pattern.
  - SP4: `index.html` served by `app.frontend()`, and the packaged suites.
- **Delivers:**
  - backend traces, metrics (OTLP and Prometheus) and OTLP logs;
  - trace-correlated structured logs and sensitive-data redaction;
  - browser logs and traces, configured at runtime;
  - in-test OTLP receivers;
  - the telemetry README sections.

## 1. Intent

Operators can send traces, metrics and logs to their own OpenTelemetry-compatible backend, or scrape Prometheus, by setting environment variables. With nothing set, the application does no export and behaves exactly as before. Every log line, in the container and in OTLP, carries the trace it belongs to. Nothing the authentication flow handles (codes, tokens, cookies, secrets) ever reaches logs, traces or browser configuration. Telemetry can never take the application down.

## 2. Goals, non-goals, anti-goals

- **Goals:** the units in §8, built as one cohesive feature that joins the core only at D0-06's integration points.
- **Non-goals:**
  - frontend metrics (FE-49);
  - a bundled collector (BE-31);
  - multi-process Prometheus support (BE-38).
- **Anti-goals:**
  - an export attempt without a configured destination;
  - export failures surfacing as request errors or silencing stdout logs;
  - the same event exported twice;
  - OpenTelemetry's own diagnostics feeding back into OTLP export;
  - credentials in `/runtime-config.js`.

## 3. Constraints

The units in §8, plus IN-01, IC-01–IC-07 and CI-14. One Uvicorn process (BE-38). The OpenTelemetry Browser packages are pre-1.0, so a minor release may break them (E5-06).

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| Per-signal on/off switches (backend) | (a) The standard `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER` and `OTEL_LOGS_EXPORTER` lists, with `otlp` active only when an OTLP endpoint is explicitly set. (b) Custom boolean settings. | **(a).** These are the specification's own variables (E5-01), so operators already know them. Their spec default is `otlp`, but the specification's default endpoint is `http://localhost:4318` (E5-02), so honouring it with nothing configured would attempt export. Requiring an explicit endpoint satisfies BE-31's "without a destination … without attempting trace export". `prometheus` is opt-in, as BE-35 requires. |
| Where the Prometheus endpoint lives | (a) Mount `/metrics` on the FastAPI application, as in the FastAPI integration BE-35 links. (b) A separate exporter port. | **(a).** It keeps one published port and follows BE-35's referenced FastAPI integration pattern. |
| How the browser gets runtime configuration | (a) A classic `<script src="/runtime-config.js">` in `<head>`, served by the backend from settings. (b) `fetch('/api/…')` before render. (c) Build-time variables. | **(a).** A classic script runs before module scripts (E5-05), so telemetry can initialize synchronously before the application (FE-42, FE-50) without delaying the first render (FE-31). It is same-origin and not inline, so it is CSP-friendly. (c) would need a rebuild for every destination change, which FE-44 forbids. If the script fails to load, there is simply no export. |
| Boundary error reporting | (a) React 19 root options `onCaughtError` and `onUncaughtError` in `createRoot`. (b) A hook in each error component. (c) `ConsoleInstrumentation`. | **(a).** React calls `onCaughtError` once for every error any error boundary catches, router boundaries included (E5-03), which gives exactly one record per caught error (FE-42). The handler calls `console.error`, because providing the option replaces React's default console logging (E5-03). (c) would export a second record for the same error. |

## 5. Design

**D5-01 Backend telemetry module (`app/telemetry/`).** `TelemetrySettings` reads the process environment only and sets no `env_file`, because the OpenTelemetry SDK reads every `OTEL_*` variable from the environment and nowhere else (E5-07); one source keeps the settings and the SDK in agreement (D0-08). It resolves which exporters are active from the standard variables (E5-01, E5-02):

| Signal | Variable | Value that activates | Required besides |
|---|---|---|---|
| Traces | `OTEL_TRACES_EXPORTER` | `otlp` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` or `OTEL_EXPORTER_OTLP_ENDPOINT` |
| Metrics | `OTEL_METRICS_EXPORTER` | `otlp` | `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` or `OTEL_EXPORTER_OTLP_ENDPOINT` |
| Metrics | `OTEL_METRICS_EXPORTER` | `prometheus` | nothing else |
| Logs | `OTEL_LOGS_EXPORTER` | `otlp` | `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` or `OTEL_EXPORTER_OTLP_ENDPOINT` |

- **Parsing rules:**
  - Each variable is a comma-separated list, case-insensitive.
  - Its default is the specification's `otlp`, but `otlp` stays inactive without an explicitly set endpoint.
  - `none` disables the signal. Unknown values produce a warning and are ignored, as the specification requires.
- **Exporters:**
  - OTLP over HTTP/protobuf, the specification's default protocol.
  - Headers come from `OTEL_EXPORTER_OTLP_*HEADERS` (authentication) and the endpoint from `OTEL_EXPORTER_OTLP_*ENDPOINT`.
  - Each exporter's timeout is set to 5 s unless `OTEL_EXPORTER_OTLP_*TIMEOUT` is given (BE-47).
- **Service identity:** a `Resource` with `service.name` set to the sentinel slug, overridable by the standard `OTEL_SERVICE_NAME`.

`setup_telemetry(app, settings, engine, http_client)` is called from `create_app`. It creates this application's own tracer, meter and logger providers. They are passed explicitly to every instrumentor and handler, and no global provider is set, so tests can build many applications with different settings in one process. The providers are:
- a `BatchSpanProcessor` when traces are active (BE-30);
- a `PeriodicExportingMetricReader` when OTLP metrics are active, and a Prometheus reader when Prometheus is active (BE-34). Both read the same meter provider and instruments;
- a `BatchLogRecordProcessor` when logs are active.

It then instruments, per application:
- FastAPI (`FastAPIInstrumentor.instrument_app`);
- the shared httpx2 client that `create_app()` constructed (D2-08), through the documented HTTPX instrumentation's per-client instrumentation (BE-26, BE-27).

Propagation is the default W3C trace context. The telemetry lifespan context is entered first, so it exits last (D0-10).
- **On entry** it instruments the process-wide instrumentors: SQLAlchemy (`SQLAlchemyInstrumentor().instrument(engine=…, skip_dep_check=True)`, installed without the `instruments` extra, with SQLAlchemy's `asyncio` extra installed, exactly as BE-45 states) and logging (D5-04). Every `BaseInstrumentor` is a process-wide singleton whose second `instrument()` does nothing, and SQLAlchemy's also wraps `create_engine` globally, so instrumenting them in `create_app` would leave an application that never started holding them for every later one (E5-09). The lifespan pairs them with the one running application.
- **On exit** it undoes the instrumentation, then shuts down each provider, which flushes it, on its own thread, and waits for them only until the telemetry reserve ends: the time left before `shutdown_deadline`, at most 5 s across all three providers (BE-47). There is no separate `force_flush`, because opentelemetry-sdk's batch processors ignore its timeout and only `MeterProvider.shutdown()` takes one (E5-08).

The feature joins the core only at D0-06's integration points: `create_app` builds `TelemetrySettings`, passes the trace-context processor to `configure_logging` (D5-04) and calls `setup_telemetry`, which includes the telemetry router and, when Prometheus is active, mounts `/metrics` (D5-02). SP2's lifespan enters the telemetry lifespan first. Redaction is core (D5-05).

**D5-02 Prometheus endpoint.** When `prometheus` is active, `setup_telemetry`, called from `create_app`, mounts the Prometheus client's ASGI app with `app.mount("/metrics", …)`, following the FastAPI integration BE-35 links, excluded from OpenAPI (BE-35). A mount is a path prefix, so the endpoint is `/metrics/`, and `/metrics` answers with a 307 to it. That stays until a `prometheus-client` release supports the documented `add_route` form, which the current release rejects (E5-14). The README places its configuration next to the single-process constraint: the OpenTelemetry Prometheus reader does not support multiprocessing, which is why the launcher runs exactly one Uvicorn process (BE-38).

**D5-03 Runtime frontend configuration (`GET /runtime-config.js`).** A telemetry router serves `text/javascript` with `Cache-Control: no-cache`. The body is `window.__RUNTIME_CONFIG__ = <JSON>;`, where the JSON is `{"telemetry": {"logsEndpoint": …|null, "tracesEndpoint": …|null, "serviceName": …}}`.
- **Source:** `FRONTEND_OTEL_LOGS_ENDPOINT` and `FRONTEND_OTEL_TRACES_ENDPOINT`. These are validated as absolute URLs and carry no headers or credentials (FE-44, FE-52).
- **Not part of the API:** the route is excluded from OpenAPI.
- **Applying changes:** destinations change by editing `.env` and running `docker compose up -d`, with no rebuild.
- **Loading:** `frontend/index.html` loads it with `<script src="/runtime-config.js"></script>` in `<head>`, before the module entry.
- **Development:** Vite proxies the path (D0-07).

**D5-04 Structured log correlation and OTLP log export.** SP2's pipeline is extended in `app/telemetry/logging.py`:
- **Trace context on records:** `LoggingInstrumentor().instrument(inject_trace_context=True, enable_log_auto_instrumentation=False)` injects trace context into standard-library records without replacing structlog's formatting (BE-28). `set_logging_format=False` alone injects nothing, and without `enable_log_auto_instrumentation=False` the instrumentor attaches a second root handler for the global logger provider (E5-11). The instrumentor is process-wide, so the telemetry lifespan instruments it on entry and uninstruments it on exit (D5-01, E5-09).
- **Container fields:** a structlog processor copies it into the container fields `trace_id`, `span_id` and `trace_flags`, the OpenTelemetry convention for non-OTLP logs (BE-28). `create_app` passes it to `configure_logging`'s `processors` parameter, which adds it to SP2's shared chain, used as both the main chain and `foreign_pre_chain`, so core logging imports nothing from telemetry (D0-06, D2-06).
- **Request isolation:** request-scoped values are bound with `structlog.contextvars` and cleared at the start of each request, which isolates concurrent requests in both the threadpool (`def` handlers) and the event loop (`async def`) (BE-29).
- **OTLP export:** when logs are active, one OpenTelemetry `LoggingHandler` is added to the root logger, beside the stdout handler (BE-40, BE-41). It sees application, Uvicorn and standard-library records once each, because no other logger has handlers (E2-04).
- **OTLP record shape:** each record's body is the event message, its other structlog keys become attributes, and an exception's type, message and stacktrace are carried in the standard attributes.
- **No feedback loop:** a filter on this handler drops records from `opentelemetry.*` loggers. The SDK's own export-failure diagnostics therefore go to stdout but never back into OTLP export (BE-46).
- **Stdout always runs:** the stdout handler is unaffected whether export is enabled or not (BE-40, BE-43).

**D5-05 Capture defaults and redaction (BE-25).**
- **The shared helper:** `redact_query(query: str) -> str` replaces the values of `code`, `state`, `session_state`, `id_token`, `access_token`, `refresh_token` and `client_secret` with `REDACTED`. It lives in the core logging module `app/logging.py`, outside the telemetry feature, because the container log needs it whether or not telemetry exports anything.
- **Access log:** `configure_logging()` installs a `logging.Filter` on the `uvicorn.access` logger, defined in the same core module. It rewrites the path argument's query with the helper before any handler runs.
- **Server spans:** FastAPI instrumentation's server request hook applies it to the URL attributes it records.
- **Client spans:** the httpx2 instrumentation's request hook applies it to outbound URLs.
- **Disabled capture:**
  - Request and response bodies, form values, and header capture are never enabled; the instrumentation defaults are kept.
  - Cookies and the `Authorization` header are never logged.
- **Ownership:** SP7 adds its sentinel tests over these paths (BE-55). The parameter list sits in core logging, which both the access-log filter and telemetry's hooks use.

**D5-06 Browser telemetry (`frontend/src/telemetry/`).**
- **Entry:** `init.ts` exports `initTelemetry(config)`. `src/main.tsx` imports `./telemetry/start` as its first import (FE-42, FE-50). That module calls `initTelemetry(window.__RUNTIME_CONFIG__?.telemetry)`.
- **SDK and instrumentations:** it uses `@opentelemetry/browser-sdk` with the fetch and errors instrumentations from `@opentelemetry/browser-instrumentation` (E5-06).
  - Fetch: instruments application API requests and propagates trace context to the same-origin backend. It ignores the configured telemetry endpoints, so export requests are never instrumented (FE-50).
  - Errors: captures uncaught errors and unhandled promise rejections (FE-42).
  - Console instrumentation is not used. Console output stays native (FE-42) and is never duplicated into records.
- **Export:**
  - Logs and traces export over OTLP/HTTP, each only when its own endpoint is configured (FE-43, FE-51).
  - `startBrowserSdk` defaults a signal without an endpoint to `http://localhost:4318` (E5-18), so "no endpoint, no export" is met by starting each signal on its own. `initTelemetry` starts nothing without an endpoint, starts `startLogsSdk` or `startTracesSdk` only for a signal whose endpoint is configured, and enables the errors and fetch instrumentations itself with that signal's providers. No export is then attempted for a signal without an endpoint.
  - Export failures are swallowed by the SDK's processors. The application and console continue (FE-46, FE-54).
- **Boundary errors:** `createRoot(root, { onCaughtError, onUncaughtError })` routes every error caught by a React or router boundary to `reportCaughtError(error, errorInfo)` (FE-39, FE-42). For each error it:
  1. Does nothing for `isNotFound(error)` (E5-04).
  2. Otherwise emits exactly one log record at ERROR severity, carrying the standard exception attributes and the component stack.
  3. Calls `console.error(error)`, because supplying the option replaces React's default console logging (E5-03).
- **Sensitive data:** no form values or request and response bodies are recorded. URLs recorded on spans pass through the same parameter list as D5-05 (FE-41).
- **Integration:** initialization and boundary integration stay cohesive (FE-47, FE-55). The feature joins the application only at D0-06's integration points: `main.tsx`'s first import and `createRoot` options, `index.html`'s configuration script, the Vite proxy entry and its `package.json` dependencies.

**D5-07 In-test OTLP receivers.**
- **Backend:** the fixtures `otlp_receiver` and `black_hole` live in the root `backend/tests/conftest.py`, because SP7's tests in `backend/tests/auth/` need them too and SP2's plan shares test behaviour only through fixtures. `otlp_receiver` runs a small HTTP server on a free port and decodes OTLP/HTTP protobuf requests with the `opentelemetry-proto` package, a dev dependency. `black_hole` is a destination that accepts connections but never responds (BE-46, BE-47).
- **Frontend:** a `globalSetup` receiver, in Node, for the `browser` Vitest project. It answers CORS preflight and records requests.
- Both receivers run only in tests.

**D5-08 README sections.**
- **Traces:** destination and authentication settings (`OTEL_TRACES_EXPORTER`, the endpoint and headers variables), applying changes with `docker compose up -d`, and verifying receipt by sending a request and finding its trace by `trace_id` from the container log (BE-32).
- **Metrics:** OTLP configuration and Prometheus scraping of `http://<host>:8000/metrics`, Prometheus's default path. The application redirects it to `/metrics/` (D5-02), and the default scrape follows the 307, because Prometheus's `follow_redirects` defaults to `true`. The scraper needs network access to the published port, and if `/metrics/` should stay private, a reverse proxy must not expose it. Applying changes and verifying receipt follow. When both delivery methods are on, send them to different backends or disable one, to avoid duplicate ingestion. The single-process constraint is stated here (BE-36, BE-38).
- **Logs:** `docker compose logs`, OTLP log configuration and verifying receipt. Collecting container output and exporting OTLP into the same backend duplicates every event, so choose one or deduplicate (BE-42).
- **Browser:**
  - The receiver must be reachable from users' browsers.
  - It must allow the application's origin through CORS for `POST` with `Content-Type`.
  - Any Content-Security-Policy must list the receiver in `connect-src`.
  - Credentials belong in an operator-managed reverse proxy in front of the receiver, never in browser configuration.
  - Changes apply with `docker compose up -d`. Receipt is verified by loading the page and finding its spans or logs (FE-44, FE-45, FE-52, FE-53).
- **Updating dependencies:**
  - The Python OpenTelemetry logs integration is still evolving. Check release notes and rerun the log delivery tests when updating (BE-44).
  - The Browser packages are pre-1.0, so a minor release may break them. They arrive in the frontend's single npm Dependabot group (D8-05), where the frontend tests and packaged checks gate them together (FE-48, FE-56).

## 6. Interfaces

- **Produces:**
  - `setup_telemetry()` and the telemetry lifespan;
  - `redact_query()` and the parameter list;
  - the OTLP receiver fixtures (backend and frontend);
  - `initTelemetry()` and `reportCaughtError()`;
  - `/runtime-config.js`, `/metrics/` (with `/metrics` redirecting to it) and the `FRONTEND_OTEL_*` settings.
- **Used by:**
  - SP6, whose job-failure logs go through this pipeline;
  - SP7, whose sentinel checks over logs and traces use these receivers and redaction (BE-55, FE-60).
- **Consumes:** the SP2, SP3 and SP4 items in the header.

## 7. Verification

| Check | Proves |
|---|---|
| With no `OTEL_*` variables, the application starts and serves, and the receiver sees nothing for traces, metrics or logs. | BE-31, BE-33, BE-35, BE-37, BE-40 |
| Each signal configured on its own produces delivery. A request trace contains FastAPI, SQLAlchemy and httpx2 spans (the httpx2 span from an outbound call to a `MockTransport`-free local stub) with propagated context. OTLP metrics arrive. `/metrics/` serves the same instrument names when Prometheus is on, `/metrics` redirects to it, and `/metrics/` returns 404 when it is off. | BE-26, BE-27, BE-30, BE-33, BE-34, BE-37 |
| OTLP log records cover application, `uvicorn.access` and standard-library loggers, each exactly once. Structured keys are present as attributes, exception attributes are present, and stdout JSON lines continue with export on and off. | BE-41, BE-43 |
| Stdout lines and OTLP records carry the `trace_id` and `span_id` of their request. Fifty concurrent requests split across a test-only `def` route and a test-only `async def` route never cross-contaminate trace IDs or bound context variables. | BE-28, BE-29 |
| With a black-hole destination, requests still succeed and stdout logging continues. Shutdown under the same condition finishes within drain plus cleanup (D0-10). | BE-46, BE-47 |
| The `uvicorn.access` filter redacts `code` and `state` from a request through the real launcher. Server and client span URL attributes are redacted. | BE-25 |
| `browser` project, frontend: no destination means no export requests and console output intact. With both destinations configured, the receiver gets one span per instrumented fetch and one record per uncaught error and per unhandled rejection. A boundary-caught error gives exactly one record with `console.error` still called. A component-thrown `notFound()` gives no record. A fetch span's trace ID matches the backend server span received by the backend receiver. Records carry structured attributes and exception attributes. A failing receiver (503) leaves the application and console working. No span exists for export requests. No form value appears in any export. | FE-39, FE-41–FE-43, FE-46, FE-50, FE-51, FE-54 |
| `/runtime-config.js` contains only the two endpoints and the service name. A packaged check confirms an `.env` change is picked up after `docker compose up -d` without rebuilding. | FE-44, FE-52 |
| Review: README sections, the feature's integration points (D0-06), and no frontend metrics packages | BE-32, BE-36, BE-38, BE-42, BE-44, BE-45, FE-45, FE-47–FE-49, FE-53, FE-55, FE-56 |

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |
| BE-26 | Telemetry | Shared | SDK and instrumentation | Use the native OpenTelemetry Python SDK for backend traces and metrics, with instrumentation for FastAPI and SQLAlchemy. | [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/) · [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) · [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) |
| BE-27 | Telemetry | Shared | Trace propagation | Use OpenTelemetry’s documented instrumentation and trace-context propagation for FastAPI, SQLAlchemy and outbound `httpx2` calls. | [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) · [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) · [HTTPX2 instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/httpx/httpx.html) |
| BE-28 | Telemetry | Shared | Log correlation | Correlate structured container logs and OTLP logs with the active trace and span, using OpenTelemetry’s standard field conventions for each output. Retain structlog’s structured formatting when enabling trace-context injection into standard-library log records. | [Logging trace-context injection](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html#enable-trace-context-injection) · [Container log field conventions](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/) · [structlog standard-library integration](https://www.structlog.org/en/stable/standard-library.html) |
| BE-29 | Telemetry | Shared | Correlation verification | Verify correlation and isolation between concurrent requests across the generated application’s synchronous and asynchronous execution paths. | [structlog context boundaries](https://www.structlog.org/en/stable/contextvars.html) · [Logging trace-context injection](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html#enable-trace-context-injection) · [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) |
| BE-30 | Telemetry | Traces | Export | Include working OTLP trace export in every generated application. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) |
| BE-31 | Telemetry | Traces | Destination configuration | The operator configures the destination and any authentication; without a destination, the application starts normally without attempting trace export. Permit delivery to an operator-owned collector or compatible monitoring backend; do not bundle a collector. | [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) · [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) |
| BE-32 | Telemetry | Traces | README configuration | In the application README, describe destination and authentication configuration, applying changes with `docker compose up -d`, and verifying receipt of a request trace. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) |
| BE-33 | Telemetry | Traces | Delivery verification | Verify configured delivery and startup without a destination. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) |
| BE-34 | Telemetry | Metrics | Delivery methods | Support both OTLP metrics export and Prometheus scraping from the same OpenTelemetry instruments in every generated application. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-35 | Telemetry | Metrics | Delivery configuration | Configure each delivery method independently; neither is active without operator configuration. Provide a metrics endpoint when scraping is enabled. | [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) · [FastAPI integration](https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/) |
| BE-36 | Telemetry | Metrics | README configuration | In the application README, describe OTLP destination/authentication configuration and Prometheus scraping configuration, required network access, applying changes and verifying receipt. Explain avoiding duplicate ingestion when both delivery methods are enabled. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) · [FastAPI integration](https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/) |
| BE-37 | Telemetry | Metrics | Delivery verification | Verify each delivery path and operation with neither configured. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-38 | Telemetry | Metrics | Process constraint | The Python OpenTelemetry Prometheus exporter does not support multiprocessing: retain the single-process Uvicorn server and identify this exporter constraint alongside its configuration. | [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-40 | Telemetry | Logs | Export configuration | Retain structured container output and include configurable OTLP log export in every generated application. Direct log export remains inactive until the operator configures log delivery. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-41 | Telemetry | Logs | Export coverage | Cover application, Uvicorn and standard-library logs; preserve structured fields and exception details, and avoid duplicate export through overlapping handlers. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) |
| BE-42 | Telemetry | Logs | README operation | In the application README, describe `docker compose logs`, OTLP destination/authentication configuration, applying changes and verifying receipt. Explain avoiding duplicate ingestion from simultaneous container collection and application export. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Python signal status](https://opentelemetry.io/docs/languages/python/) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-43 | Telemetry | Logs | Delivery verification | Verify configured delivery, preservation of structured fields and exceptions, absence of duplicate handler exports, and continued container output with direct export enabled or disabled. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-44 | Telemetry | Logs | Dependency updates | Account for the evolving OpenTelemetry Python logs integration when updating dependencies. | [Python signal status](https://opentelemetry.io/docs/languages/python/) · [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) |
| BE-45 | Telemetry | Shared | SQLAlchemy instrumentation compatibility | The current `opentelemetry-instrumentation-sqlalchemy` release (0.66b2) declares `sqlalchemy >= 1.0.0, < 2.1.0`: with SQLAlchemy 2.1 its `instrument()` logs an error and instruments nothing, and its `instruments` extra would constrain SQLAlchemy below 2.1. Until a release declares support for the selected SQLAlchemy version (merged upstream, not yet released), install it without that extra and call `SQLAlchemyInstrumentor().instrument()` with `skip_dep_check=True`; remove that argument once a release declares support. Install SQLAlchemy’s `asyncio` extra while the instrumentor imports `sqlalchemy.ext.asyncio`, which from SQLAlchemy 2.1 needs `greenlet`. | [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) · [Instrumentor dependency check](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.66b2/opentelemetry-instrumentation/src/opentelemetry/instrumentation/instrumentor.py) · [SQLAlchemy 2.1 support](https://github.com/open-telemetry/opentelemetry-python-contrib/pull/5120) · [SQLAlchemy asyncio installation](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html#asyncio-platform-installation-notes) |
| BE-46 | Telemetry | Shared | Export failure isolation | Verify each configured OTLP delivery path with an unavailable destination. Export failures must not fail API requests or interrupt structured container logging. | [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |
| BE-47 | Telemetry | Shared | Shutdown bounds | Use bounded export timeouts and bounded shutdown flushing. Verify that application shutdown completes within the documented shutdown budget when the destination is unavailable. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |
| FE-39 | Routing | Navigation | Error reporting | Report caught errors through the Frontend logs integration. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-41 | Telemetry | Shared | Capture defaults | Configure the template’s included frontend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| FE-42 | Telemetry | Logs | Capture and initialization | Use OpenTelemetry’s first-party Browser SDK and browser instrumentations for frontend logs. Preserve normal browser-console output, capture unhandled errors and promise rejections, and report errors caught by React/router boundaries through the logging API, as exactly one exception log record per caught error, keeping its browser-console output; emit no log record for the `notFound()` values that route components throw for TanStack Router’s not-found handling. Initialize instrumentation before the application. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-43 | Telemetry | Logs | Delivery | Use the SDK’s browser-compatible OTLP/HTTP exporter to deliver logs to an operator-configured log destination. Without a log destination, make no log export attempts and retain browser-console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-44 | Telemetry | Logs | Runtime configuration and credentials | Expose only public log-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-45 | Telemetry | Logs | README configuration | In the application README, document receiver reachability, CORS, CSP, applying delivery-configuration changes and verifying receipt. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-46 | Telemetry | Logs | Verification | Verify capture, structured fields and exceptions, trace correlation, absence of duplicate instrumentation, exactly one exported log record carrying each boundary-caught error with its console output retained, no log record for a `notFound()` value a route component throws, configured delivery, operation without a destination and destination-failure behaviour, including continued application operation and console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-47 | Telemetry | Logs | Removal | Keep initialization and boundary integration cohesive and removable. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-48 | Telemetry | Logs | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-49 | Telemetry | Metrics | Scope exclusion | Frontend metrics are deliberately excluded from the template baseline. Do not add frontend metric instrumentation, a metrics SDK or metrics export. This is a settled scope decision, not a pending decision or an implementation gap. |  |
| FE-50 | Telemetry | Traces | Instrumentation and propagation | Use OpenTelemetry’s first-party Browser SDK and browser instrumentations for frontend traces. Initialize instrumentation before the application, instrument application API requests and propagate trace context to the backend. Exclude telemetry export requests from request instrumentation to prevent recursive telemetry. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-51 | Telemetry | Traces | Delivery | Use the SDK’s browser-compatible OTLP/HTTP exporter to deliver traces to an operator-configured trace destination independently of log delivery. Without a trace destination, make no trace export attempts. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-52 | Telemetry | Traces | Runtime configuration and credentials | Expose only public trace-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-53 | Telemetry | Traces | README configuration | In the application README, document receiver reachability, CORS, CSP, applying delivery-configuration changes and verifying receipt. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-54 | Telemetry | Traces | Verification | Verify browser/backend trace correlation, absence of duplicate instrumentation, configured delivery, operation without a destination and destination-failure behaviour, including continued application operation and browser-console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-55 | Telemetry | Traces | Removal | Keep initialization and integration cohesive and removable. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-56 | Telemetry | Traces | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |

## 9. Evidence

Checked 2026-11-26.

- **E5-01** SDK exporter selection (https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/).
  - The table lists "OTEL_TRACES_EXPORTER | Trace exporter to be used | `otlp`", and the same for `OTEL_METRICS_EXPORTER` and `OTEL_LOGS_EXPORTER`.
  - For metrics, valid values include `"prometheus"`, and for every signal `"none"`: "No automatically configured exporter for …".
  - "The implementation MAY accept a comma-separated list to enable setting multiple exporters."
  - "Enum values SHOULD be interpreted in a case-insensitive manner."
  - For unknown values, "the implementation MUST generate a warning and gracefully ignore the setting."
- **E5-02** OTLP exporter configuration (https://opentelemetry.io/docs/specs/otel/protocol/exporter/).
  - Endpoint: "Default: `http://localhost:4318`", set by `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_{TRACES,METRICS,LOGS}_ENDPOINT`. "For the per-signal variables … the URL MUST be used as-is without any modification."
  - Headers: `OTEL_EXPORTER_OTLP_HEADERS`, in "a format matching to the W3C Baggage i.e., `key1=value1,key2=value2`".
  - Timeout: "Maximum time the OTLP exporter will wait for each batch export … Default: 10s".
  - Protocol: "Default: `http/protobuf`".
- **E5-03** React root error options (https://react.dev/reference/react-dom/client/createRoot).
  - "`onCaughtError`: Callback called when React catches an error in an Error Boundary. Called with the `error` caught by the Error Boundary, and an `errorInfo` object containing the `componentStack`."
  - "`onUncaughtError`: Callback called when an error is thrown and not caught by an Error Boundary."
  - "By default, React will log all errors to the console. To implement your own error reporting, you can provide the optional error handler root options".
- **E5-04** `isNotFound` (https://tanstack.com/router/latest/docs/framework/react/api/router/isNotFoundFunction; `packages/react-router/src/index.tsx` re-exports it from `@tanstack/router-core`).
  - "The `isNotFound` function can be used to determine if an object is a `NotFoundError` object."
  - Source: `export function isNotFound(obj: any): obj is NotFoundError { return obj?.isNotFound === true`.
- **E5-05** Script order (MDN `<script>`, mdn/content commit 696a043).
  - "Scripts without `async`, `defer` or `type="module"` attributes … are fetched and executed immediately before the browser continues to parse the page."
  - "The `defer` attribute has no effect on module scripts — they defer by default."
- **E5-06** OpenTelemetry Browser (github.com/open-telemetry/opentelemetry-browser, `browser-sdk-v0.9.1` and `browser-instrumentation-v0.12.1`).
  - The packages are `@opentelemetry/browser-sdk` and `@opentelemetry/browser-instrumentation`, which has `/experimental/fetch`, `/experimental/errors` and `/experimental/console`.
  - The errors instrumentation "Emits an `exception` event for every uncaught error (`window.addEventListener('error', ...)`) and unhandled promise rejection (`window.addEventListener('unhandledrejection', ...)`)."
  - SDK README: "Default is no OTLP exporter; use `processors` or set this object." The SDK's source contradicts this for `startBrowserSdk`, which defaults a signal without an endpoint to `http://localhost:4318` (E5-18).
  - `VERSIONING.md`: "All packages in this repository are pre-1.0 … any minor release may include breaking changes".

E5-07, E5-08, E5-09, E5-11, E5-14 and E5-18 are the SP5 plan's entries, checked on 2026-11-27 with `opentelemetry-sdk` and the OTLP exporters 1.45.2, the `0.66b2` instrumentations, `prometheus-client` 0.26.0 and `@opentelemetry/browser-sdk` 0.9.1. They are carried here because the amended decisions and the umbrella's D0-07 and D0-08 cite them.

- **E5-07** The Python OTLP/HTTP exporters.
  - `opentelemetry/exporter/otlp/proto/http/trace_exporter/__init__.py`: `__init__(self, endpoint: str | None = None, …, headers: Mapping[str, str] | None = None, timeout: float | None = None, …)`; `self._endpoint = endpoint or _resolve_endpoint(OTEL_EXPORTER_OTLP_TRACES_ENDPOINT, DEFAULT_TRACES_EXPORT_PATH)`. The metric and log exporters do the same with their own variables.
  - `…/proto/http/_common/__init__.py`: `_resolve_endpoint` returns a per-signal variable as is, else `f"{base_endpoint.removesuffix('/')}/{default_path}"` with `_DEFAULT_ENDPOINT = "http://localhost:4318"`; `_resolve_timeout` reads `os.environ.get(timeout_env_var) or os.environ.get(OTEL_EXPORTER_OTLP_TIMEOUT) or _DEFAULT_TIMEOUT`. Every variable comes from `os.environ`; nothing reads a `.env` file.
- **E5-08** Flushing and shutting down the SDK's providers, and what bounds them.
  - `opentelemetry/sdk/_shared_internal/__init__.py`, `BatchProcessor.force_flush(self, timeout_millis=None)`: "# TODO: Fix force flush so the timeout is used https://github.com/open-telemetry/opentelemetry-python/issues/4568.", followed by a blocking `self._export(BatchExportStrategy.EXPORT_ALL)` under `self._export_lock`. `BatchProcessor.shutdown(timeout_millis=30000)` sets `_shutdown = True`, wakes the worker and joins it for at most the timeout; the worker's last act is `self._export(BatchExportStrategy.EXPORT_ALL)`.
  - `BatchSpanProcessor.shutdown(self)` calls `self._batch_processor.shutdown()` with no timeout; `TracerProvider.shutdown(self) -> None` and `LoggerProvider.shutdown(self) -> None` take none; `MeterProvider.shutdown(self, timeout_millis: float = 30_000)` takes one.
  - **Probe,** a Uvicorn subprocess exporting all three signals to a socket that listens and never accepts, with a 30 s exporter timeout: with `force_flush` then `shutdown` on daemon threads joined against a 5 s deadline, the lifespan took 5.01 s but the process exited after 54.62 s; with `shutdown` alone the lifespan took 5.00 s and the process exited after 5.28 s. With a healthy receiver, `shutdown` alone delivered the spans, logs and metrics produced before it.
- **E5-09** Instrumentors are process-wide.
  - `opentelemetry/instrumentation/instrumentor.py`: `def __new__(cls, *args, **kwargs): if cls._instance is None: cls._instance = object.__new__(cls)`; `instrument()` begins `if self._is_instrumented_by_opentelemetry: _LOG.warning("Attempting to instrument while already instrumented"); return None`.
  - `opentelemetry/instrumentation/sqlalchemy/__init__.py`: `_instrument` wraps `sqlalchemy.create_engine`, `sqlalchemy.engine.create_engine`, `sqlalchemy.engine.create.create_engine`, `Engine.connect` and `sqlalchemy.ext.asyncio.create_async_engine` with this call's tracer; `_uninstrument` unwraps them.
  - **Probe:** with SQLAlchemy 2.1.9 and `skip_dep_check=True`, a second `instrument()` for a new engine logged "Attempting to instrument while already instrumented" and returned `None`.
- **E5-11** The logging instrumentation, 0.66b2.
  - `opentelemetry/instrumentation/logging/__init__.py`: "Trace context injection is opt-in. Pass ``inject_trace_context=True`` to add ``otelSpanID``, ``otelTraceID``, ``otelTraceSampled``, and ``otelServiceName`` to every log record without changing the logging format"; `inject_context = set_logging_format or kwargs.get("inject_trace_context", False)`; unless `enable_log_auto_instrumentation` is false (its default comes from `OTEL_PYTHON_LOG_AUTO_INSTRUMENTATION`, `"true"`), it calls `_setup_logging_handler(logger_provider=get_logger_provider(), …)`, which adds a handler for the global provider to the root logger.
- **E5-14** Prometheus.
  - **Docs** (https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/, updated Oct 15, 2026): "add_route serves the metrics at exactly /metrics. Alternatively, the app can be mounted with app.mount("/metrics", metrics_app). A mount is a path prefix, so FastAPI serves the metrics at /metrics/ and redirects requests for /metrics there with a 307 Temporary Redirect." and "Using make_asgi_app() with add_route requires a prometheus_client release newer than 0.26.0. On 0.26.0 and earlier, add_route fails with a TypeError, so use app.mount("/metrics", metrics_app) instead." PyPI's latest `prometheus-client` is 0.26.0 (2026-07-24).
  - **Probe,** a mount plus SP4's frontend router: `/metrics` gave 307 to `/metrics/` for a Prometheus and a browser `Accept`; `/metrics/` gave 200; `add_route` gave 500 with `TypeError … missing 2 required positional arguments: 'receive' and 'send'`.
- **E5-18** The Browser SDK 0.9.1.
  - `dist/startBrowserSdk.js`: `const DEFAULT_OTLP_ENDPOINT = "http://localhost:4318"`; `rootConfig.exportConfig = { url: DEFAULT_OTLP_ENDPOINT, ...rootConfig.exportConfig }`; a signal without `processors` takes `rootConfig.exportConfig`. So `startBrowserSdk` exports to `http://localhost:4318` unless every signal is configured, although its README says of `exportConfig` "Default is no OTLP exporter" (the sentence E5-06 quotes).
  - **Probe:** `startBrowserSdk({ serviceName: 'x', instrumentations: [] })` and one log record sent `["http://localhost:4318/v1/logs"]`.
  - `dist/logs/startLogsSdk.js` and `dist/traces/startTracesSdk.js`: with `exportConfig.url` they add a `BatchLogRecordProcessor` or `BatchSpanProcessor` with the OTLP HTTP exporter for that URL; without one they warn and, with no processor, return an invalid no-op SDK. The SDK README: "The standalone signal SDKs (`startLogsSdk` and `startTracesSdk`) do not take it" (the `instrumentations` option); the instrumentation README: "You can also enable them yourself. Call `enable()` on each one".

## 10. Left to the builder

- **Option names:** the exact option names of the Browser SDK and the fetch instrumentation used for ignoring export URLs and configuring propagation, per their README at the selected version. Tests must prove both behaviours.
- **Export timeouts:** confirm that the selected Python OTLP exporters read the `OTEL_EXPORTER_OTLP_*` variables (E5-02). Tune the 5 s export timeout if the shutdown-bound test needs it.
- **Structlog-to-OTLP mapping:** the exact mapping of structlog keys to OTLP attributes, provided structured fields and exceptions survive (BE-41).
