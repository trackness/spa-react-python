# SP5 — Observability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The application exports traces, metrics and logs to an operator's own OpenTelemetry backend (or serves Prometheus metrics) when, and only when, the standard `OTEL_*` variables say so; every log line carries its trace; authentication parameters never reach logs or telemetry; the browser sends its own logs and traces to a destination configured at run time; and a hung destination can neither fail a request nor push shutdown past its budget.

**Architecture:** A feature package, `backend/app/telemetry/` (D5-01), builds one tracer, meter and logger provider per application with no OpenTelemetry globals, instruments FastAPI and the shared httpx2 client in `create_app`, and brackets the process-wide SQLAlchemy and logging instrumentors with its own lifespan, which is entered first and so exits last (D0-10). Core logging (`app/logging.py`) gains URL redaction (D5-05) and structlog's context-variable processor; `create_app` passes the telemetry package's trace-context processor into its shared chain through `configure_logging`'s `processors` argument, so core logging imports nothing from telemetry (D5-04). The browser reads `GET /runtime-config.js` before the application module runs and starts the Browser SDK's logs and traces signals only for the endpoints it was given (D5-03, D5-06). In-test receivers decode what is exported, in pytest and in Vitest (D5-07).

**Tech Stack:** OpenTelemetry Python SDK, OTLP/HTTP protobuf exporters, Prometheus reader and `prometheus-client`, FastAPI, SQLAlchemy, HTTPX and logging instrumentations, structlog, `opentelemetry-proto` (tests); `@opentelemetry/api`, `@opentelemetry/browser-sdk` and `@opentelemetry/browser-instrumentation`; React 19 root error options, TanStack Router `isNotFound`; pytest, Vitest Browser Mode, Docker Compose; and SP2–SP4's stack (CPython 3.15, uv, FastAPI, Uvicorn, SQLAlchemy 2.1, httpx2, Node.js 26 LTS, pnpm, Vite, Task).

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp5-observability-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs, and the "Interfaces for later sub-projects" sections of the SP1–SP4 plans, before starting; this plan implements what the designs decide and cites their decisions and evidence by ID. Where verification of the selected releases showed that a mechanism the design names cannot deliver the design's outcome, the plan keeps the outcome and says what it does instead; the SP5 design records those decisions.

**Prerequisite:** SP4 (Production image and deployment) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → SP4 → SP5 → … → SP8). This plan starts from SP4's finished state: the image, `compose.yaml`, `task image:build`, `task image:check` (Playwright `packaged`, the Vitest contract run, pytest `packaged`), `task verify:image`, and every SP1–SP3 check, all passing.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP5 owns BE-25, BE-26, BE-27, BE-28, BE-29, BE-30, BE-31, BE-32, BE-33, BE-34, BE-35, BE-36, BE-37, BE-38, BE-40, BE-41, BE-42, BE-43, BE-44, BE-45, BE-46, BE-47, FE-39, FE-41, FE-42, FE-43, FE-44, FE-45, FE-46, FE-47, FE-48, FE-49, FE-50, FE-51, FE-52, FE-53, FE-54, FE-55 and FE-56. It also finishes the telemetry parts that SP4's handoff left outstanding in PC-02 (telemetry destinations become configurable) and PC-03 (telemetry flushing inside the stop budget, Task 9); those units stay SP4's.
- D0-02: SP5 starts from SP4's finished state and keeps every earlier check green: `task test`, `task verify`, `task --dir template check` and `task --dir template image:check` pass at the end of every task.
- D0-11: acceptance runs through the application's own tasks in output the template materializes: `task verify` (setup and check) and `task verify:image` (setup and `image:check`). The handoff lists the checks run, their results, and every verification not yet possible with its consequence (IC-05). D0-11's table assigns SP5 no unit of another sub-project to complete.
- D0-12: each dependency is added with `uv add` or `pnpm add` when its task needs it, as the then-current stable release, verified against that release's documentation, and recorded in `pyproject.toml` plus `uv.lock` or `package.json` plus `pnpm-lock.yaml`. For a pnpm dependency, the then-current stable release is the newest stable release that pnpm's default age gate (`minimumReleaseAge`, 1440 minutes, E3-21) admits, because the gate is the tool's documented default and protects against a compromised fresh release. The only version facts this plan relies on are CPython 3.15, Node.js 26 LTS, TypeScript 7, and BE-45's SQLAlchemy-instrumentation constraint. Versions in the Evidence are observations, not pins.
- D0-13: every ID resolves.

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| IN-01 |  |  |  | These requirements define the reusable template repository [`trackness/spa-react-python`](https://github.com/trackness/spa-react-python) and the React SPA and FastAPI application it generates. The backend, frontend and production container requirements apply to the generated application. The template repository also supplies the initializer and runs its own pull-request checks. |  |
| IC-01 |  |  |  | Support project creation and local development on macOS and Linux. Verify dependency setup, development server startup and shutdown, and project checks on both operating systems. Run each backend and frontend suite once per supported development operating system; do not repeat those suites for production-image architecture smoke tests. Cross-platform verification runs in the project's CI (Continuous integration › Checks); a contributor verifies locally on their own operating system. |  |
| IC-02 |  |  |  | Use the current stable release of every tool, runtime, library, base image, GitHub Action and CI runner, verified when it is selected, and the current recommended configuration and APIs of each. Keep them mutually compatible so new projects start on a supported stack. |  |
| IC-03 |  |  |  | Across the entire project, follow the official conventions for the tools and versions in use, including how they work together. When maintainers document an integration, use that pattern. When they provide no guidance for a combination, prefer established practice demonstrated in maintained projects using the same tools. Depart from an applicable convention only when there is a concrete reason specific to the project. |  |
| IC-04 |  |  |  | Verify technical claims before relying on them. This applies to package and API availability, version compatibility, configuration, integration patterns and runtime behaviour. Neither these requirements nor their reference links constitute verification. Check upstream documentation for the versions actually selected, and exercise behaviour through the required tests. Record resolved versions in the project’s normal dependency files. |  |
| IC-05 |  |  |  | Do not substitute assumptions, recollection, passing unrelated tests or an intention to check later for verification. Do not describe anything as verified unless you performed the relevant check. In the implementation handoff, identify the checks performed and their results, and state any verification you could not complete and its consequence. Do not claim completion while required verification remains outstanding. |  |
| IC-06 |  |  |  | Treat agreed requirements as binding. If verification reveals an error, contradiction or unsupported requirement, report the evidence and proposed correction before deviating. Do not silently omit functionality, weaken checks or introduce a workaround merely to complete the implementation. |  |
| IC-07 |  |  |  | Implement features as cohesive modules with explicit integration points and limited coupling. Apply this across the backend, frontend, development tooling and deployment configuration. A consuming project must be able to remove an unneeded feature by deleting its implementation and tests and adjusting its documented wiring, configuration and dependencies, without rewriting unrelated features. Keep feature-specific settings, routes, UI, tasks and deployment entries easy to identify. Follow each tool’s normal integration patterns; do not introduce a generic plugin framework, custom dependency container or generation-option matrix solely to make features removable. |  |
| CI-14 | Development | Taskfile | Task discovery | Give public tasks descriptions so `task --list` shows a developer or agent what each does. | [Task guide](https://taskfile.dev/docs/guide/) |

Project-wide rules that follow from these:

- **Prerequisites for the implementer:** SP4's (git, Task, uv, pnpm, Docker with Compose 2.24.0 or later, a free port 8000 for `image:check`). Nothing new.
- **Commands:** every command in this plan is one command, run from the repository root. Backend commands use `uv run --directory template/backend …` or `uv add --directory template/backend …`, frontend commands `pnpm --dir template/frontend …`, application tasks `task --dir template …`. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** SP5 adds one sentinel line, `PROJECT_SLUG = "spa-template-app"`, to `backend/app/project.py`. At the longest slug the initializer accepts (64 characters) the line is 81 characters, below Ruff's 88, so `ruff format` never reflows it. Nothing else SP5 writes contains `spa-template` or `SPA Template`; tests import `PROJECT_SLUG`.
- **Telemetry settings come from the process environment only:** `TelemetrySettings` has no `env_file`, because the OpenTelemetry SDK reads every `OTEL_*` variable (TLS, compression, batch delays) from the environment and nowhere else (E5-07); one source keeps the settings and the SDK in agreement. In development the application loads `backend/.env` into its environment at startup, as python-dotenv documents: every entry point passes through SP2's `get_settings()`, which loads `backend/.env` with `load_dotenv(ENV_FILE)` before `TelemetrySettings` is built, and a variable already set in the environment wins. In a deployment Compose supplies the environment from `.env` beside `compose.yaml` through its `env_file` (D4-04, D0-08).
- **Tests:** SP2's rules hold (test modules never import each other or `conftest.py`; shared behaviour is a fixture; `subprocess.run` passes `check=`). SP2's autouse `isolated_environment` additionally removes every `OTEL_*` and `FRONTEND_OTEL_*` variable (Task 2), so a developer's exported telemetry settings never reach a test.
- **Formatting:** code blocks fix content, not layout; run `task --dir template format` before `task --dir template check`.
- **Commits:** each task ends green: `task --dir template check`, `task test`, `task verify` and `task --dir template image:check`.

## Review Focus

Inputs the designs imply that no unit's own check exercises and that are most likely to bite an operator or developer. Each line names the test that pins it.

- **A base endpoint written with a trailing slash** (`OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318/`, a common copy-paste): exports must still reach `/v1/traces`, not `//v1/traces`. Pinned by `test_headers_and_a_base_endpoint_with_a_trailing_slash` (Task 3).
- **A timeout written in milliseconds,** because the OpenTelemetry specification types `OTEL_EXPORTER_OTLP_TIMEOUT` as a timeout while the Python SDK reads it as seconds (E5-07): `10000` becomes almost three hours per export. Shutdown must still finish within the budget. Pinned by `test_shutdown_stays_within_the_budget_when_the_destination_hangs` (Task 6), which sets 30 s, more than the whole budget.
- **A structlog field named like a `LogRecord` attribute,** such as `log.info("owner created", name="Ada")`: the OTLP record must keep the field and must not take `Ada` as its logger name. Pinned by `test_records_are_exported_once_with_fields_and_exceptions` (Task 5).
- **A browser destination URL with credentials in it** (`https://user:token@otel.example.com/v1/logs`): startup must refuse it rather than serve the token to every visitor through `/runtime-config.js`. Pinned by `test_frontend_endpoints_must_be_public_absolute_urls` (Task 2).
- **`LOG_LEVEL=DEBUG` with OTLP logs on:** the exporter's own HTTP calls log through `urllib3` while an export is running; exporting those records would feed the exporter forever. Pinned by `test_records_produced_while_exporting_are_not_exported` (Task 5).

## File structure

Paths are relative to `template/`.

| Path | Responsibility | Task |
|---|---|---|
| `backend/app/logging.py` | Core: `SENSITIVE_QUERY_PARAMETERS`, `redact_query`, `redact_url`, the `uvicorn.access` and `httpx2` filters (D5-05); the context-variable processor and the `processors` parameter that carries the trace-context processor into the shared chain (D5-04) | 1, 5 |
| `backend/app/project.py` | Adds `PROJECT_SLUG` | 2 |
| `backend/app/telemetry/__init__.py`, `settings.py` | `TelemetrySettings` (D5-01) | 2, 7 |
| `backend/app/telemetry/setup.py` | `Telemetry`, `setup_telemetry`, `telemetry_lifespan`, `shutdown_providers`, the span hooks | 3, 4, 5, 7 |
| `backend/app/telemetry/logging.py` | `add_trace_context`, `otlp_record`, `RequestContextMiddleware` (D5-04) | 5 |
| `backend/app/telemetry/routes.py` | `GET /runtime-config.js` (D5-03) | 7 |
| `backend/app/main.py` | The `setup_telemetry` call, the telemetry lifespan entry, and the trace-context processor passed to `configure_logging` | 3, 5 |
| `backend/pyproject.toml`, `backend/uv.lock` | Dependencies | 2 |
| `backend/tests/conftest.py` | Environment isolation and the `otlp_receiver` and `black_hole` fixtures (D5-07) | 2 |
| `backend/tests/test_redaction.py` | Core redaction | 1 |
| `backend/tests/telemetry/conftest.py` | `telemetry_apps`, `upstream` | 3, 5 |
| `backend/tests/telemetry/test_settings.py`, `test_traces.py`, `test_metrics.py`, `test_logs.py`, `test_correlation.py`, `test_failure.py`, `test_runtime_config.py` | The feature's tests | 2–7 |
| `backend/tests/packaged/test_packaged.py` | The packaged telemetry check | 9 |
| `frontend/src/telemetry/init.ts`, `redact.ts`, `report.ts`, `start.ts`, `redact.test.ts`, `telemetry.test.tsx` | Browser telemetry (D5-06) | 8 |
| `frontend/src/test/otlp-receiver.ts` | The Vitest receiver (D5-07) | 8 |
| `frontend/src/main.tsx`, `frontend/src/test/backend.ts`, `frontend/vitest.config.ts`, `frontend/e2e/first-run.spec.ts` | Wiring | 8 |
| `frontend/index.html`, `frontend/vite.config.ts` | The runtime configuration script and its proxy entry | 7 |
| `frontend/package.json`, `frontend/pnpm-lock.yaml` | Browser packages | 8 |
| `README.md`, `AGENTS.md.tmpl` | `## Telemetry` sections (D5-08) | 10 |

---

### Task 1: Redact sensitive URL parameters in logs (core)

**Decisions:** D5-05 (one parameter list and `redact_query` in core logging; a standard-library filter on `uvicorn.access` installed by `configure_logging()`, ahead of every handler), D2-06 (one pipeline; module-level filter functions added once, as SP2's `uvicorn.error` filter is, E2-15), D2-03 (verification through the real launcher), D2-08 (the shared client logs each request's URL).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |

**Files:**

- Create: `template/backend/tests/test_redaction.py`
- Modify: `template/backend/app/logging.py`

**Interfaces:**

- Consumes: `configure_logging(level, stream=None)` (SP2), the `launcher` and `logs` fixtures (SP2).
- Produces:
  - `app.logging.SENSITIVE_QUERY_PARAMETERS: frozenset[str] = frozenset({"code", "state", "session_state", "id_token", "access_token", "refresh_token", "client_secret"})`. The frontend keeps the same seven names (Task 8); SP7 adds any new one to both.
  - `app.logging.redact_query(query: str) -> str`: splits on `&`; a part `key=value` whose key, decoded with `urllib.parse.unquote_plus`, is in the set becomes `key=REDACTED`, the key kept exactly as sent; every other part, and the order, is unchanged.
  - `app.logging.redact_url(url: str) -> str`: applies `redact_query` to whatever follows the first `?`; a URL without `?` is returned unchanged.
  - `configure_logging` adds two module-level filter functions, each once (`Logger.addFilter` skips one already present): on `uvicorn.access` it replaces `record.args[2]` (Uvicorn's path with query, E5-23) with `redact_url(str(...))`; on `httpx2` it does the same to `record.args[1]` (the request URL the shared client logs at INFO, E5-23). Both return `True`. A logger-level filter runs in `Logger.handle` before any handler (E5-12), so stdout and OTLP see the same redacted line.

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/test_redaction.py`

```python
import httpx2
import pytest

from app.logging import redact_query, redact_url


@pytest.mark.parametrize(("query", "redacted"), [
    ("code=abc&state=xyz", "code=REDACTED&state=REDACTED"),
    ("next=%2Fowners&code=abc", "next=%2Fowners&code=REDACTED"),
    ("session_state=s&id_token=i&access_token=a&refresh_token=r&client_secret=c",
     "session_state=REDACTED&id_token=REDACTED&access_token=REDACTED&refresh_token=REDACTED&client_secret=REDACTED"),
    ("co%64e=abc", "co%64e=REDACTED"),
    ("code", "code"),
    ("codes=1&mode=dark", "codes=1&mode=dark"),
    ("", ""),
])
def test_redact_query(query, redacted):
    assert redact_query(query) == redacted


def test_redact_url_keeps_the_path_and_the_order():
    assert redact_url("/auth/callback?state=s&code=c&next=/") == "/auth/callback?state=REDACTED&code=REDACTED&next=/"
    assert redact_url("https://idp.test/token") == "https://idp.test/token"


def test_the_access_log_through_the_launcher_redacts_code_and_state(launcher):
    launched = launcher()
    httpx2.get(f"{launched.url}/healthz?code=SENTINEL-CODE&state=SENTINEL-STATE&keep=1")
    records = launched.stop()
    (access,) = [record for record in records if record["logger"] == "uvicorn.access" and "keep=1" in record["event"]]
    assert "/healthz?code=REDACTED&state=REDACTED&keep=1" in access["event"]
    assert "SENTINEL" not in launched.log.read_text(encoding="utf-8")


def test_the_outbound_request_log_line_is_redacted(logs):
    with httpx2.Client(transport=httpx2.MockTransport(lambda request: httpx2.Response(200))) as client:
        client.get("https://idp.test/token?code=SENTINEL-CODE&keep=1")
    (line,) = [record for record in logs() if record["logger"] == "httpx2"]
    assert "https://idp.test/token?code=REDACTED&keep=1" in line["event"]
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/test_redaction.py -v`

Expected: collection fails with `ImportError: cannot import name 'redact_query' from 'app.logging'`.

- [ ] **Step 3: Implement the constant, the two functions and the two filters in `app/logging.py`**

Exactly as the Interfaces block gives them; `configure_logging` installs the filters every time it runs.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/test_redaction.py -v`

Expected: all pass.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, SP2's logging and launcher tests included.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/logging.py template/backend/tests/test_redaction.py
```

```bash
git commit -m "feat(logging): redact sensitive URL parameters in access and outbound request logs"
```

---

### Task 2: Telemetry settings, dependencies and the in-test receivers

**Decisions:** D5-01 (the activation table and parsing rules, the 5 s export timeout unless a timeout variable is given, `service.name` from the sentinel slug unless `OTEL_SERVICE_NAME` is set), D5-07 (the backend receiver decodes OTLP/HTTP protobuf with `opentelemetry-proto`, a dev dependency; a black-hole destination accepts connections and never answers), D5-03 (the two `FRONTEND_OTEL_*` settings are validated absolute URLs without credentials), D0-08 (a feature settings class of its own; exporter settings are the standard `OTEL_*` variables), D0-04 (the slug sentinel), D0-06 (dependency and fixture lines), D0-12 (dependency selection).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-31 | Telemetry | Traces | Destination configuration | The operator configures the destination and any authentication; without a destination, the application starts normally without attempting trace export. Permit delivery to an operator-owned collector or compatible monitoring backend; do not bundle a collector. | [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) · [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) |
| BE-45 | Telemetry | Shared | SQLAlchemy instrumentation compatibility | The current `opentelemetry-instrumentation-sqlalchemy` release (0.66b2) declares `sqlalchemy >= 1.0.0, < 2.1.0`: with SQLAlchemy 2.1 its `instrument()` logs an error and instruments nothing, and its `instruments` extra would constrain SQLAlchemy below 2.1. Until a release declares support for the selected SQLAlchemy version (merged upstream, not yet released), install it without that extra and call `SQLAlchemyInstrumentor().instrument()` with `skip_dep_check=True`; remove that argument once a release declares support. Install SQLAlchemy’s `asyncio` extra while the instrumentor imports `sqlalchemy.ext.asyncio`, which from SQLAlchemy 2.1 needs `greenlet`. | [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) · [Instrumentor dependency check](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.66b2/opentelemetry-instrumentation/src/opentelemetry/instrumentation/instrumentor.py) · [SQLAlchemy 2.1 support](https://github.com/open-telemetry/opentelemetry-python-contrib/pull/5120) · [SQLAlchemy asyncio installation](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html#asyncio-platform-installation-notes) |
| BE-47 | Telemetry | Shared | Shutdown bounds | Use bounded export timeouts and bounded shutdown flushing. Verify that application shutdown completes within the documented shutdown budget when the destination is unavailable. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |

**Files:**

- Create: `template/backend/app/telemetry/__init__.py` (empty), `template/backend/app/telemetry/settings.py`, `template/backend/tests/telemetry/test_settings.py`
- Modify: `template/backend/app/project.py`, `template/backend/pyproject.toml`, `template/backend/uv.lock`, `template/backend/tests/conftest.py`

**Interfaces:**

- Consumes: SP2's `isolated_environment` fixture and its `Settings`-derived variable list.
- Produces:
  - `app.project.PROJECT_SLUG = "spa-template-app"`, on its own line after `PROJECT_NAME`.
  - `app.telemetry.settings.Signal = Literal["traces", "metrics", "logs"]`.
  - `app.telemetry.settings.TelemetrySettings(BaseSettings)` with `model_config = SettingsConfigDict(env_ignore_empty=True)` and no `env_file`. `env_ignore_empty=True` is the OpenTelemetry rule that an empty variable means unset (E5-15). Its fields, each with its `validation_alias`, are in the table below.
  - `TelemetrySettings.exporters(signal: Signal) -> frozenset[str]`: the variable's value lower-cased, split on `,`, stripped, empties dropped. A list containing `none` gives the empty set. Known values are `otlp` for every signal and `prometheus` for metrics; any other value is dropped after `logger.warning("unknown OpenTelemetry exporter ignored", variable=<variable name>, value=<value>)`, where `logger = structlog.get_logger(__name__)` is module-level. The three sets are computed once, in `model_post_init`, so each unknown value is warned about once per settings object.
  - `TelemetrySettings.otlp_active(signal: Signal) -> bool`: `"otlp"` is among the signal's exporters and its per-signal endpoint or the base endpoint is set. The specification's default endpoint is never used to activate anything (D5-01, E5-02).
  - `TelemetrySettings.prometheus_active` (property) `-> bool`: `"prometheus"` is among the metrics exporters.
  - `TelemetrySettings.otlp_timeout(signal: Signal) -> float`: the per-signal timeout, else the general one, else `5.0`.
  - Dependencies: runtime `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`, `opentelemetry-exporter-prometheus`, `prometheus-client`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-instrumentation-sqlalchemy` (no extra), `opentelemetry-instrumentation-httpx` (no extra; it instruments httpx2 through `HTTPX2ClientInstrumentor`, E5-10), `opentelemetry-instrumentation-logging`, and the `asyncio` extra on SP2's own `sqlalchemy` requirement (BE-45, E5-17); dev `opentelemetry-proto`.
  - In `tests/conftest.py`, inside `isolated_environment`, two lines that delete every environment variable whose name starts with `OTEL_` or `FRONTEND_OTEL_`.
  - In `tests/conftest.py`, a block holding the dataclass `OtlpRequest` (`path: str`, `headers: dict[str, str]` with lower-cased names, `message`: the decoded protobuf request), the class `OtlpReceiver`, and the fixtures `otlp_receiver` and `black_hole`, as the next items describe.
  - `OtlpReceiver`: a `http.server.ThreadingHTTPServer` on `127.0.0.1:0` with daemon threads, serving on a daemon thread. `POST /v1/traces`, `/v1/metrics` and `/v1/logs` are decoded with `ExportTraceServiceRequest`, `ExportMetricsServiceRequest` and `ExportLogsServiceRequest` from `opentelemetry.proto.collector.*.v1.*_service_pb2` (`FromString`), recorded, and answered `200` with `Content-Type: application/x-protobuf` and an empty body; `log_message` is silenced. Members: `url` (`http://127.0.0.1:<port>`), `requests: list[OtlpRequest]`, `env(*signals: Literal["traces", "metrics", "logs"]) -> dict[str, str]` (each signal's per-signal endpoint variable set to `<url>/v1/<signal>`), `paths() -> set[str]`, `spans()` (every `Span` message), `log_records() -> list[tuple[str, LogRecord]]` (instrumentation scope name, record), `metric_names() -> set[str]`, and the static `attributes(key_values) -> dict[str, object]`, which reads each `AnyValue` through `WhichOneof("value")`.
  - `otlp_receiver` yields a started `OtlpReceiver` and shuts it down afterwards. `black_hole` yields the base URL of a socket bound to `127.0.0.1:0` that calls `listen(64)` and never `accept()`s, so a client connects and then waits for an answer that never comes (E5-08); the socket is closed afterwards.
  - Placement: the root `backend/tests/conftest.py` (D5-07), because SP7's tests in `backend/tests/auth/` need these two fixtures too and SP2's rules share test behaviour only through fixtures.

| Field | Variable | Type and default |
|---|---|---|
| `traces_exporter`, `metrics_exporter`, `logs_exporter` | `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER` | `str = "otlp"` |
| `endpoint` | `OTEL_EXPORTER_OTLP_ENDPOINT` | `str \| None = None` |
| `traces_endpoint`, `metrics_endpoint`, `logs_endpoint` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | `str \| None = None` |
| `timeout` | `OTEL_EXPORTER_OTLP_TIMEOUT` | `float \| None = None` (seconds, as the Python SDK reads it, E5-07) |
| `traces_timeout`, `metrics_timeout`, `logs_timeout` | `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`, `OTEL_EXPORTER_OTLP_METRICS_TIMEOUT`, `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT` | `float \| None = None` |
| `service_name` | `OTEL_SERVICE_NAME` | `str = PROJECT_SLUG` |
| `frontend_logs_endpoint`, `frontend_traces_endpoint` | `FRONTEND_OTEL_LOGS_ENDPOINT`, `FRONTEND_OTEL_TRACES_ENDPOINT` | `AnyHttpUrl \| None = None`, with a `field_validator` that raises `ValueError("must not carry credentials")` when the URL has a username or password |

- [ ] **Step 1: Add the dependencies**

Run: `uv add --directory template/backend opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp-proto-http opentelemetry-exporter-prometheus prometheus-client opentelemetry-instrumentation-fastapi opentelemetry-instrumentation-sqlalchemy opentelemetry-instrumentation-httpx opentelemetry-instrumentation-logging "sqlalchemy[asyncio]"`

Run: `uv add --directory template/backend --dev opentelemetry-proto`

Run: `uv tree --directory template/backend --no-dev --depth 1`

Expected: `sqlalchemy` is a 2.1 release with the `asyncio` extra, the OpenTelemetry packages are listed without extras, and no `httpx` package appears, only SP2's `httpx2` (E5-09, E5-10). `greenlet` arrives through the `asyncio` extra (E5-17).

- [ ] **Step 2: Write the failing tests** in `template/backend/tests/telemetry/test_settings.py`

```python
import pytest
import structlog
from pydantic import ValidationError

from app.project import PROJECT_SLUG
from app.telemetry.settings import TelemetrySettings

SIGNALS = ("traces", "metrics", "logs")


def active(settings: TelemetrySettings) -> set[str]:
    return {signal for signal in SIGNALS if settings.otlp_active(signal)}


def test_nothing_is_active_without_configuration():
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active, settings.service_name) == (set(), False, PROJECT_SLUG)


def test_otlp_needs_an_explicit_endpoint(monkeypatch):
    for signal in SIGNALS:
        monkeypatch.setenv(f"OTEL_{signal.upper()}_EXPORTER", "otlp")
    assert active(TelemetrySettings()) == set()


@pytest.mark.parametrize(("variable", "signals"), [
    ("OTEL_EXPORTER_OTLP_ENDPOINT", {"traces", "metrics", "logs"}),
    ("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", {"traces"}),
    ("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT", {"metrics"}),
    ("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", {"logs"}),
])
def test_an_endpoint_activates_its_signals(monkeypatch, variable, signals):
    monkeypatch.setenv(variable, "http://collector.test:4318")
    assert active(TelemetrySettings()) == signals


def test_lists_are_case_insensitive_none_disables_and_empty_means_unset(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.test:4318")
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "NONE")
    monkeypatch.setenv("OTEL_METRICS_EXPORTER", " Prometheus , OTLP ")
    monkeypatch.setenv("OTEL_LOGS_EXPORTER", "")
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active) == ({"metrics", "logs"}, True)


def test_prometheus_needs_no_endpoint(monkeypatch):
    monkeypatch.setenv("OTEL_METRICS_EXPORTER", "prometheus")
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active) == (set(), True)


def test_unknown_exporters_are_ignored_with_one_warning(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.test:4318")
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "zipkin,otlp")
    monkeypatch.setenv("OTEL_LOGS_EXPORTER", "prometheus")
    with structlog.testing.capture_logs() as captured:
        settings = TelemetrySettings()
        assert active(settings) == {"traces", "metrics"}
    assert [(entry["variable"], entry["value"]) for entry in captured if entry["event"] == "unknown OpenTelemetry exporter ignored"] == [
        ("OTEL_TRACES_EXPORTER", "zipkin"),
        ("OTEL_LOGS_EXPORTER", "prometheus"),
    ]


def test_export_timeouts_default_to_five_seconds(monkeypatch):
    assert TelemetrySettings().otlp_timeout("traces") == 5.0
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TIMEOUT", "8")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_LOGS_TIMEOUT", "2.5")
    settings = TelemetrySettings()
    assert (settings.otlp_timeout("traces"), settings.otlp_timeout("logs")) == (8.0, 2.5)


def test_service_name_follows_otel_service_name(monkeypatch):
    monkeypatch.setenv("OTEL_SERVICE_NAME", "shop")
    assert TelemetrySettings().service_name == "shop"


@pytest.mark.parametrize("url", [
    "https://user:token@otel.example.test/v1/logs",
    "/v1/logs",
    "ftp://otel.example.test/v1/logs",
], ids=["credentials", "relative", "scheme"])
def test_frontend_endpoints_must_be_public_absolute_urls(monkeypatch, url):
    monkeypatch.setenv("FRONTEND_OTEL_LOGS_ENDPOINT", url)
    with pytest.raises(ValidationError, match="FRONTEND_OTEL_LOGS_ENDPOINT"):
        TelemetrySettings()
```

- [ ] **Step 3: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/telemetry/test_settings.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.telemetry'`.

- [ ] **Step 4: Implement `PROJECT_SLUG`, `TelemetrySettings`, the isolation lines and the receiver fixtures**

Exactly as the Interfaces block gives them. The fixtures have no test of their own; Tasks 3–6 exercise them.

- [ ] **Step 5: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/telemetry/test_settings.py -v`

Expected: all pass.

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. `ruff format --check` leaves `app/project.py` unchanged.

Run: `task test`

Expected: all pass, `2 deselected`; the initializer substitutes `PROJECT_SLUG`'s sentinel and finds no other.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass; the image now installs the new runtime packages.

- [ ] **Step 7: Commit**

```bash
git add template/backend/pyproject.toml template/backend/uv.lock template/backend/app/project.py template/backend/app/telemetry template/backend/tests/conftest.py template/backend/tests/telemetry/test_settings.py
```

```bash
git commit -m "feat(telemetry): add telemetry settings, dependencies and the in-test OTLP receivers"
```

---

### Task 3: Traces, the telemetry lifespan and span redaction

**Decisions:** D5-01 (per-application providers and no globals; a `BatchSpanProcessor` when traces are active; FastAPI, SQLAlchemy and per-client httpx2 instrumentation; default W3C propagation; the lifespan entered first and exited last, instrumenting the process-wide SQLAlchemy and logging instrumentors on entry; on exit it undoes the instrumentation, then shuts down each provider, which flushes it, on its own thread, and waits for them only until the telemetry reserve ends), D5-05 (the server and client hooks redact URL attributes; body, form and header capture stay at their off defaults), D0-10 (`shutdown_deadline`, `work_deadline` and the 5 s reserve), D0-06 (the `create_app` and lifespan lines), D2-01 (`setup_telemetry` runs once the engine and the outbound client exist and before any router is included), D2-08 (the shared client is instrumented before the application starts).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |
| BE-26 | Telemetry | Shared | SDK and instrumentation | Use the native OpenTelemetry Python SDK for backend traces and metrics, with instrumentation for FastAPI and SQLAlchemy. | [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/) · [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) · [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) |
| BE-27 | Telemetry | Shared | Trace propagation | Use OpenTelemetry’s documented instrumentation and trace-context propagation for FastAPI, SQLAlchemy and outbound `httpx2` calls. | [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) · [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) · [HTTPX2 instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/httpx/httpx.html) |
| BE-30 | Telemetry | Traces | Export | Include working OTLP trace export in every generated application. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) |
| BE-31 | Telemetry | Traces | Destination configuration | The operator configures the destination and any authentication; without a destination, the application starts normally without attempting trace export. Permit delivery to an operator-owned collector or compatible monitoring backend; do not bundle a collector. | [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) · [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) |
| BE-33 | Telemetry | Traces | Delivery verification | Verify configured delivery and startup without a destination. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) |
| BE-45 | Telemetry | Shared | SQLAlchemy instrumentation compatibility | The current `opentelemetry-instrumentation-sqlalchemy` release (0.66b2) declares `sqlalchemy >= 1.0.0, < 2.1.0`: with SQLAlchemy 2.1 its `instrument()` logs an error and instruments nothing, and its `instruments` extra would constrain SQLAlchemy below 2.1. Until a release declares support for the selected SQLAlchemy version (merged upstream, not yet released), install it without that extra and call `SQLAlchemyInstrumentor().instrument()` with `skip_dep_check=True`; remove that argument once a release declares support. Install SQLAlchemy’s `asyncio` extra while the instrumentor imports `sqlalchemy.ext.asyncio`, which from SQLAlchemy 2.1 needs `greenlet`. | [SQLAlchemy instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlalchemy/sqlalchemy.html) · [Instrumentor dependency check](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.66b2/opentelemetry-instrumentation/src/opentelemetry/instrumentation/instrumentor.py) · [SQLAlchemy 2.1 support](https://github.com/open-telemetry/opentelemetry-python-contrib/pull/5120) · [SQLAlchemy asyncio installation](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html#asyncio-platform-installation-notes) |
| BE-47 | Telemetry | Shared | Shutdown bounds | Use bounded export timeouts and bounded shutdown flushing. Verify that application shutdown completes within the documented shutdown budget when the destination is unavailable. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |

**Files:**

- Create: `template/backend/app/telemetry/setup.py`, `template/backend/tests/telemetry/conftest.py`, `template/backend/tests/telemetry/test_traces.py`
- Modify: `template/backend/app/main.py`

**Interfaces:**

- Consumes: `TelemetrySettings`, `otlp_receiver`, `black_hole` (Task 2); `redact_query`, `redact_url` (Task 1); `create_app`, `lifespan`, `app.state.engine`, `app.state.http_client`, `app.state.shutdown_deadline`, `app.state.work_deadline` and the `settings`, `app`, `client` and `launcher` fixtures (SP2).
- Produces:
  - `app.telemetry.setup.Telemetry`, a dataclass: `settings: TelemetrySettings`, `tracer_provider: TracerProvider`, `meter_provider: MeterProvider`, `logger_provider: LoggerProvider`, `engine: Engine`, `http_client: httpx2.AsyncClient`, `exporting: frozenset[str]` (which of `"traces"`, `"metrics"`, `"prometheus"` and `"logs"` are on), `log_handler: logging.Handler | None = None`.
  - `app.telemetry.setup.setup_telemetry(app: FastAPI, settings: TelemetrySettings, engine: Engine, http_client: httpx2.AsyncClient) -> None`, in this order:
    1. `resource = Resource.create({"service.name": settings.service_name})`. An explicit `service.name` outranks `OTEL_SERVICE_NAME` inside `Resource.create`, so the settings resolve the variable first (E5-15).
    2. `TracerProvider(resource=resource, shutdown_on_exit=False)`, plus `BatchSpanProcessor(OTLPSpanExporter(timeout=settings.otlp_timeout("traces")))` when `settings.otlp_active("traces")`. The exporter resolves its endpoint and headers from the same variables the settings checked: a per-signal endpoint is used as is, a base endpoint gets `/v1/traces` appended (E5-07).
    3. `MeterProvider(resource=resource, metric_readers=[], shutdown_on_exit=False)` and `LoggerProvider(resource=resource, shutdown_on_exit=False)`; Tasks 4 and 5 add their readers and processor. `shutdown_on_exit=False` because the lifespan owns a bounded shutdown; the SDK's `atexit` shutdown would wait 30 s per processor (E5-08).
    4. `FastAPIInstrumentor.instrument_app(app, tracer_provider=…, meter_provider=…, server_request_hook=server_request_hook)`. It must run before the application starts, because it patches `build_middleware_stack` (E5-10).
    5. `HTTPX2ClientInstrumentor.instrument_client(http_client, tracer_provider=…, meter_provider=…, request_hook=client_request_hook)`.
    6. `app.state.telemetry = Telemetry(...)`.
  - `app.telemetry.setup.redact_span_urls(span: trace.Span) -> None`: for a `ReadableSpan` with attributes, rewrites `http.url`, `url.full` and `http.target` with `redact_url` and `url.query` with `redact_query`, whichever are present. The default (old) HTTP conventions put the query in `http.url`; `OTEL_SEMCONV_STABILITY_OPT_IN=http` puts it in `url.query` and `url.full` (E5-10).
  - `app.telemetry.setup.server_request_hook(span: trace.Span, scope: dict[str, Any]) -> None` and `async def client_request_hook(span: trace.Span, request: RequestInfo) -> None`, both calling `redact_span_urls`. The client hook must be a coroutine function: for an `AsyncClient` the instrumentation calls only coroutine hooks (E5-10).
  - `app.telemetry.setup.shutdown_providers(providers: Sequence[TracerProvider | MeterProvider | LoggerProvider], deadline: float) -> None` (Step 3 gives it).
  - `app.telemetry.setup.telemetry_lifespan(app: FastAPI) -> Generator[None]`, a `contextlib.contextmanager` (`ty` rejects `Iterator` there, E5-22). Entry: `SQLAlchemyInstrumentor().instrument(engine=telemetry.engine, tracer_provider=…, meter_provider=…, skip_dep_check=True)`, with a one-line comment that `skip_dep_check` goes once a release declares support for SQLAlchemy 2.1 (BE-45). Exit, in a `finally`: `SQLAlchemyInstrumentor().uninstrument()`, `HTTPX2ClientInstrumentor.uninstrument_client(telemetry.http_client)` (the client it instrumented, not `app.state.http_client`, which a test may have replaced), `FastAPIInstrumentor.uninstrument_app(app)`; then `deadline = min(app.state.shutdown_deadline, time.monotonic() + app.state.shutdown_deadline - app.state.work_deadline)` and `shutdown_providers([tracer, meter, logger providers], deadline)`.
  - Why SQLAlchemy is instrumented in the lifespan, not in `setup_telemetry`: `SQLAlchemyInstrumentor` is a process-wide singleton whose second `instrument()` is a no-op, and it also wraps `create_engine` globally, so instrumenting in `create_app` would leave an application that never started holding the instrumentation for every later one (E5-09). The lifespan pairs it with the one running application (D5-01).
  - In `app/main.py`: `create_app` calls `setup_telemetry(app, TelemetrySettings(), app.state.engine, app.state.http_client)` once the engine and client exist and before the first router is included, so the telemetry routes of Tasks 4 and 7 precede SP4's frontend fallback (D4-03); SP2's `lifespan` calls `stack.enter_context(telemetry_lifespan(app))` before it enters the client, so telemetry exits last (D0-10).
  - `tests/telemetry/conftest.py`, fixture `telemetry_apps`: an object with `build(*routers: APIRouter, **env: str) -> FastAPI`, which sets `env` with `monkeypatch.setenv`, calls `create_app(settings)` (SP2's `settings` fixture), includes `routers`, then calls `configure_logging(settings.log_level, <its own io.StringIO>)`, because `create_app` points the handler back at stdout; and `lines() -> list[dict[str, Any]]`, the JSON lines written so far. Engines are disposed afterwards.
  - `tests/telemetry/conftest.py`, fixture `upstream`: a `ThreadingHTTPServer` on `127.0.0.1:0` answering every `GET` with `200` and `{}`, with `url` and `headers: list[dict[str, str]]` (names lower-cased).

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/telemetry/test_traces.py`

```python
import time

import httpx2
import structlog
from fastapi import APIRouter, Request
from fastapi.testclient import TestClient
from opentelemetry.proto.trace.v1.trace_pb2 import Span
from sqlalchemy import text

from app.project import PROJECT_SLUG

router = APIRouter()


@router.get("/test/traced")
async def traced(request: Request) -> dict[str, str]:
    with request.app.state.engine.connect() as connection:
        connection.execute(text("select 1"))
    await request.app.state.http_client.get(request.app.state.test_upstream)
    return {}


def test_without_a_destination_nothing_exports(app, client):
    assert client.get("/healthz").status_code == 200
    assert app.state.telemetry.exporting == frozenset()


def test_the_launcher_starts_and_stops_with_no_destination(launcher):
    launched = launcher()
    assert httpx2.get(f"{launched.url}/healthz").status_code == 200
    assert not [record for record in launched.stop() if record["logger"].startswith("opentelemetry")]


def test_a_request_trace_covers_fastapi_sqlalchemy_and_httpx2(telemetry_apps, otlp_receiver, upstream):
    app = telemetry_apps.build(router, **otlp_receiver.env("traces"))
    app.state.test_upstream = f"{upstream.url}/resource"
    with TestClient(app) as client:
        assert client.get("/test/traced").status_code == 200
    spans = otlp_receiver.spans()
    (server,) = [span for span in spans if span.kind == Span.SPAN_KIND_SERVER]
    (outbound,) = [span for span in spans if span.kind == Span.SPAN_KIND_CLIENT]
    assert {"connect", "select"} <= {span.name for span in spans}
    assert {span.trace_id for span in spans} == {server.trace_id}
    (headers,) = upstream.headers
    assert headers["traceparent"].split("-")[1:3] == [server.trace_id.hex(), outbound.span_id.hex()]
    assert otlp_receiver.paths() == {"/v1/traces"}
    resource = otlp_receiver.requests[0].message.resource_spans[0].resource
    assert otlp_receiver.attributes(resource.attributes)["service.name"] == PROJECT_SLUG


def test_headers_and_a_base_endpoint_with_a_trailing_slash(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(
        OTEL_EXPORTER_OTLP_ENDPOINT=f"{otlp_receiver.url}/",
        OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer%20secret-token",
        OTEL_METRICS_EXPORTER="none",
        OTEL_LOGS_EXPORTER="none",
    )
    with TestClient(app) as client:
        client.get("/healthz")
    assert otlp_receiver.paths() == {"/v1/traces"}
    assert {request.headers["authorization"] for request in otlp_receiver.requests} == {"Bearer secret-token"}


def test_span_urls_never_carry_sensitive_parameters(telemetry_apps, otlp_receiver, upstream):
    app = telemetry_apps.build(router, **otlp_receiver.env("traces"))
    app.state.test_upstream = f"{upstream.url}/token?code=SENTINEL-UPSTREAM&client_secret=SENTINEL-SECRET&keep=1"
    with TestClient(app) as client:
        client.get("/test/traced", params={"code": "SENTINEL-CODE", "state": "SENTINEL-STATE", "keep": "yes"})
    spans = otlp_receiver.spans()
    urls = [otlp_receiver.attributes(span.attributes).get("http.url") for span in spans if span.kind in (Span.SPAN_KIND_SERVER, Span.SPAN_KIND_CLIENT)]
    assert any(str(url).endswith("/test/traced?code=REDACTED&state=REDACTED&keep=yes") for url in urls)
    assert any(str(url).endswith("/token?code=REDACTED&client_secret=REDACTED&keep=1") for url in urls)
    assert not any(b"SENTINEL" in request.message.SerializeToString() for request in otlp_receiver.requests)


def test_flushing_into_a_hung_destination_stops_at_the_telemetry_reserve(telemetry_apps, black_hole):
    app = telemetry_apps.build(OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=f"{black_hole}/v1/traces", OTEL_EXPORTER_OTLP_TRACES_TIMEOUT="30")
    with structlog.testing.capture_logs() as captured:
        with TestClient(app) as client:
            client.get("/healthz")
            started = time.monotonic()
        stopped = time.monotonic() - started
    assert stopped < 6
    assert any(entry["event"] == "telemetry shutdown ran out of time" for entry in captured)
```

The hung-destination test bounds the lifespan's shutdown at the 5 s reserve plus scheduling slack; Task 6 repeats it through the launcher against the whole budget.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/telemetry/test_traces.py -v`

Expected: `test_without_a_destination_nothing_exports` fails with `AttributeError: 'State' object has no attribute 'telemetry'`; the delivery, header and redaction tests fail because nothing is exported (`ValueError: not enough values to unpack` on the server span, or an empty `paths()`); the hung-destination test fails because no warning is logged. `test_the_launcher_starts_and_stops_with_no_destination` already passes and must keep passing.

- [ ] **Step 3: Implement `app/telemetry/setup.py`, the `create_app` call and the lifespan entry**

As the Interfaces block gives them. `shutdown_providers` is the algorithm the design's bound depends on, so here it is. `force_flush` is not called: the batch processors ignore its timeout, and a flush still waiting on a hung export keeps `shutdown()` from ever marking the processor shut down, so at interpreter exit `logging.shutdown()` flushes the OTLP handler again in a non-daemon thread and the process waits out the export timeout (E5-08). Each provider's `shutdown()` flushes what it holds first.

```python
logger = structlog.get_logger(__name__)


def shutdown_providers(providers: Sequence[TracerProvider | MeterProvider | LoggerProvider], deadline: float) -> None:
    def shut_down(provider: TracerProvider | MeterProvider | LoggerProvider) -> None:
        try:
            if isinstance(provider, MeterProvider):
                provider.shutdown(timeout_millis=max(deadline - time.monotonic(), 0) * 1000)
            else:
                provider.shutdown()  # flushes; takes no timeout, so the join below bounds it
        except Exception:
            logger.exception("telemetry shutdown failed")

    workers = [threading.Thread(target=shut_down, args=(provider,), daemon=True) for provider in providers]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(max(deadline - time.monotonic(), 0))
    if unfinished := sum(worker.is_alive() for worker in workers):
        logger.warning("telemetry shutdown ran out of time", unfinished=unfinished)
```

The module-level `logger` matters: Ruff's BLE001 accepts the broad `except` only when the logging call is on a recognizable logger object (E5-22). Daemon threads never hold the process open after the reserve. See D5-01 on the SDK's per-call timeouts.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/telemetry/test_traces.py -v`

Expected: all pass.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. `check:api` shows no diff: no route was added.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass; SP4's stop test still finishes within its budget.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/telemetry/setup.py template/backend/app/main.py template/backend/tests/telemetry/conftest.py template/backend/tests/telemetry/test_traces.py
```

```bash
git commit -m "feat(telemetry): export traces from FastAPI, SQLAlchemy and httpx2 with bounded shutdown"
```

---

### Task 4: Metrics over OTLP and the Prometheus endpoint

**Decisions:** D5-01 (a `PeriodicExportingMetricReader` for OTLP and a Prometheus reader, both on the one meter provider and its instruments), D5-02 (`/metrics/` mounted from the Prometheus client's ASGI app, with `/metrics` redirecting to it until a `prometheus-client` release supports `add_route`, excluded from OpenAPI, only when Prometheus is on; one Uvicorn process), D0-07 (`GET /metrics/` exists only when scraping is enabled, and `/metrics` redirects to it), D4-03 (mounted before SP4's frontend fallback), D2-03 (the launcher runs one process).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-34 | Telemetry | Metrics | Delivery methods | Support both OTLP metrics export and Prometheus scraping from the same OpenTelemetry instruments in every generated application. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-35 | Telemetry | Metrics | Delivery configuration | Configure each delivery method independently; neither is active without operator configuration. Provide a metrics endpoint when scraping is enabled. | [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) · [FastAPI integration](https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/) |
| BE-37 | Telemetry | Metrics | Delivery verification | Verify each delivery path and operation with neither configured. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-38 | Telemetry | Metrics | Process constraint | The Python OpenTelemetry Prometheus exporter does not support multiprocessing: retain the single-process Uvicorn server and identify this exporter constraint alongside its configuration. | [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |

**Files:**

- Create: `template/backend/tests/telemetry/test_metrics.py`
- Modify: `template/backend/app/telemetry/setup.py`

**Interfaces:**

- Consumes: `setup_telemetry`, `Telemetry` (Task 3); `TelemetrySettings.otlp_active`, `prometheus_active`, `otlp_timeout` (Task 2).
- Produces: in `setup_telemetry`, the meter provider's readers are `PeriodicExportingMetricReader(OTLPMetricExporter(timeout=settings.otlp_timeout("metrics")))` when OTLP metrics are active, and `PrometheusMetricReader(registry=registry)` when Prometheus is, where `registry = prometheus_client.CollectorRegistry()` belongs to this application; then `app.mount("/metrics", make_asgi_app(registry=registry))`. A per-application registry keeps the many applications a test run builds from sharing collectors (E5-14). `exporting` gains `"metrics"` and `"prometheus"` accordingly. The current `prometheus-client` rejects the documented `add_route` form, so until a release supports it the documented mount serves `/metrics/` and redirects `/metrics` there with a 307 (E5-14). The README keeps Prometheus's default scrape path `/metrics` (D5-08): Prometheus's `follow_redirects` defaults to `true`, so the default scrape follows the 307.

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/telemetry/test_metrics.py`

```python
from fastapi.testclient import TestClient


def test_otlp_metrics_arrive(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(**otlp_receiver.env("metrics"))
    with TestClient(app) as client:
        client.get("/healthz")
    assert otlp_receiver.paths() == {"/v1/metrics"}
    assert {"http.server.active_requests", "http.server.duration"} <= otlp_receiver.metric_names()


def test_prometheus_serves_the_same_instruments(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(**otlp_receiver.env("metrics"), OTEL_METRICS_EXPORTER="otlp,prometheus")
    with TestClient(app) as client:
        client.get("/healthz")
        scrape = client.get("/metrics/")
        redirect = client.get("/metrics", follow_redirects=False)
    assert scrape.status_code == 200
    assert scrape.headers["content-type"].startswith("text/plain")
    assert "http_server_active_requests" in scrape.text
    assert "http.server.active_requests" in otlp_receiver.metric_names()
    assert redirect.status_code == 307
    assert redirect.headers["location"].endswith("/metrics/")
    assert not [path for path in app.openapi()["paths"] if path.startswith("/metrics")]


def test_prometheus_alone_needs_no_destination(telemetry_apps):
    app = telemetry_apps.build(OTEL_METRICS_EXPORTER="prometheus")
    with TestClient(app) as client:
        assert client.get("/metrics/").status_code == 200
    assert app.state.telemetry.exporting == frozenset({"prometheus"})


def test_no_metrics_endpoint_without_scraping(client):
    assert client.get("/metrics/").status_code == 404
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/telemetry/test_metrics.py -v`

Expected: the first three fail (no metric is exported, `/metrics/` is 404); the last passes and keeps passing.

- [ ] **Step 3: Implement the readers and the mount** in `setup_telemetry`, as the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/telemetry/test_metrics.py -v`

Expected: all pass.

- [ ] **Step 5: Confirm the single process** (BE-38)

Read `template/backend/app/launcher.py`: `uvicorn.run` receives no `workers` argument, so Uvicorn runs one process (D2-03). Task 10 states the constraint beside the Prometheus configuration.

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, `check:api` with no diff.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/telemetry/setup.py template/backend/tests/telemetry/test_metrics.py
```

```bash
git commit -m "feat(telemetry): export metrics over OTLP and serve them for Prometheus"
```

---

### Task 5: Trace-correlated logs and OTLP log export

**Decisions:** D5-04 (trace context injected into standard-library records without replacing structlog's formatting; a telemetry processor, which `create_app` passes into both chains, writes `trace_id`, `span_id` and `trace_flags`; request-scoped values bound with `structlog.contextvars` and cleared per request; one OpenTelemetry `LoggingHandler` on the root logger when logs are active; body, attributes and exception attributes; `opentelemetry.*` records never exported; stdout untouched), D2-06 (SP2's `shared` chain gains `merge_contextvars` and whatever processors its caller passes, and its `app` handler is left alone), D2-03 (Uvicorn's records come from the real launcher), D0-06 (`create_app` passes the telemetry processor; core logging imports nothing from telemetry).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-28 | Telemetry | Shared | Log correlation | Correlate structured container logs and OTLP logs with the active trace and span, using OpenTelemetry’s standard field conventions for each output. Retain structlog’s structured formatting when enabling trace-context injection into standard-library log records. | [Logging trace-context injection](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html#enable-trace-context-injection) · [Container log field conventions](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/) · [structlog standard-library integration](https://www.structlog.org/en/stable/standard-library.html) |
| BE-29 | Telemetry | Shared | Correlation verification | Verify correlation and isolation between concurrent requests across the generated application’s synchronous and asynchronous execution paths. | [structlog context boundaries](https://www.structlog.org/en/stable/contextvars.html) · [Logging trace-context injection](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html#enable-trace-context-injection) · [FastAPI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html) |
| BE-40 | Telemetry | Logs | Export configuration | Retain structured container output and include configurable OTLP log export in every generated application. Direct log export remains inactive until the operator configures log delivery. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-41 | Telemetry | Logs | Export coverage | Cover application, Uvicorn and standard-library logs; preserve structured fields and exception details, and avoid duplicate export through overlapping handlers. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) |
| BE-43 | Telemetry | Logs | Delivery verification | Verify configured delivery, preservation of structured fields and exceptions, absence of duplicate handler exports, and continued container output with direct export enabled or disabled. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-46 | Telemetry | Shared | Export failure isolation | Verify each configured OTLP delivery path with an unavailable destination. Export failures must not fail API requests or interrupt structured container logging. | [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |

**Files:**

- Create: `template/backend/app/telemetry/logging.py`, `template/backend/tests/telemetry/test_logs.py`, `template/backend/tests/telemetry/test_correlation.py`
- Modify: `template/backend/app/logging.py`, `template/backend/app/main.py`, `template/backend/app/telemetry/setup.py`, `template/backend/tests/telemetry/conftest.py`

**Interfaces:**

- Consumes: `configure_logging` and its `shared` list, and `create_app` (SP2); `setup_telemetry`, `telemetry_lifespan`, `Telemetry` (Task 3); `telemetry_apps`, `otlp_receiver` (Tasks 2 and 3).
- Produces:
  - `app.telemetry.logging.add_trace_context(logger: WrappedLogger, method_name: str, event_dict: EventDict) -> EventDict`: when `opentelemetry.trace.get_current_span().get_span_context()` is valid, sets `trace_id` (`format(…, "032x")`), `span_id` (`"016x"`) and `trace_flags` (`"02x"`, the W3C flags byte, so `03` when the SDK also sets the random-trace-ID flag, E5-13); otherwise returns the dict unchanged. It reads the current span rather than the instrumentation's injected `otelTraceSampled`, which is a boolean and loses the flags byte (E5-11).
  - In `app/logging.py`: `configure_logging(level: str, stream: TextIO | None = None, *, processors: Sequence[Processor] = ()) -> None`, with `Processor` from `structlog.typing`; `shared` becomes `[structlog.contextvars.merge_contextvars, *SP2's three entries, *processors]`, `merge_contextvars` first as structlog documents. `shared` is both the main chain's and `foreign_pre_chain`, so structlog and standard-library records both get what the processors add (D2-06). The module imports nothing from `app.telemetry`.
  - In `app/main.py`: `create_app` calls `configure_logging(settings.log_level, processors=[add_trace_context])`, with `from app.telemetry.logging import add_trace_context` beside Task 3's telemetry imports.
  - In `tests/telemetry/conftest.py`: `telemetry_apps.build` passes `processors=[add_trace_context]` to its own `configure_logging` call.
  - Why `create_app` passes the processor rather than `setup_telemetry` adding it: `configure_logging` runs second in `create_app`, before the engine and client that `setup_telemetry` needs exist (D2-01), and each call rebuilds both chains from its arguments, because `structlog.configure` replaces the processors it is given. So the processor reaches the chain only as an argument of the call that builds it. Calls that pass none (the launcher's before `create_app`, SP4's, SP2's `logs` fixture) produce lines without trace fields, which no test outside `tests/telemetry/` reads.
  - `app.telemetry.logging.RequestContextMiddleware`: a pure ASGI middleware (`__init__(self, app: ASGIApp)`, `async __call__(scope, receive, send)`) that calls `structlog.contextvars.clear_contextvars()` at the start of every `http` scope. `setup_telemetry` adds it with `app.add_middleware`.
  - `app.telemetry.logging.otlp_record(record: logging.LogRecord) -> bool | logging.LogRecord`, the OTLP handler's filter (a filter may return a replacement record, E5-12). It returns `False` for a record from `opentelemetry` or `opentelemetry.*`, and for any record emitted while instrumentation is suppressed (`not opentelemetry.instrumentation.utils.is_instrumentation_enabled()`), which is the context the SDK's batch processors export in, so `urllib3` lines from an export never come back (E5-11).
  - Otherwise `otlp_record` returns `copy.copy(record)` without `otelTraceID`, `otelSpanID`, `otelTraceSampled`, `otelServiceName`, `_logger` and `_name` (the OTLP record carries the trace natively). For a structlog event (`record.msg` is the event dict, E5-12): `msg` becomes `str(event["event"])` and `args` `()`; `exc_info` is resolved from the dict (`True` → `sys.exc_info()`, an exception → `(type(e), e, e.__traceback__)`); every key other than `event`, `level`, `logger`, `timestamp`, `trace_id`, `span_id`, `trace_flags`, `exc_info` and `stack_info` becomes an attribute of the copy, named `structlog.<key>` when the key is a standard `LogRecord` attribute (`vars(logging.makeLogRecord({}))` plus `message` and `asctime`), and with `str(value)` for a value that is not a `str`, `bool`, `int` or `float`. The handler then sends the body (`getMessage()`), the attributes, `exception.type`, `exception.message` and `exception.stacktrace`, the record's level and the current trace context (E5-11).
  - In `setup_telemetry`: when `settings.otlp_active("logs")`, `logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(timeout=settings.otlp_timeout("logs"))))`, `exporting` gains `"logs"`, and `Telemetry.log_handler` is `LoggingHandler(logger_provider=logger_provider)` from `opentelemetry.instrumentation.logging.handler` (the SDK's own is deprecated, E5-11), named `otlp`, with `otlp_record` added as its filter.
  - In `telemetry_lifespan`: on entry, `LoggingInstrumentor().instrument(tracer_provider=…, inject_trace_context=True, enable_log_auto_instrumentation=False)` and, if there is a `log_handler`, `logging.getLogger().addHandler(log_handler)`; on exit, before anything else, the handler is removed and `LoggingInstrumentor().uninstrument()` runs. `LoggingInstrumentor` is a singleton too, so it is paired with the running application as SQLAlchemy is (E5-09).
  - Why these arguments, which D5-04 names: in this release `set_logging_format=False` alone injects nothing, and without `enable_log_auto_instrumentation=False` the instrumentor attaches a second root handler on the global logger provider (E5-11). SP2's `configure_logging` replaces only the handler named `app`, so the `otlp` handler survives reconfiguration, and no other logger has handlers, so each record reaches it once (E2-04).

- [ ] **Step 1: Write the failing tests**

`template/backend/tests/telemetry/test_logs.py`:

```python
import logging
import uuid
from collections import Counter

import httpx2
import structlog
from fastapi import APIRouter
from fastapi.testclient import TestClient
from opentelemetry.instrumentation.utils import suppress_instrumentation

from app.telemetry.logging import otlp_record

router = APIRouter()
BODIES = ("owner created", "library warning argument", "structlog failure", "stdlib failure")


@router.get("/test/logs")
def emit() -> dict[str, str]:
    log = structlog.get_logger("app.example")
    log.info("owner created", owner_id=3, name="Ada")
    logging.getLogger("tests.stdlib").warning("library warning %s", "argument")
    try:
        raise RuntimeError("database unavailable")
    except RuntimeError:
        log.exception("structlog failure", attempt=2)
        logging.getLogger("tests.stdlib").exception("stdlib failure")
    return {}


def test_records_are_exported_once_with_fields_and_exceptions(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(router, **otlp_receiver.env("logs"))
    with TestClient(app) as client:
        client.get("/test/logs")
    records = otlp_receiver.log_records()
    counts = Counter(record.body.string_value for _, record in records)
    assert [counts[body] for body in BODIES] == [1, 1, 1, 1]
    by_body = {record.body.string_value: (scope, record) for scope, record in records}
    scope, created = by_body["owner created"]
    attributes = otlp_receiver.attributes(created.attributes)
    assert (scope, created.severity_text, attributes["owner_id"], attributes["structlog.name"]) == ("app.example", "INFO", 3, "Ada")
    assert by_body["library warning argument"][0] == "tests.stdlib"
    for body in ("structlog failure", "stdlib failure"):
        failure = otlp_receiver.attributes(by_body[body][1].attributes)
        assert (failure["exception.type"], failure["exception.message"]) == ("RuntimeError", "database unavailable")
        assert "Traceback" in str(failure["exception.stacktrace"])
    assert not any(key.startswith("otel") for _, record in records for key in otlp_receiver.attributes(record.attributes))
    assert set(BODIES) <= {line["event"] for line in telemetry_apps.lines()}


def test_container_output_continues_without_log_export(telemetry_apps):
    app = telemetry_apps.build(router)
    with TestClient(app) as client:
        client.get("/test/logs")
    assert app.state.telemetry.exporting == frozenset()
    assert set(BODIES) <= {line["event"] for line in telemetry_apps.lines()}


def test_uvicorn_records_are_exported_once_through_the_launcher(launcher, otlp_receiver):
    marker = uuid.uuid4().hex
    launched = launcher(**otlp_receiver.env("logs"))
    httpx2.get(f"{launched.url}/healthz", params={"probe": marker})
    stdout = launched.stop()
    exported = [(scope, record) for scope, record in otlp_receiver.log_records() if marker in record.body.string_value]
    (line,) = [record for record in stdout if marker in record["event"]]
    assert [scope for scope, _ in exported] == ["uvicorn.access"]
    assert exported[0][1].trace_id.hex() == line["trace_id"]
    assert ("uvicorn.error", "Application startup complete.") in {(scope, record.body.string_value) for scope, record in otlp_receiver.log_records()}


def test_records_produced_while_exporting_are_not_exported():
    assert otlp_record(logging.makeLogRecord({"name": "opentelemetry.exporter.otlp.proto.http.trace_exporter", "msg": "Failed"})) is False
    with suppress_instrumentation():
        assert otlp_record(logging.makeLogRecord({"name": "urllib3.connectionpool", "msg": "Starting new HTTP connection"})) is False
    assert isinstance(otlp_record(logging.makeLogRecord({"name": "app.example", "msg": "kept"})), logging.LogRecord)
```

`template/backend/tests/telemetry/test_correlation.py` (D5-04's two execution paths, BE-29):

```python
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import structlog
from fastapi import APIRouter
from fastapi.testclient import TestClient
from opentelemetry import trace

router = APIRouter()
log = structlog.get_logger("tests.correlation")


def current() -> dict[str, str]:
    context = trace.get_current_span().get_span_context()
    return {"trace_id": format(context.trace_id, "032x"), "span_id": format(context.span_id, "016x")}


@router.get("/test/sync")
def sync_route(marker: str) -> dict[str, str]:
    structlog.contextvars.bind_contextvars(marker=marker)
    log.info("first")
    time.sleep(0.01)
    log.info("second")
    return current()


@router.get("/test/async")
async def async_route(marker: str) -> dict[str, str]:
    structlog.contextvars.bind_contextvars(marker=marker)
    log.info("first")
    await asyncio.sleep(0.01)
    log.info("second")
    return current()


@router.get("/test/plain")
async def plain_route() -> dict[str, str]:
    log.info("plain")
    return {}


def test_concurrent_requests_keep_their_own_trace_and_context(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(router, **otlp_receiver.env("logs"))
    with TestClient(app) as client, ThreadPoolExecutor(16) as pool:
        responses = list(pool.map(
            lambda i: (f"m{i}", client.get(f"/test/{'sync' if i % 2 else 'async'}", params={"marker": f"m{i}"}).json()),
            range(50),
        ))
        client.get("/test/plain")
    lines = telemetry_apps.lines()
    exported = [record for _, record in otlp_receiver.log_records()]
    for marker, ids in responses:
        mine = [line for line in lines if line.get("marker") == marker]
        assert [line["event"] for line in mine] == ["first", "second"]
        assert all((line["trace_id"], line["span_id"]) == (ids["trace_id"], ids["span_id"]) for line in mine)
        assert all(len(line["trace_flags"]) == 2 for line in mine)
        records = [record for record in exported if otlp_receiver.attributes(record.attributes).get("marker") == marker]
        assert [(record.trace_id.hex(), record.span_id.hex()) for record in records] == [(ids["trace_id"], ids["span_id"])] * 2
    assert len({ids["trace_id"] for _, ids in responses}) == 50
    (plain,) = [line for line in lines if line["event"] == "plain"]
    assert "marker" not in plain
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/telemetry/test_logs.py tests/telemetry/test_correlation.py -v`

Expected: collection of `test_logs.py` fails with `ModuleNotFoundError: No module named 'app.telemetry.logging'`; the correlation test fails at its first `line["trace_id"]`, a `KeyError`.

- [ ] **Step 3: Implement `app/telemetry/logging.py`, the `processors` parameter in `app/logging.py`, its argument in `create_app` and `telemetry_apps`, and the logging parts of `setup_telemetry` and `telemetry_lifespan`**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/telemetry -v`

Expected: all pass, Tasks 2–4's tests included.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; SP2's logging tests still see the record shape they assert, because their `logs` fixture configures logging without the trace-context processor.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass; `docker compose logs` lines now carry `trace_id` on request records.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/logging.py template/backend/app/main.py template/backend/app/telemetry/logging.py template/backend/app/telemetry/setup.py template/backend/tests/telemetry/conftest.py template/backend/tests/telemetry/test_logs.py template/backend/tests/telemetry/test_correlation.py
```

```bash
git commit -m "feat(telemetry): correlate logs with traces and export them over OTLP"
```

---

### Task 6: Export failures and the shutdown budget through the launcher

**Decisions:** D5-01 (export timeouts and the bounded flush), D5-07 (the black-hole destination), D0-10 (drain plus cleanup is the budget), D2-03 (the launcher-started server), D2-02 (the budget comes from the core settings).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-46 | Telemetry | Shared | Export failure isolation | Verify each configured OTLP delivery path with an unavailable destination. Export failures must not fail API requests or interrupt structured container logging. | [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |
| BE-47 | Telemetry | Shared | Shutdown bounds | Use bounded export timeouts and bounded shutdown flushing. Verify that application shutdown completes within the documented shutdown budget when the destination is unavailable. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |

**Files:**

- Create: `template/backend/tests/telemetry/test_failure.py`

**Interfaces:**

- Consumes: `black_hole`, `telemetry_apps` (Tasks 2 and 3); `launcher`, `Settings` (SP2); the warning `telemetry shutdown ran out of time` (Task 3).
- Produces: nothing new; this task proves Tasks 3–5 against destinations that refuse and that hang.

- [ ] **Step 1: Write the tests** in `template/backend/tests/telemetry/test_failure.py`

```python
import socket
import time

import httpx2
import structlog
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.settings import Settings

router = APIRouter()


@router.get("/test/work")
def work(n: int) -> dict[str, int]:
    structlog.get_logger("tests.work").info("worked", n=n)
    return {"n": n}


def every_signal(url: str) -> dict[str, str]:
    return {
        "OTEL_EXPORTER_OTLP_ENDPOINT": url,
        "OTEL_EXPORTER_OTLP_TIMEOUT": "30",  # longer than the whole shutdown budget
        "OTEL_BSP_SCHEDULE_DELAY": "100",
        "OTEL_BLRP_SCHEDULE_DELAY": "100",
        "OTEL_METRIC_EXPORT_INTERVAL": "200",
    }


def closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_a_hung_destination_fails_no_request_and_keeps_stdout(telemetry_apps, black_hole):
    app = telemetry_apps.build(router, **every_signal(black_hole))
    with TestClient(app) as client:
        for n in range(20):
            assert client.get("/test/work", params={"n": n}).json() == {"n": n}
            time.sleep(0.05)
    worked = [line["n"] for line in telemetry_apps.lines() if line["event"] == "worked"]
    assert worked == list(range(20))


def test_a_refused_destination_is_reported_on_stdout_only(telemetry_apps):
    app = telemetry_apps.build(router, **every_signal(f"http://127.0.0.1:{closed_port()}"))
    with TestClient(app) as client:
        assert client.get("/test/work", params={"n": 1}).status_code == 200
        time.sleep(1.5)
        assert client.get("/test/work", params={"n": 2}).status_code == 200
    diagnostics = [line for line in telemetry_apps.lines() if line["logger"].startswith("opentelemetry.")]
    assert diagnostics
    assert all({"event", "level", "logger", "timestamp"} <= line.keys() for line in diagnostics)


def test_shutdown_stays_within_the_budget_when_the_destination_hangs(launcher, black_hole):
    defaults = Settings()
    budget = defaults.shutdown_drain_timeout + defaults.shutdown_cleanup_timeout
    launched = launcher(**every_signal(black_hole))
    for _ in range(5):
        assert httpx2.get(f"{launched.url}/healthz").status_code == 200
    time.sleep(1)  # the batch processors are now waiting on the black hole
    started = time.monotonic()
    records = launched.stop()
    assert time.monotonic() - started < budget
    events = [record["event"] for record in records]
    assert "telemetry shutdown ran out of time" in events
    assert "Application shutdown complete." in events
```

With a 30 s export timeout, a flush that was not bounded would outlast the 25 s budget and `Launched.stop()`'s 30 s limit; the bounded one ends after the 5 s reserve (E5-08).

- [ ] **Step 2: Run them**

Run: `uv run --directory template/backend pytest tests/telemetry/test_failure.py -v`

Expected: all pass, the last in about 6 s. A failure here points at Task 3's lifespan exit or Task 5's handler removal.

- [ ] **Step 3: Prove the bound is what passes the budget test**

In `template/backend/app/telemetry/setup.py`, temporarily replace the body of `shutdown_providers` with a plain loop calling `provider.shutdown()` on each provider in turn (unbounded, on the event loop's thread).

Run: `uv run --directory template/backend pytest tests/telemetry/test_failure.py -v -k budget`

Expected: FAIL: `Launched.stop()` reports that the process did not exit within 30 seconds.

Run: `git restore template/backend/app/telemetry/setup.py`

Record the outcome for the handoff.

- [ ] **Step 4: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass.

- [ ] **Step 5: Commit**

```bash
git add template/backend/tests/telemetry/test_failure.py
```

```bash
git commit -m "test(telemetry): verify export failure isolation and the shutdown budget through the launcher"
```

---

### Task 7: Runtime frontend configuration

**Decisions:** D5-03 (`GET /runtime-config.js`: `text/javascript`, `Cache-Control: no-cache`, `window.__RUNTIME_CONFIG__ = <JSON>;` with only the two endpoints and the service name, excluded from OpenAPI, loaded by a classic script in `<head>` before the module entry, proxied by Vite), D0-07 (the path's owner and its proxy entry), D0-08 (the browser receives only public values), D3-13 (`backendProxy` gains one entry), D3-06 (`index.html` is Prettier-ignored and carries the sentinel title), D4-03 (the route precedes SP4's frontend fallback).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-44 | Telemetry | Logs | Runtime configuration and credentials | Expose only public log-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-52 | Telemetry | Traces | Runtime configuration and credentials | Expose only public trace-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |

**Files:**

- Create: `template/backend/app/telemetry/routes.py`, `template/backend/tests/telemetry/test_runtime_config.py`
- Modify: `template/backend/app/telemetry/settings.py`, `template/backend/app/telemetry/setup.py`, `template/frontend/vite.config.ts`, `template/frontend/index.html`

**Interfaces:**

- Consumes: `TelemetrySettings` and its `frontend_*` fields (Task 2); `setup_telemetry` and `app.state.telemetry` (Task 3); `backendProxy` (SP3).
- Produces:
  - `TelemetrySettings.runtime_config() -> dict[str, dict[str, str | None]]`: `{"telemetry": {"logsEndpoint": str(url) or None, "tracesEndpoint": str(url) or None, "serviceName": service_name}}`. Pydantic keeps a URL with a path as written (`https://otel.example.test/v1/traces`) and gives a bare host a trailing `/` (E5-15); the README says to give the full signal URL.
  - `app.telemetry.routes.router = APIRouter()` with `runtime_config(request: Request) -> Response` at `GET /runtime-config.js`, `include_in_schema=False`. It returns `Response("window.__RUNTIME_CONFIG__ = " + json.dumps(request.app.state.telemetry.settings.runtime_config()) + ";\n", media_type="text/javascript", headers={"Cache-Control": "no-cache"})`. Starlette adds `; charset=utf-8` to a `text/*` type. `setup_telemetry` includes the router, so `create_app` registers it before SP4's `add_frontend`.
  - `vite.config.ts`: `backendProxy`'s object gains `'/runtime-config.js': { target, changeOrigin: false },` after `/healthz`, the same form as SP3's entries (E3-37).
  - `index.html`: in `<head>`, after `<title>`, the line `<script src="/runtime-config.js"></script>`. A classic script runs before any module script (E5-05). `vite build` prints `<script src="/runtime-config.js"> in "/index.html" can't be bundled without type="module" attribute` and leaves the tag in place ahead of the bundle; that warning is expected (E5-21).

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/telemetry/test_runtime_config.py`

```python
import json

from fastapi.testclient import TestClient

from app.project import PROJECT_SLUG

PREFIX, SUFFIX = "window.__RUNTIME_CONFIG__ = ", ";\n"


def config(text: str) -> object:
    assert text.startswith(PREFIX)
    assert text.endswith(SUFFIX)
    return json.loads(text.removeprefix(PREFIX).removesuffix(SUFFIX))


def test_without_browser_destinations_the_config_is_null(client):
    response = client.get("/runtime-config.js")
    assert response.status_code == 200
    assert (response.headers["content-type"], response.headers["cache-control"]) == ("text/javascript; charset=utf-8", "no-cache")
    assert config(response.text) == {"telemetry": {"logsEndpoint": None, "tracesEndpoint": None, "serviceName": PROJECT_SLUG}}


def test_only_public_values_reach_the_browser(telemetry_apps):
    app = telemetry_apps.build(
        FRONTEND_OTEL_LOGS_ENDPOINT="https://otel.example.test/v1/logs",
        FRONTEND_OTEL_TRACES_ENDPOINT="https://otel.example.test/v1/traces",
        OTEL_SERVICE_NAME="shop",
        OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer%20SENTINEL-SECRET",
    )
    with TestClient(app) as client:
        response = client.get("/runtime-config.js")
    assert config(response.text) == {"telemetry": {"logsEndpoint": "https://otel.example.test/v1/logs", "tracesEndpoint": "https://otel.example.test/v1/traces", "serviceName": "shop"}}
    assert "SENTINEL" not in response.text


def test_the_route_is_not_part_of_the_api(app):
    assert "/runtime-config.js" not in app.openapi()["paths"]
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/telemetry/test_runtime_config.py -v`

Expected: the first two fail with 404 problems; the third passes.

- [ ] **Step 3: Implement `runtime_config`, the router, its inclusion, the proxy entry and the script tag**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/telemetry/test_runtime_config.py -v`

Expected: all pass.

- [ ] **Step 5: Check the development proxy by hand**

Run: `task --dir template dev`

In a second terminal, run `curl -s http://localhost:5173/runtime-config.js`.

Expected: `window.__RUNTIME_CONFIG__ = {"telemetry": {"logsEndpoint": null, "tracesEndpoint": null, "serviceName": "spa-template-app"}};`, served by the backend through Vite's proxy (E5-21). Stop `task dev` with Ctrl-C. Record the output for the handoff; Task 8 adds a permanent check to `check:dev`.

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; `check:api` shows no diff, because the route is excluded from OpenAPI.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass; the packaged page loads `/runtime-config.js` from FastAPI.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/telemetry/settings.py template/backend/app/telemetry/routes.py template/backend/app/telemetry/setup.py template/backend/tests/telemetry/test_runtime_config.py template/frontend/vite.config.ts template/frontend/index.html
```

```bash
git commit -m "feat(telemetry): serve runtime telemetry configuration to the browser"
```

---

### Task 8: Browser logs and traces

**Decisions:** D5-06 (the Browser SDK with the fetch and errors instrumentations; `./telemetry/start` as `main.tsx`'s first import; export per signal only with its endpoint; failures swallowed; `createRoot` error options routing to `reportCaughtError`, which skips `notFound()`, emits one ERROR record with the exception attributes and component stack, and calls `console.error`; URLs redacted with D5-05's parameter list; no console instrumentation), D5-07 (the Node receiver in the `browser` Vitest project's `globalSetup`, answering CORS), D3-06 (`main.tsx` is the integration point), D3-10 (the `browser` project, its `provide` and `globalSetup`, the contract backend in `src/test/backend.ts`), D3-07 (the router's shared error and not-found components), D3-11 (`e2e/first-run.spec.ts` runs in `check:dev`), D0-06, D0-12.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-39 | Routing | Navigation | Error reporting | Report caught errors through the Frontend logs integration. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-41 | Telemetry | Shared | Capture defaults | Configure the template’s included frontend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| FE-42 | Telemetry | Logs | Capture and initialization | Use OpenTelemetry’s first-party Browser SDK and browser instrumentations for frontend logs. Preserve normal browser-console output, capture unhandled errors and promise rejections, and report errors caught by React/router boundaries through the logging API, as exactly one exception log record per caught error, keeping its browser-console output; emit no log record for the `notFound()` values that route components throw for TanStack Router’s not-found handling. Initialize instrumentation before the application. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-43 | Telemetry | Logs | Delivery | Use the SDK’s browser-compatible OTLP/HTTP exporter to deliver logs to an operator-configured log destination. Without a log destination, make no log export attempts and retain browser-console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-46 | Telemetry | Logs | Verification | Verify capture, structured fields and exceptions, trace correlation, absence of duplicate instrumentation, exactly one exported log record carrying each boundary-caught error with its console output retained, no log record for a `notFound()` value a route component throws, configured delivery, operation without a destination and destination-failure behaviour, including continued application operation and console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-47 | Telemetry | Logs | Removal | Keep initialization and boundary integration cohesive and removable. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-49 | Telemetry | Metrics | Scope exclusion | Frontend metrics are deliberately excluded from the template baseline. Do not add frontend metric instrumentation, a metrics SDK or metrics export. This is a settled scope decision, not a pending decision or an implementation gap. |  |
| FE-50 | Telemetry | Traces | Instrumentation and propagation | Use OpenTelemetry’s first-party Browser SDK and browser instrumentations for frontend traces. Initialize instrumentation before the application, instrument application API requests and propagate trace context to the backend. Exclude telemetry export requests from request instrumentation to prevent recursive telemetry. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-51 | Telemetry | Traces | Delivery | Use the SDK’s browser-compatible OTLP/HTTP exporter to deliver traces to an operator-configured trace destination independently of log delivery. Without a trace destination, make no trace export attempts. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-54 | Telemetry | Traces | Verification | Verify browser/backend trace correlation, absence of duplicate instrumentation, configured delivery, operation without a destination and destination-failure behaviour, including continued application operation and browser-console output. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-55 | Telemetry | Traces | Removal | Keep initialization and integration cohesive and removable. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |

**Files:**

- Create: `template/frontend/src/telemetry/init.ts`, `template/frontend/src/telemetry/redact.ts`, `template/frontend/src/telemetry/report.ts`, `template/frontend/src/telemetry/start.ts`, `template/frontend/src/telemetry/redact.test.ts`, `template/frontend/src/telemetry/telemetry.test.tsx`, `template/frontend/src/test/otlp-receiver.ts`
- Modify: `template/frontend/src/main.tsx`, `template/frontend/vitest.config.ts`, `template/frontend/src/test/backend.ts`, `template/frontend/e2e/first-run.spec.ts`, `template/frontend/package.json`, `template/frontend/pnpm-lock.yaml`

**Interfaces:**

- Consumes: `/runtime-config.js` (Task 7); the backend's trace export and span redaction (Tasks 3 and 1); `routerDefaults` and `RouterContext` (SP3); `PetsForm`, `testQueryClient`, `renderWithQuery` and the generated `listOwners` (SP3); `freePort`, `apiBaseUrl` and the `browser` project in `vitest.config.ts` (SP3).
- Produces:
  - `src/telemetry/redact.ts`: `SENSITIVE_QUERY_PARAMETERS: ReadonlySet<string>` with the same seven names as `app.logging` (Task 1), and `redactUrl(url: string): string` with the same rule: the part after the first `?`, split on `&`; a part whose key, with `+` read as a space and then `decodeURIComponent` applied, is in the set becomes `key=REDACTED`; a key that fails to decode leaves its part unchanged.
  - `src/telemetry/init.ts` exports `type TelemetryConfig = { logsEndpoint: string | null; tracesEndpoint: string | null; serviceName: string }`, `type TelemetryHandle = { shutdown(): Promise<void> }` and `initTelemetry(config: TelemetryConfig | undefined): TelemetryHandle | undefined`, and declares `declare global { interface Window { __RUNTIME_CONFIG__?: { telemetry?: TelemetryConfig } } }`.
  - `initTelemetry` with no config, or neither endpoint, returns `undefined` and touches nothing. A logs endpoint starts `startLogsSdk({ serviceName, exportConfig: { url: logsEndpoint } })` from `@opentelemetry/browser-sdk/logs` and enables `new ErrorsInstrumentation()` with `{ loggerProvider }`. A traces endpoint starts `startTracesSdk({ serviceName, exportConfig: { url: tracesEndpoint } })` from `@opentelemetry/browser-sdk/traces` and enables `new FetchInstrumentation({ ignoreUrls, sanitizeUrl: redactUrl })` with `{ tracerProvider, propagator }`, where `ignoreUrls` is both configured endpoints as `new URL(endpoint).href` (the instrumentation compares the normalized `href` exactly, E5-19). The handle disables the instrumentations, then awaits each signal SDK's `shutdown()`.
  - Why not `startBrowserSdk`: it gives a signal without its own endpoint the default `http://localhost:4318`, so it would attempt export with nothing configured (E5-18, D5-06). Each signal SDK sets its own global provider (`setGlobals` defaults to true), which `reportCaughtError` uses. No console instrumentation, no metrics, no web-vitals instrumentation (FE-42, FE-49).
  - `src/telemetry/report.ts`: `export function reportCaughtError(error: unknown, errorInfo: { componentStack?: string | null }): void`. For `isNotFound(error)` (from `@tanstack/react-router`, E5-04) it returns. Otherwise it calls `logs.getLogger('react').emit({ eventName: 'exception', severityNumber: SeverityNumber.ERROR, severityText: 'ERROR', attributes })` (`logs` and `SeverityNumber` from `@opentelemetry/api`), where `attributes` holds `exception.type` (`error.name`), `exception.message` and `exception.stacktrace` for an `Error`, `exception.message` (`String(error)`) otherwise, and `react.component_stack`. Then it calls `console.error(error)`, because supplying the root option replaces React's console logging (E5-03). The structural `errorInfo` type accepts both React callbacks' arguments.
  - `src/telemetry/start.ts`: `initTelemetry(window.__RUNTIME_CONFIG__?.telemetry)`.
  - `src/main.tsx`: `import './telemetry/start'` as its first line; `import { reportCaughtError } from './telemetry/report'`; the `createRoot` call's second argument is `{ onCaughtError: reportCaughtError, onUncaughtError: reportCaughtError }`. React calls `onUncaughtError` instead of reporting the error to `window`, so the errors instrumentation does not record it a second time (E5-20).
  - `src/test/otlp-receiver.ts` exports `startOtlpReceiver(port: number): Promise<{ url: string; close(): Promise<void> }>`: a `node:http` server on `127.0.0.1:<port>` (0 picks one). Every response carries `Access-Control-Allow-Origin` (the request's `Origin`, or `*`), `Access-Control-Allow-Methods: GET, POST, DELETE` and `Access-Control-Allow-Headers: Content-Type`; `OPTIONS` answers 204. `POST /v1/traces` and `POST /v1/logs` are recorded as `{ path, contentType, status, text, hex }` (`text` is the body as `latin1`, `hex` its hex) and answered with the current status (initially 200) and `{}`. `GET /records` returns the records as JSON, `DELETE /records` clears them, and `POST /status/<code>` sets the status for later exports. SP7 can start the same server from a Playwright test with `startOtlpReceiver(0)`.
  - `src/test/otlp-receiver.ts` also has the default export `setup(project: TestProject)`, which starts the server on the port of `project.getProvidedContext().otlpReceiverUrl` and returns its `close`, and declares `declare module 'vitest' { export interface ProvidedContext { otlpReceiverUrl: string } }`.
  - `vitest.config.ts`: `const otlpReceiverUrl = \`http://127.0.0.1:${await freePort()}\``; the browser project's `provide` becomes `{ apiBaseUrl, otlpReceiverUrl }` and its `globalSetup` `['src/test/backend.ts', 'src/test/otlp-receiver.ts']`.
  - `src/test/backend.ts`, in the contract backend's environment: `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: \`${project.getProvidedContext().otlpReceiverUrl}/v1/traces\`` and `OTEL_BSP_SCHEDULE_DELAY: '100'`. The contract backend then exports its traces, as protobuf, to the same receiver; with only the traces endpoint set, its metrics and logs stay off (Task 2).
  - `e2e/first-run.spec.ts`, one line after the status assertion: `expect(await page.evaluate(() => window.__RUNTIME_CONFIG__?.telemetry?.serviceName)).toBeTruthy()`, so `check:dev` proves the script tag and the Vite proxy entry of Task 7.

- [ ] **Step 1: Add the packages**

Run: `pnpm --dir template/frontend add @opentelemetry/api @opentelemetry/browser-sdk @opentelemetry/browser-instrumentation`

Run: `pnpm --dir template/frontend ls @opentelemetry/api`

Expected: a 1.10 release, inside both browser packages' peer range `>=1.10.0 <1.11.0`, and no peer-dependency warning from the add (E5-18). `@opentelemetry/sdk-metrics` appears only as a transitive dependency of the OTLP transformer (E5-18); no metrics package is a direct dependency and none is imported (FE-49).

- [ ] **Step 2: Write the failing unit test** in `template/frontend/src/telemetry/redact.test.ts`

```ts
import { expect, test } from 'vitest'
import { redactUrl } from './redact'

test.each([
  ['/auth/callback?code=abc&state=xyz', '/auth/callback?code=REDACTED&state=REDACTED'],
  ['/api/x?next=%2Fowners&code=abc', '/api/x?next=%2Fowners&code=REDACTED'],
  ['https://idp.test/t?session_state=s&id_token=i&access_token=a&refresh_token=r&client_secret=c', 'https://idp.test/t?session_state=REDACTED&id_token=REDACTED&access_token=REDACTED&refresh_token=REDACTED&client_secret=REDACTED'],
  ['/api/x?co%64e=abc', '/api/x?co%64e=REDACTED'],
  ['/api/x?codes=1&mode=dark', '/api/x?codes=1&mode=dark'],
  ['/api/x?%E0%A4%A=1', '/api/x?%E0%A4%A=1'],
  ['/healthz', '/healthz'],
])('%s becomes %s', (url, redacted) => {
  expect(redactUrl(url)).toBe(redacted)
})
```

- [ ] **Step 3: Write the failing browser tests** in `template/frontend/src/telemetry/telemetry.test.tsx`

```tsx
import { context, logs, propagation, trace } from '@opentelemetry/api'
import { QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRootRouteWithContext, createRoute, createRouter, notFound, Outlet, RouterProvider } from '@tanstack/react-router'
import { createRoot } from 'react-dom/client'
import { afterEach, expect, inject, test, vi } from 'vitest'
import { page } from 'vitest/browser'
import { listOwners } from '@/client'
import { routerDefaults } from '@/router'
import type { RouterContext } from '@/routes/__root'
import { PetsForm } from '@/test/pets-form'
import { renderWithQuery, testQueryClient } from '@/test/render'
import { initTelemetry, type TelemetryHandle } from './init'
import { reportCaughtError } from './report'

type Received = { path: string; contentType: string; status: number; text: string; hex: string }
type KeyValue = { key: string; value: { stringValue?: string; intValue?: string | number; boolValue?: boolean } }
type OtlpSpan = { traceId: string; spanId: string; attributes?: KeyValue[] }
type OtlpLogRecord = { eventName?: string; attributes?: KeyValue[] }
type Traces = { resourceSpans: { scopeSpans: { spans: OtlpSpan[] }[] }[] }
type Logs = { resourceLogs: { scopeLogs: { logRecords: OtlpLogRecord[] }[] }[] }

const receiver = inject('otlpReceiverUrl')
const config = { logsEndpoint: `${receiver}/v1/logs`, tracesEndpoint: `${receiver}/v1/traces`, serviceName: 'browser-test' }
const nativeFetch = globalThis.fetch
let handle: TelemetryHandle | undefined

async function received(): Promise<Received[]> {
  return (await (await nativeFetch(`${receiver}/records`)).json()) as Received[]
}

function exported<T>(records: Received[], path: string): T[] {
  return records.filter((r) => r.path === path && r.contentType.startsWith('application/json')).map((r) => JSON.parse(r.text) as T)
}

const spans = (records: Received[]) => exported<Traces>(records, '/v1/traces').flatMap((b) => b.resourceSpans.flatMap((r) => r.scopeSpans.flatMap((s) => s.spans)))
const logRecords = (records: Received[]) => exported<Logs>(records, '/v1/logs').flatMap((b) => b.resourceLogs.flatMap((r) => r.scopeLogs.flatMap((s) => s.logRecords)))
const attributes = (item: { attributes?: KeyValue[] }) => Object.fromEntries((item.attributes ?? []).map(({ key, value }) => [key, value.stringValue ?? value.intValue ?? value.boolValue]))
const backendTraceHas = (records: Received[], ...hexIds: string[]) =>
  records.some((r) => r.path === '/v1/traces' && r.contentType.startsWith('application/x-protobuf') && hexIds.every((id) => r.hex.includes(id)))

async function settle(): Promise<void> {
  // The fetch instrumentation ends a span after it has read a clone of the response body.
  await new Promise((resolve) => setTimeout(resolve, 100))
}

async function stop(): Promise<void> {
  await handle?.shutdown().catch(() => undefined) // rejects after failed exports; the application never awaits it
  handle = undefined
}

afterEach(async () => {
  await nativeFetch(`${receiver}/status/200`, { method: 'POST' }) // first, so retried exports succeed and shutdown is quick
  await stop()
  trace.disable()
  context.disable()
  propagation.disable()
  logs.disable()
  await nativeFetch(`${receiver}/records`, { method: 'DELETE' })
  vi.restoreAllMocks()
})

const root = createRootRouteWithContext<RouterContext>()({ component: Outlet })
const failing = createRoute({
  getParentRoute: () => root,
  path: '/failing',
  component: function Failing(): never {
    throw new Error('boundary failure')
  },
})
const missing = createRoute({
  getParentRoute: () => root,
  path: '/missing',
  component: function Missing(): never {
    throw notFound()
  },
})

const routeTree = root.addChildren([failing, missing])

function mount(path: string): () => void {
  const queryClient = testQueryClient()
  const router = createRouter({ routeTree, context: { queryClient }, history: createMemoryHistory({ initialEntries: [path] }), ...routerDefaults })
  const container = document.body.appendChild(document.createElement('div'))
  const reactRoot = createRoot(container, { onCaughtError: reportCaughtError, onUncaughtError: reportCaughtError })
  reactRoot.render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return () => {
    reactRoot.unmount()
    container.remove()
  }
}

test('without a destination nothing starts, nothing is exported and the console still works', async () => {
  expect(initTelemetry(undefined)).toBeUndefined()
  expect(initTelemetry({ logsEndpoint: null, tracesEndpoint: null, serviceName: 'browser-test' })).toBeUndefined()
  expect(globalThis.fetch).toBe(nativeFetch)
  const errors = vi.spyOn(console, 'error')
  reportCaughtError(new Error('nowhere to go'), { componentStack: '' })
  expect(errors).toHaveBeenCalledWith(new Error('nowhere to go'))
  await fetch('/healthz')
  await new Promise((resolve) => setTimeout(resolve, 1500)) // longer than the logs batch delay
  expect(spans(await received())).toEqual([])
  expect(logRecords(await received())).toEqual([])
})

test('one span per API request, propagated to the backend, with sensitive parameters redacted', async () => {
  handle = initTelemetry(config)
  const response = await fetch('/healthz?code=SENTINEL-CODE&state=SENTINEL-STATE')
  expect(await response.json()).toEqual({ status: 'ok' })
  await settle()
  await stop()
  const healthz = spans(await received()).filter((s) => String(attributes(s)['url.full']).includes('/healthz'))
  expect(healthz).toHaveLength(1)
  expect(attributes(healthz[0])['url.full']).toMatch(/\/healthz\?code=REDACTED&state=REDACTED$/)
  expect(spans(await received()).some((s) => String(attributes(s)['url.full']).startsWith(receiver))).toBe(false)
  await expect.poll(async () => backendTraceHas(await received(), healthz[0].traceId, healthz[0].spanId), { timeout: 5000 }).toBe(true)
  expect((await received()).some((r) => r.text.includes('SENTINEL'))).toBe(false)
})

test('uncaught errors and unhandled rejections each produce one exception record', async () => {
  handle = initTelemetry(config)
  window.dispatchEvent(new ErrorEvent('error', { error: new TypeError('uncaught failure'), message: 'uncaught failure' }))
  const rejection = Promise.reject(new Error('unhandled rejection'))
  rejection.catch(() => undefined)
  window.dispatchEvent(new PromiseRejectionEvent('unhandledrejection', { promise: rejection, reason: new Error('unhandled rejection') }))
  await stop()
  const records = logRecords(await received())
  expect(records.map((r) => [r.eventName, attributes(r)['exception.type'], attributes(r)['exception.message']])).toEqual([
    ['exception', 'TypeError', 'uncaught failure'],
    ['exception', 'Error', 'unhandled rejection'],
  ])
  expect(records.every((r) => String(attributes(r)['exception.stacktrace']).includes('Error'))).toBe(true)
})

test('a boundary-caught error gives one record and still reaches the console', async () => {
  handle = initTelemetry(config)
  const errors = vi.spyOn(console, 'error')
  const unmount = mount('/failing')
  await expect.element(page.getByRole('status')).toHaveTextContent('Something went wrong.')
  unmount()
  await stop()
  const records = logRecords(await received())
  expect(records).toHaveLength(1)
  expect(attributes(records[0])).toMatchObject({ 'exception.type': 'Error', 'exception.message': 'boundary failure' })
  expect(String(attributes(records[0])['react.component_stack'])).toContain('Failing')
  expect(errors).toHaveBeenCalledWith(new Error('boundary failure'))
})

test('a notFound() thrown by a route component gives no record', async () => {
  handle = initTelemetry(config)
  const errors = vi.spyOn(console, 'error')
  const unmount = mount('/missing')
  await expect.element(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  unmount()
  await stop()
  expect(logRecords(await received())).toEqual([])
  expect(errors).not.toHaveBeenCalled()
})

test('a failing receiver leaves the application and the console working', async () => {
  await nativeFetch(`${receiver}/status/503`, { method: 'POST' })
  handle = initTelemetry(config)
  const log = vi.spyOn(console, 'log')
  reportCaughtError(new Error('reported while the receiver fails'), { componentStack: '' })
  await expect.poll(async () => (await received()).some((r) => r.path === '/v1/logs' && r.status === 503), { timeout: 5000 }).toBe(true)
  expect(await (await fetch('/healthz')).json()).toEqual({ status: 'ok' })
  console.log('still here')
  expect(log).toHaveBeenCalledWith('still here')
})

test('form values never reach an export', async () => {
  handle = initTelemetry(config)
  const name = `Form value ${crypto.randomUUID()}`
  await renderWithQuery(<PetsForm clientValidation={false} name={name} />)
  await page.getByLabelText('Lives').fill('3')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect.poll(async () => (await listOwners({ throwOnError: true })).data.some((owner) => owner.name === name)).toBe(true)
  await settle()
  await stop()
  const post = spans(await received()).find((s) => attributes(s)['http.request.method'] === 'POST')
  expect(post).toBeDefined()
  await expect.poll(async () => backendTraceHas(await received(), post!.traceId), { timeout: 5000 }).toBe(true)
  expect((await received()).some((r) => r.text.includes(name))).toBe(false)
})
```

- **Synthetic events:** dispatching `ErrorEvent` and `PromiseRejectionEvent` exercises the instrumentation's `window` listeners without Vitest counting an unhandled error (E5-19).
- **Global providers:** each signal SDK registers OpenTelemetry globals, which refuse a second registration; `afterEach` disables them so every test starts its own SDK.
- **Correlation:** the backend's span is protobuf, so the test finds the browser span's trace and span IDs in the hex of the backend's export; the backend's server span carries the browser span as its parent.

- [ ] **Step 4: Run them to see them fail**

Run: `pnpm --dir template/frontend exec vitest run src/telemetry`

Expected: FAIL. The `unit` project cannot resolve `./redact`; the browser file cannot resolve `./init`.

- [ ] **Step 5: Implement the four modules, the receiver and the wiring**

As the Interfaces block gives them.

- [ ] **Step 6: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run src/telemetry`

Expected: `Test Files  2 passed`. The contract backend's startup lines appear, as in SP3's runs.

- [ ] **Step 7: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass: ESLint (type-aware), Prettier, `tsr generate && tsc -b`, both Vitest projects with the telemetry tests, `check:api`, and `check:dev`, whose first-run test now reads `window.__RUNTIME_CONFIG__` through Vite.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: all three packaged suites pass; `vite build` in the image prints the expected classic-script warning (Task 7).

- [ ] **Step 8: Review the scope exclusion** (FE-49)

Read `template/frontend/package.json` and `src/telemetry/init.ts`: the only OpenTelemetry dependencies are `@opentelemetry/api`, `@opentelemetry/browser-sdk` and `@opentelemetry/browser-instrumentation`, and only the fetch and errors instrumentations are imported.

- [ ] **Step 9: Commit**

```bash
git add template/frontend/package.json template/frontend/pnpm-lock.yaml template/frontend/src/telemetry template/frontend/src/test/otlp-receiver.ts template/frontend/src/test/backend.ts template/frontend/src/main.tsx template/frontend/vitest.config.ts template/frontend/e2e/first-run.spec.ts
```

```bash
git commit -m "feat(telemetry): add browser logs and traces with boundary error reporting"
```

---

### Task 9: Packaged telemetry checks

**Decisions:** D5-03 (a destination change applies through `.env` and `docker compose up -d`, without a rebuild), D5-01 (the bounded flush inside the container), D0-10 (the stop finishes inside drain plus cleanup, below `stop_grace_period`), D4-04 (`.env` beside `compose.yaml` reaches the container through `env_file`), D4-08 (the pytest `packaged` suite runs in file order and each test leaves the service running and healthy).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-44 | Telemetry | Logs | Runtime configuration and credentials | Expose only public log-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-52 | Telemetry | Traces | Runtime configuration and credentials | Expose only public trace-delivery configuration at runtime so destination changes do not require rebuilding the published image. Keep private destination credentials out of browser configuration and document operator-managed reverse-proxy authentication where needed. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| BE-47 | Telemetry | Shared | Shutdown bounds | Use bounded export timeouts and bounded shutdown flushing. Verify that application shutdown completes within the documented shutdown budget when the destination is unavailable. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OpenTelemetry error handling](https://opentelemetry.io/docs/specs/otel/error-handling/) |
| PC-02 | Deployment | Container | External operator services | Operator-owned external identity providers, reverse proxies and telemetry destinations remain supported without becoming services in the generated deployment. |  |
| PC-03 | Deployment | Container | Shutdown | Run the settings-aware Uvicorn launcher as the container’s main process, without a separate worker or process supervisor. Use FastAPI lifespan to shut down the scheduler and application resources. Set an explicit Compose `stop_grace_period` that exceeds the configured application shutdown budget, including job completion and telemetry flushing; work exceeding that budget may be interrupted. | [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [Uvicorn shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |

PC-02 and PC-03 stay SP4's units; this task finishes their telemetry parts, which SP4's handoff left outstanding. PC-03's scheduler part remains SP6's.

**Files:**

- Modify: `template/backend/tests/packaged/test_packaged.py`

**Interfaces:**

- Consumes: the `compose` and `inspect` fixtures, `api`, `APP` and `UP` (SP4); `/runtime-config.js` (Task 7); the warning `telemetry shutdown ran out of time` (Task 3).
- Produces: one test, placed right after `test_an_intentional_stop_finishes_within_the_shutdown_budget`, which leaves the service as it found it: running, healthy, without telemetry.

- [ ] **Step 1: Write the test** in `template/backend/tests/packaged/test_packaged.py`

```python
BLACK_HOLE = "import socket, time; s = socket.socket(); s.bind(('127.0.0.1', 4318)); s.listen(64); time.sleep(3600)"


def runtime_config() -> dict:
    text = api("GET", "/runtime-config.js").text
    return json.loads(text.removeprefix("window.__RUNTIME_CONFIG__ = ").removesuffix(";\n"))


def test_telemetry_settings_apply_on_recreate_and_flush_within_the_budget(compose, inspect):
    env_file = APP / ".env"
    saved = env_file.read_bytes() if env_file.exists() else None
    image = inspect("{{.Image}}")
    budget = float(compose("exec", "-T", "app", "python", "-c", "from app.settings import get_settings; s = get_settings(); print(s.shutdown_drain_timeout + s.shutdown_cleanup_timeout)"))
    try:
        env_file.write_text(
            "FRONTEND_OTEL_TRACES_ENDPOINT=https://otel.example.test/v1/traces\n"
            "OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318\n"
            "OTEL_EXPORTER_OTLP_TIMEOUT=30\n",
            encoding="utf-8",
        )
        compose(*UP)
        assert inspect("{{.Image}}") == image
        assert runtime_config()["telemetry"]["tracesEndpoint"] == "https://otel.example.test/v1/traces"
        compose("exec", "--detach", "app", "python", "-c", BLACK_HOLE)
        assert api("GET", "/healthz").json() == {"status": "ok"}
        started = time.monotonic()
        compose("stop")
        assert time.monotonic() - started < budget
        assert inspect("{{.State.Status}} {{.State.ExitCode}}") == "exited 0"
        assert "telemetry shutdown ran out of time" in compose("logs", "--no-log-prefix", "app")
    finally:
        if saved is None:
            env_file.unlink(missing_ok=True)
        else:
            env_file.write_bytes(saved)
    compose(*UP)
    assert runtime_config()["telemetry"]["tracesEndpoint"] != "https://otel.example.test/v1/traces"
```

- **No rebuild:** the container is recreated from the same image ID, and `/runtime-config.js` changes (FE-44, FE-52).
- **The black hole:** a listener started inside the container with `docker compose exec --detach` (E5-24) on `127.0.0.1:4318` accepts and never answers, so every export hangs; the metric reader's final export at shutdown always has data, so the reserve always runs out and logs its warning (E5-08).
- **The budget:** with a 30 s export timeout, only the bounded flush keeps `stop` under the 25 s budget, which D0-10 keeps under the 30 s `stop_grace_period`.
- **A developer's own `.env`** beside `compose.yaml` is restored byte for byte.

- [ ] **Step 2: Run the packaged checks**

Run: `task --dir template image:check`

Expected: Playwright `5 passed`, the contract tests passing, then pytest `10 passed`, with the new test taking about 15 s; the deferred `down --volumes` cleans up.

- [ ] **Step 3: Run the template checks**

Run: `task --dir template check`

Expected: all pass; the packaged suite is deselected.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 4: Commit**

```bash
git add template/backend/tests/packaged/test_packaged.py
```

```bash
git commit -m "test(image): verify telemetry settings apply on recreate and flush within the stop budget"
```

---

### Task 10: Telemetry documentation

**Decisions:** D5-08 (the README's Traces, Metrics, Logs, Browser and dependency-update content), D5-02 (the scrape path and the single-process constraint beside it), D5-03 (applying changes with `docker compose up -d`), D3-15 (`README.md` and `AGENTS.md.tmpl` structure), D4-07 (`## Deployment` stays as SP4 wrote it), D8-05 (the frontend's single npm Dependabot group, which SP8 creates).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-32 | Telemetry | Traces | README configuration | In the application README, describe destination and authentication configuration, applying changes with `docker compose up -d`, and verifying receipt of a request trace. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [OTLP configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) |
| BE-36 | Telemetry | Metrics | README configuration | In the application README, describe OTLP destination/authentication configuration and Prometheus scraping configuration, required network access, applying changes and verifying receipt. Explain avoiding duplicate ingestion when both delivery methods are enabled. | [Python exporters](https://opentelemetry.io/docs/languages/python/exporters/) · [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) · [FastAPI integration](https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/) |
| BE-38 | Telemetry | Metrics | Process constraint | The Python OpenTelemetry Prometheus exporter does not support multiprocessing: retain the single-process Uvicorn server and identify this exporter constraint alongside its configuration. | [Prometheus reader and limitations](https://opentelemetry-python.readthedocs.io/en/latest/exporter/prometheus/prometheus.html) |
| BE-42 | Telemetry | Logs | README operation | In the application README, describe `docker compose logs`, OTLP destination/authentication configuration, applying changes and verifying receipt. Explain avoiding duplicate ingestion from simultaneous container collection and application export. | [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) · [Python signal status](https://opentelemetry.io/docs/languages/python/) · [Container logs](https://docs.docker.com/engine/logging/) |
| BE-44 | Telemetry | Logs | Dependency updates | Account for the evolving OpenTelemetry Python logs integration when updating dependencies. | [Python signal status](https://opentelemetry.io/docs/languages/python/) · [Python logging integration](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) |
| FE-45 | Telemetry | Logs | README configuration | In the application README, document receiver reachability, CORS, CSP, applying delivery-configuration changes and verifying receipt. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-48 | Telemetry | Logs | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-53 | Telemetry | Traces | README configuration | In the application README, document receiver reachability, CORS, CSP, applying delivery-configuration changes and verifying receipt. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-56 | Telemetry | Traces | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |

**Files:**

- Modify: `template/README.md`, `template/AGENTS.md.tmpl` (never hard-wrapped)

**Interfaces:**

- Consumes: every name and behaviour from Tasks 1–9; SP2's `## Configuration` with `### Shutdown budget`; SP4's `## Deployment` and `## Production image`; SP3's `## Updating toolchain versions`.
- Produces: README `## Telemetry` with `### Traces`, `### Metrics`, `### Logs`, `### Browser telemetry` and `### Updating telemetry dependencies`; `AGENTS.md.tmpl` `## Telemetry`.

- [ ] **Step 1: Write `## Telemetry`** between `## Deployment` and `## Updating toolchain versions`

1. **Introduction:** nothing is exported until it is configured, and no collector ships with the application: point it at your own OpenTelemetry Collector or any OTLP-compatible backend (PC-02, BE-31). Telemetry uses the standard `OTEL_*` variables plus two `FRONTEND_OTEL_*` ones, read from the process environment: in a deployment put them in `.env` beside `compose.yaml` and run `docker compose up -d`, which recreates the container from the same image; in development put them in `backend/.env`, which the application loads into its environment at startup, or export them in the shell, which wins over `backend/.env`. An invalid value stops startup and names the variable; an unknown exporter name is ignored with a warning.
2. **`### Traces`** (BE-32): a table of `OTEL_TRACES_EXPORTER` (default `otlp`; `none` turns traces off), `OTEL_EXPORTER_OTLP_ENDPOINT` (base URL, for example `https://collector.example.com:4318`; `/v1/traces` is appended) or `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (the full URL, used as is), `OTEL_EXPORTER_OTLP_HEADERS` or `OTEL_EXPORTER_OTLP_TRACES_HEADERS` (authentication, `name=value` pairs separated by commas with URL-encoded values, for example `authorization=Bearer%20<token>`), `OTEL_EXPORTER_OTLP_TIMEOUT` or `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT` (seconds, as the Python SDK reads them, not milliseconds; default 5) and `OTEL_SERVICE_NAME` (default `spa-template-app`). The protocol is OTLP over HTTP with protobuf. Traces need an endpoint: `otlp` alone does nothing. Verification: send a request (`curl http://<host>:8000/healthz`), find its access line in `docker compose logs app`, copy its `trace_id`, and search for that trace in the backend.
3. **`### Metrics`** (BE-36, BE-38): OTLP with `OTEL_METRICS_EXPORTER=otlp` and the endpoint, headers and timeout variables (their `_METRICS_` forms for this signal only), exported every 60 seconds (`OTEL_METRIC_EXPORT_INTERVAL`, in milliseconds). Prometheus with `OTEL_METRICS_EXPORTER=prometheus` (or `otlp,prometheus`): scrape `http://<host>:8000/metrics`, Prometheus's default path; the application redirects it to `/metrics/`, and Prometheus follows the redirect, because its `follow_redirects` defaults to `true`. The scraper needs network access to the published port 8000; to keep `/metrics/` private, do not route it through the public reverse proxy, or publish the port on `127.0.0.1` only (SP4's `### Running it`). The single-process constraint, stated here: the OpenTelemetry Prometheus exporter does not support multiprocessing, so the launcher runs exactly one Uvicorn process; do not add workers. Duplicate ingestion: with both on into the same backend every series arrives twice; send them to different backends or turn one off. Verification: `curl http://<host>:8000/metrics/` lists `http_server_duration_milliseconds_count`, and the OTLP backend shows `http.server.duration`.
4. **`### Logs`** (BE-42): the container always writes JSON lines to stdout, read with `docker compose logs app` (`-f` to follow); a line written during a request carries `trace_id`, `span_id` and `trace_flags`. OTLP logs with `OTEL_LOGS_EXPORTER=otlp` and the endpoint, headers and timeout variables: application, Uvicorn and library records are exported once each, structlog fields become attributes, and exceptions carry `exception.type`, `exception.message` and `exception.stacktrace`; OpenTelemetry's own error messages stay on stdout. Duplicate ingestion: collecting the container's output (a Docker logging driver or an agent) and exporting OTLP logs into the same backend stores every event twice; choose one, or deduplicate in the pipeline. Verification: after a request, find its records in the backend by the trace ID from `docker compose logs app`.
5. **`### Browser telemetry`** (FE-45, FE-53, FE-44, FE-52): `FRONTEND_OTEL_LOGS_ENDPOINT` and `FRONTEND_OTEL_TRACES_ENDPOINT` are full OTLP/HTTP URLs (for example `https://otel.example.com/v1/traces`), each turning on one signal independently. The browser gets exactly these two values and the service name from `/runtime-config.js`, which is never cached, so a change takes effect on the next page load after `docker compose up -d`, with no rebuild. The receiver must be reachable from users' browsers, not only from the Docker host. It must allow the application's origin through CORS for `POST` with a `Content-Type` header (browsers send a preflight `OPTIONS`). A Content-Security-Policy must list the receiver's origin in `connect-src`. Credentials never go in these URLs or anywhere the browser can read them (a URL with a user name or password stops startup): if the receiver needs authentication, put an operator-managed reverse proxy in front of it that adds the credentials. Verification: open the page, watch the browser's network panel for `POST …/v1/traces` after API requests and `…/v1/logs` after errors, and find the spans in the backend; a browser request and the backend request it caused share one trace ID. There are no browser metrics, by design (FE-49).
6. **`### Updating telemetry dependencies`** (BE-44, FE-48, FE-56): the Python logs support is still evolving (its SDK classes live under `opentelemetry.sdk._logs`, and the logging handler has moved to `opentelemetry-instrumentation-logging`), so read the opentelemetry-python and opentelemetry-python-contrib release notes before updating, then run `task check`, which includes the telemetry tests in `backend/tests/telemetry/`, and `task image:check`. When a release of `opentelemetry-instrumentation-sqlalchemy` declares support for the SQLAlchemy in use, remove `skip_dep_check=True` from `backend/app/telemetry/setup.py` (BE-45). The browser packages are pre-1.0, so any minor release may break them: they arrive in the frontend's single npm Dependabot group, where `task check` (the browser tests) and `task image:check` gate them; keep `@opentelemetry/api` inside the browser packages' peer range (1.10 today).

- [ ] **Step 2: Write the agent section**

In `template/AGENTS.md.tmpl`, after `## Production image`, add `## Telemetry`:

- Log with structlog and keyword fields (`log.info("owner created", owner_id=owner.id)`); fields become OTLP attributes. Bind request-scoped fields with `structlog.contextvars.bind_contextvars`; they are cleared at the start of every request.
- Never log credentials, tokens, cookies or form values. A new sensitive query parameter goes into both `SENSITIVE_QUERY_PARAMETERS` lists, in `backend/app/logging.py` and `frontend/src/telemetry/redact.ts`.
- Errors caught by React or router boundaries are reported by `reportCaughtError`; error components must not report or log them again.
- Frontend metrics are out of scope by design: add no metrics SDK, metric exporter or web-vitals instrumentation.

- [ ] **Step 3: Review both files**

Read each against Steps 1 and 2 and D5-08; every item must be present, with each paragraph and list item on one line.

Run: `task test`

Expected: all pass, `2 deselected`; the rendered README and `AGENTS.md` show the substituted slug and no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 4: Commit**

```bash
git add template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "docs: explain telemetry configuration, verification and updates"
```

---

### Task 11: SP5 acceptance and handoff

**Decisions:** D0-11 (acceptance through `task verify` and `task verify:image` in initialized output, and the handoff), D1-08 (`task verify` runs `setup` and `check`), D4-08 (`task verify:image` runs `setup` and `image:check`).

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 2: Run both acceptance gates**

Run: `task verify`

Expected: `1 passed`. The streamed output shows, in the application initialized with the maximum-length, non-ASCII identifiers, the backend suite with `tests/telemetry/` and `test_redaction.py`, both Vitest projects with `src/telemetry/`, `check:api` with no diff and `check:dev`.

Run: `task verify:image`

Expected: `1 passed`, with Playwright `5 passed`, the contract tests and pytest `10 passed` against the initialized application's image.

- [ ] **Step 3: Run the packaged checks in the template checkout**

Run: `task --dir template image:check`

Expected: as in Task 9 Step 2.

- [ ] **Step 4: Check discovery**

Run: `task --dir template --list`

Expected: exactly SP4's list; SP5 adds no task (CI-14).

- [ ] **Step 5: Review the dependencies and the single process** (BE-45, BE-38)

Read `backend/pyproject.toml` against BE-45 (the SQLAlchemy instrumentation without an extra, SQLAlchemy with its `asyncio` extra) and `backend/app/launcher.py` against BE-38, as design §7's review row asks.

- [ ] **Step 6: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–4, the review in Step 5, Task 6 Step 3, Task 7 Step 5 and Task 8 Step 1, with its observed result line, the operating system, and the Docker engine and CPU architecture.
  - **Completed from earlier handoffs:** the telemetry part of PC-03 (the packaged stop with a hung destination finishes inside the budget, Task 9) and of PC-02 (telemetry destinations are configurable and stay outside the deployment).
  - **Outstanding verification, each with its consequence:**
    - **BE-25 and FE-41 in real authentication flows:** redaction is verified with synthetic `code`, `state` and token parameters on the access log, the outbound request log, server and client spans and browser spans. The OIDC flows arrive with SP7, whose sentinel scans complete the check (BE-55).
    - **FE-48 and FE-56, the Dependabot gate:** the README describes it, but the npm group and CI that run the frontend tests and `image:check` on each update arrive with SP8 (D8-05).
    - **PC-03, the scheduler:** the stop budget is verified with telemetry flushing, but no scheduler runs in the lifespan until SP6.
    - **IC-01 and the second architecture:** only the contributor's operating system and the native architecture were exercised; Linux and the other architecture run in CI from SP8.

## Interfaces for later sub-projects

These names are fixed; SP6–SP8 plans reuse them exactly.

- **Core logging:** `app.logging.SENSITIVE_QUERY_PARAMETERS`, `redact_query(query)`, `redact_url(url)`; `configure_logging` installs the redacting filters on `uvicorn.access` (argument 2) and `httpx2` (argument 1). SP7 adds a new sensitive parameter to this set and to `frontend/src/telemetry/redact.ts`'s.
- **Project:** `app.project.PROJECT_SLUG` (sentinel `spa-template-app`).
- **Telemetry package** (`backend/app/telemetry/`): `settings.Signal` and `settings.TelemetrySettings` (environment only; `exporters`, `otlp_active`, `prometheus_active`, `otlp_timeout`, `runtime_config`); `setup.Telemetry` on `app.state.telemetry`, `setup.setup_telemetry(app, settings, engine, http_client)`, `setup.telemetry_lifespan(app)`, `setup.shutdown_providers(providers, deadline)`, `setup.redact_span_urls`, `setup.server_request_hook`, `setup.client_request_hook`; `logging.add_trace_context` (which `create_app` passes to `configure_logging(level, stream=None, *, processors=())`), `logging.otlp_record`, `logging.RequestContextMiddleware`, and the root handler named `otlp`; `routes.router` with `GET /runtime-config.js`. Log events: `telemetry shutdown ran out of time` (warning, with `unfinished`), `telemetry shutdown failed`, `unknown OpenTelemetry exporter ignored`.
- **Lifespan composition (D0-10):** `telemetry_lifespan` is entered first in SP2's `AsyncExitStack`, before the outbound client; SP6 enters the scheduler after the client. On exit telemetry undoes its instrumentation, then gives its three providers' shutdowns `min(shutdown_deadline, now + (shutdown_deadline − work_deadline))`. Anything logged before that point, SP6's over-budget warning included, is exported when logs are on.
- **HTTP:** `GET /runtime-config.js` (always present with telemetry; `window.__RUNTIME_CONFIG__ = {"telemetry": {...}};`); `/metrics/` (only when `prometheus` is configured; `/metrics` redirects to it).
- **Settings:** `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER`, `OTEL_EXPORTER_OTLP_ENDPOINT` and its `_TRACES_`, `_METRICS_` and `_LOGS_` forms, the matching `…_HEADERS` and `…_TIMEOUT` variables, `OTEL_SERVICE_NAME`, `FRONTEND_OTEL_LOGS_ENDPOINT`, `FRONTEND_OTEL_TRACES_ENDPOINT`. SP7's `compose.auth.yaml` gives `app` the two `FRONTEND_OTEL_*` values.
- **Backend test fixtures:** in `backend/tests/conftest.py`, `otlp_receiver` (an `OtlpReceiver` with `url`, `requests`, `env(*signals)`, `paths()`, `spans()`, `log_records()`, `metric_names()`, `attributes(...)`) and `black_hole`; `isolated_environment` strips `OTEL_*` and `FRONTEND_OTEL_*`. In `backend/tests/telemetry/conftest.py`, `telemetry_apps` (`build(*routers, **env)`, `lines()`) and `upstream`. SP7's in-process sentinel scan combines SP2's `logs` with `otlp_receiver.env("traces", "logs")`.
- **Frontend:** `src/telemetry/init.ts` (`initTelemetry`, `TelemetryConfig`, `TelemetryHandle`, `Window.__RUNTIME_CONFIG__`), `redact.ts` (`SENSITIVE_QUERY_PARAMETERS`, `redactUrl`), `report.ts` (`reportCaughtError`), `start.ts`; `main.tsx`'s first import and `createRoot` options. `src/test/otlp-receiver.ts`: the `browser` project's `globalSetup` entry, `ProvidedContext.otlpReceiverUrl`, `startOtlpReceiver(port)` for SP7's Playwright receiver, and `GET`/`DELETE /records` and `POST /status/<code>`. The contract backend exports its traces to that receiver.
- **Packaged suite:** `test_telemetry_settings_apply_on_recreate_and_flush_within_the_budget` follows SP4's stop test; pytest's packaged count is 10. SP6's `scheduler stopped` assertion stays in SP4's stop test.
- **Dependencies for SP8:** the Python packages Task 2 adds to `backend/pyproject.toml`; npm packages `@opentelemetry/api`, `@opentelemetry/browser-sdk`, `@opentelemetry/browser-instrumentation`, which belong in the npm group with `@opentelemetry/api` kept inside the browser packages' peer range.
- **Documentation:** README `## Telemetry` (`### Traces`, `### Metrics`, `### Logs`, `### Browser telemetry`, `### Updating telemetry dependencies`); `AGENTS.md.tmpl` `## Telemetry`.

## Evidence

The design's evidence entries E5-01, E5-02, E5-03, E5-04, E5-05 and E5-06, and the earlier plans' E2-04, E2-15, E2-16, E3-21, E3-28 and E4-31, are cited above without re-verification, except where an entry below corrects one. The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS (arm64) with CPython 3.15.0, uv 0.13.1, `opentelemetry-api`, `-sdk`, `-proto` and `-exporter-otlp-proto-http` 1.45.2, the `0.66b2` instrumentations and `opentelemetry-exporter-prometheus`, `prometheus-client` 0.26.0, FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, SQLAlchemy 2.1.9, httpx2 2.16.2, structlog 26.1.0, pydantic-settings 2.16.3, Ruff 0.17.6 and ty 0.0.112; and Node.js 26.13.0, pnpm 12.23.0, `@opentelemetry/api` 1.10.0, `@opentelemetry/browser-sdk` 0.9.1, `@opentelemetry/browser-instrumentation` 0.12.1, React 19.3.1, `@tanstack/react-router` 1.170.46, Vite 8.3.8, Vitest 5.1.2 and Playwright 1.65.1 (Chromium 159). Probes ran in throwaway projects. The versions are observations, not pins (D0-12).

**E5-07** The Python OTLP/HTTP exporters.

- **Source,** `opentelemetry/exporter/otlp/proto/http/trace_exporter/__init__.py`: `__init__(self, endpoint: str | None = None, …, headers: Mapping[str, str] | None = None, timeout: float | None = None, …)`, documented "timeout: Timeout in seconds for each export request."; `self._endpoint = endpoint or _resolve_endpoint(OTEL_EXPORTER_OTLP_TRACES_ENDPOINT, DEFAULT_TRACES_EXPORT_PATH)`; `timeout=timeout if timeout is not None else _resolve_timeout(OTEL_EXPORTER_OTLP_TRACES_TIMEOUT)`; `headers=_resolve_headers(headers, OTEL_EXPORTER_OTLP_TRACES_HEADERS)`. The metric and log exporters do the same with their own variables (`metric_exporter/__init__.py` line 216, `_log_exporter/__init__.py` line 161).
- **Source,** `…/proto/http/_common/__init__.py`: `_resolve_endpoint` returns a per-signal variable as is, else `f"{base_endpoint.removesuffix('/')}/{default_path}"` with `_DEFAULT_ENDPOINT = "http://localhost:4318"`; `_resolve_timeout` reads `os.environ.get(timeout_env_var) or os.environ.get(OTEL_EXPORTER_OTLP_TIMEOUT) or _DEFAULT_TIMEOUT` as a `float`; `_resolve_headers` uses `parse_env_headers(…, liberal=True)`. Every variable comes from `os.environ`; nothing reads a `.env` file. The request headers include `"Content-Type": "application/x-protobuf"`.
- **Docs,** `opentelemetry.sdk.environment_variables`: "The OTEL_EXPORTER_OTLP_TIMEOUT is the maximum time (in seconds) the OTLP exporter will wait for each batch export. Default: 10". The specification gives only "Default: 10s" (E5-02) and types the variable as a timeout, which its other variables give in milliseconds.
- **Source,** `opentelemetry/exporter/otlp/common/http.py`: `_MAX_RETRIES = 6`; 429, 502, 503, 504 and connection errors are retried with exponential backoff inside `deadline = time.time() + self._timeout`; a shutdown sets an event that aborts the retries; failures log "Failed to export %s batch due to timeout, max retries or shutdown." on the exporter module's logger, under `opentelemetry.`.
- **Probe:** `parse_env_headers("Authorization=Bearer%20abc,x-tenant=acme", liberal=True)` returned `{'authorization': 'Bearer abc', 'x-tenant': 'acme'}`.

**E5-08** Flushing and shutting down the SDK's providers, and what bounds them.

- **Source,** `opentelemetry/sdk/_shared_internal/__init__.py`, `BatchProcessor.force_flush(self, timeout_millis=None)`: "# TODO: Fix force flush so the timeout is used https://github.com/open-telemetry/opentelemetry-python/issues/4568.", followed by a blocking `self._export(BatchExportStrategy.EXPORT_ALL)` under `self._export_lock`; it returns `False` once `_shutdown` is set. `BatchProcessor.shutdown(timeout_millis=30000)` sets `_shutdown = True`, wakes the worker and joins it for at most the timeout; the worker's last act is `self._export(BatchExportStrategy.EXPORT_ALL)`.
- **Source:** `BatchSpanProcessor.shutdown(self)` calls `self._batch_processor.shutdown()` with no timeout; `TracerProvider.shutdown(self) -> None` and `LoggerProvider.shutdown(self) -> None` take none; `MeterProvider.shutdown(self, timeout_millis: float = 30_000)` raises `Exception("MeterProvider.shutdown failed because the following metric readers failed during shutdown: …")` when a reader runs out of time. All three providers take `shutdown_on_exit: bool = True`, which registers `atexit` shutdown.
- **Source:** `opentelemetry.instrumentation.logging.handler.LoggingHandler.flush` runs `threading.Thread(target=self._logger_provider.force_flush)`; CPython 3.15's `logging.shutdown()` calls `h.flush()` on every live handler at exit unless it has `flushOnClose = False`.
- **Probe,** a Uvicorn subprocess exporting all three signals to a socket that listens and never accepts, with a 30 s exporter timeout and SIGINT after five requests: with `force_flush` then `shutdown` on daemon threads joined against a 5 s deadline, the lifespan printed "PROBE telemetry shutdown took 5.01s, unfinished=3" but the process reported "exit 0 after 54.62s"; with `shutdown` alone it printed "PROBE telemetry shutdown took 5.00s, unfinished=3" and "exit 0 after 5.28s".
- **Probe,** a healthy receiver: `shutdown` alone delivered the spans, logs and metrics produced before it.

**E5-09** Instrumentors are process-wide; SQLAlchemy 2.1.

- **Source,** `opentelemetry/instrumentation/instrumentor.py`: `def __new__(cls, *args, **kwargs): if cls._instance is None: cls._instance = object.__new__(cls)`; `instrument()` begins `if self._is_instrumented_by_opentelemetry: _LOG.warning("Attempting to instrument while already instrumented"); return None` and pops `skip_dep_check`.
- **Source,** `opentelemetry/instrumentation/sqlalchemy/__init__.py`: `_instrument` wraps `sqlalchemy.create_engine`, `sqlalchemy.engine.create_engine`, `sqlalchemy.engine.create.create_engine`, `Engine.connect` and `sqlalchemy.ext.asyncio.create_async_engine` with this call's tracer, and returns `EngineTracer(...)` for `engine=`; `_uninstrument` unwraps them and calls `EngineTracer.remove_all_event_listeners()`. `package.py`: `_instruments = ("sqlalchemy >= 1.0.0, < 2.1.0",)`.
- **Probe:** with SQLAlchemy 2.1.9, `instrument(engine=…)` without `skip_dep_check` logged "SQLAlchemyInstrumentor only instruments "sqlalchemy >= 1.0.0, < 2.1.0", but currently installed version ("sqlalchemy 2.1.9") falls outside of that range, so nothing can be instrumented." and produced no spans; with `skip_dep_check=True` it returned an `EngineTracer` and produced `['connect', 'select']`; a second `instrument()` for a new engine logged "Attempting to instrument while already instrumented" and returned `None`.

**E5-10** FastAPI and HTTPX instrumentation, and where URLs land.

- **Source,** `opentelemetry/instrumentation/fastapi/__init__.py`: `instrument_app(app, server_request_hook=None, client_request_hook=None, client_response_hook=None, tracer_provider=None, meter_provider=None, excluded_urls=None, http_capture_headers_server_request=None, …, exclude_spans=None)` replaces `app.build_middleware_stack`, which Starlette calls when the application first runs; `uninstrument_app(app)` restores it, rebuilds `app.middleware_stack` and restores `BackgroundTask.__call__`. The ASGI middleware calls `self.server_request_hook(current_span, scope)` after the span starts with its attributes.
- **Source,** `opentelemetry/instrumentation/httpx/__init__.py`: "For `httpx2` clients, use `HTTPX2ClientInstrumentor.instrument_client`"; `instrument_client(cls, client, tracer_provider=None, meter_provider=None, request_hook=None, response_hook=None)` wraps the client's own transport and mounts; for `handle_async_request` it passes only `async_request_hook`, which is set only when `iscoroutinefunction(request_hook)`; `uninstrument_client(client)` is a static method. `package.py`: `_instruments_httpx2 = ("httpx2 >= 2.0.0",)`. PyPI 0.66b2 metadata: `httpx2>=2.0.0; extra == "instruments-any"`. The PyPI project `opentelemetry-instrumentation-httpx2` is a 0.0.0 placeholder ("Add your description here").
- **Source,** `opentelemetry/instrumentation/_semconv.py`: without `OTEL_SEMCONV_STABILITY_OPT_IN` the HTTP mode is `_StabilityMode.DEFAULT` (the old conventions); `_set_http_url` writes `http.url` (old) or `url.full` (new); `_set_http_target` writes `http.target` (old) or `url.path` and `url.query` (new). The ASGI middleware builds `http.url` with `"?" + urllib.parse.unquote(query_string)`. The built-in `redact_url` only covers `PARAMS_TO_REDACT = ["AWSAccessKeyId", "Signature", "sig", "X-Goog-Signature"]` and user information.
- **Probe,** both hooks calling Task 3's `redact_span_urls`: `CLIENT GET {'http.url': 'http://127.0.0.1:57855/token?code=REDACTED&client_secret=REDACTED&keep=1'}`, `SERVER GET /auth/callback {'http.url': 'http://testserver/auth/callback?code=REDACTED&state=REDACTED&keep=yes', 'http.target': '/auth/callback'}`, "sentinel in any attribute: False".

**E5-11** The logging instrumentation and its handler, 0.66b2.

- **Source,** `opentelemetry/instrumentation/logging/__init__.py`: "Trace context injection is opt-in. Pass ``inject_trace_context=True`` to add ``otelSpanID``, ``otelTraceID``, ``otelTraceSampled``, and ``otelServiceName`` to every log record without changing the logging format"; `inject_context = set_logging_format or kwargs.get("inject_trace_context", False)`; `record.otelTraceSampled = ctx.trace_flags.sampled`; unless `enable_log_auto_instrumentation` is false (its default comes from `OTEL_PYTHON_LOG_AUTO_INSTRUMENTATION`, `"true"`), it calls `_setup_logging_handler(logger_provider=get_logger_provider(), …)`, which adds a handler for the global provider to the root logger.
- **Source,** `opentelemetry/sdk/_logs/_internal/__init__.py`: the SDK's `LoggingHandler.__init__` warns "`LoggingHandler` in `opentelemetry-sdk` is deprecated. Use the handler from `opentelemetry-instrumentation-logging` instead."
- **Source,** `opentelemetry/instrumentation/logging/handler.py`: `LoggingHandler(level=logging.NOTSET, logger_provider=None, log_code_attributes=False)`; attributes are `vars(record)` minus the standard `LogRecord` names; with `exc_info` it adds `exception.type`, `exception.message` (`value.args[0]`) and `exception.stacktrace`; the body is `record.getMessage()`; it emits through `get_logger(record.name, logger_provider=…)` with `context=get_current()`.
- **Source,** `opentelemetry/instrumentation/utils.py`: the public `is_instrumentation_enabled()` and `suppress_instrumentation()`; the batch processors run each export under `attach(set_value(_SUPPRESS_INSTRUMENTATION_KEY, True))`.

**E5-12** structlog records and Python 3.15 filters.

- **Source,** `structlog/stdlib.py`: `wrap_for_formatter` returns `(event_dict,), {"extra": {"_logger": logger, "_name": name}}`, so a structlog record's `msg` is the event dict, `exc_info` included; `ProcessorFormatter.format` begins "Make a shallow copy of the record to let other handlers/formatters process the original one".
- **Source,** CPython 3.15 `logging/__init__.py`: `Handler.handle` does `rv = self.filter(record); if isinstance(rv, LogRecord): record = rv`, and `Logger.handle` applies logger filters before `callHandlers`.
- **Probe,** Task 5's mapping: `log 'sync start' INFO … {'structlog.name': 'Ada', 'owner_id': '3', 'marker': 'd1'}` and `log 'operation failed' ERROR … {'attempt': '2', 'exception.type': 'RuntimeError', 'exception.message': 'database unavailable', 'exception.stacktrace': 'Traceback (most recent call last):…'}`; no `opentelemetry` record was exported.
- **Probe:** `structlog.testing.capture_logs()` returned `[{'variable': 'OTEL_TRACES_EXPORTER', 'value': 'zipkin', 'event': 'unknown OpenTelemetry exporter ignored', 'log_level': 'warning'}]`.

**E5-13** Trace fields in container output.

- **Spec** (https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/): `trace_id` and `span_id` lowercase hex, and "trace_flags" "formatted according to W3C traceflags format"; "All 3 fields are optional".
- **Probe:** the SDK's propagated header was `traceparent: 00-f756d7b0a4ad014e74b4e9b37fa9141e-029cf5d5ac3da7c8-03`, and the stdout line `{… 'trace_id': '58dd4fe26396884988463ea9da37162e', 'span_id': '97c74d387fc23377', 'trace_flags': '03'}`.
- **Probe,** a real Uvicorn server: the access line was `{"event": "127.0.0.1:58066 - \"GET /t HTTP/1.1\" 200", "logger": "uvicorn.access", "trace_id": "87c48af8187ea447b490a210211bad53", …}`, the same trace ID the handler returned.

**E5-14** Prometheus.

- **Source,** `opentelemetry/exporter/prometheus/__init__.py`: `PrometheusMetricReader(disable_target_info=False, prefix="", scope_info_enabled=True, *, resource_attribute_filter=None, registry: CollectorRegistry = REGISTRY, cardinality_limits=None)`, which registers its collector on `registry`; `shutdown` unregisters it. `prometheus_client.make_asgi_app(registry=REGISTRY, disable_compression=False)`.
- **Docs** (https://prometheus.github.io/client_python/exporting/http/fastapi-gunicorn/, updated Oct 15, 2026): "add_route serves the metrics at exactly /metrics. Alternatively, the app can be mounted with app.mount("/metrics", metrics_app). A mount is a path prefix, so FastAPI serves the metrics at /metrics/ and redirects requests for /metrics there with a 307 Temporary Redirect." and "Using make_asgi_app() with add_route requires a prometheus_client release newer than 0.26.0. On 0.26.0 and earlier, add_route fails with a TypeError, so use app.mount("/metrics", metrics_app) instead." PyPI's latest `prometheus-client` is 0.26.0 (2026-07-24).
- **Probe,** a mount plus SP4's frontend router: `/metrics` gave 307 to `/metrics/` for a Prometheus and a browser `Accept`; `/metrics/` gave 200 (`application/openmetrics-text…` and `text/plain; version=0.0.4…`); `add_route` gave 500 with `TypeError … missing 2 required positional arguments: 'receive' and 'send'`.
- **Probe,** one meter provider with an in-memory and a Prometheus reader: OTLP names `['http.server.active_requests', 'http.server.duration', 'http.server.response.size']`, Prometheus series `http_server_active_requests`, `http_server_duration_milliseconds_*`, `http_server_response_size_bytes_*`.

**E5-15** Resource naming and the settings' parsing.

- **Spec** (https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): "If `service.name` is also provided in `OTEL_RESOURCE_ATTRIBUTES`, then `OTEL_SERVICE_NAME` takes precedence."; "The SDK MUST interpret an empty value of an environment variable the same way as when the variable is unset."; for unknown enum values "the implementation MUST generate a warning and gracefully ignore the setting".
- **Probe:** with `OTEL_SERVICE_NAME=from-env`, `Resource.create({"service.name": "slug"})` gave `slug` and `Resource.create()` gave `from-env`.
- **Source,** pydantic-settings: "_env_ignore_empty: Ignore environment variables where the value is an empty string. Default to `False`."
- **Probe,** Task 2's settings shape: empty variables gave the defaults; `FRONTEND_OTEL_TRACES_ENDPOINT` with `user:secret@` was rejected "Value error, must not carry credentials", `/v1/traces` "Input should be a valid URL, relative URL without a base", `ftp://…` "URL scheme should be 'http' or 'https'"; `https://otel.example.test` became `https://otel.example.test/`; `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT=soon` was rejected at `('OTEL_EXPORTER_OTLP_TRACES_TIMEOUT',)`.

**E5-16** Correlation under concurrency.

- **Probe,** fifty concurrent `TestClient` requests from 16 threads across a `def` and an `async def` route, each binding a marker with `structlog.contextvars`: "concurrency: results 50 crossed 0 distinct traces 50"; the outbound call carried `traceparent` with the server span's trace ID, and the trace held the `GET /test/upstream` server span, its `http send` spans, the client `GET` span and SQLAlchemy's `connect` and `select`.

**E5-17** SQLAlchemy's `asyncio` extra added to an existing requirement.

- **Probe:** with `dependencies` holding `"sqlalchemy>=2.1.9"` from `uv add sqlalchemy` (`+ sqlalchemy==2.1.9`), `uv add "sqlalchemy[asyncio]"` installed `+ greenlet==3.5.6` and rewrote that requirement in place as `"sqlalchemy[asyncio]>=2.1.9"`, keeping its specifier; `uv tree --no-dev --depth 1` listed `sqlalchemy[asyncio] v2.1.9`.

**E5-18** The Browser SDK 0.9.1.

- **Source,** `dist/startBrowserSdk.js`: `const DEFAULT_OTLP_ENDPOINT = "http://localhost:4318"`; `rootConfig.exportConfig = { url: DEFAULT_OTLP_ENDPOINT, ...rootConfig.exportConfig }`; a signal without `processors` takes `rootConfig.exportConfig`, and with no URL of its own `endpointUrl.pathname = "/v1/logs"` (or `/v1/traces`). So `startBrowserSdk` exports to `http://localhost:4318` unless every signal is configured, although its README says of `exportConfig` "Default is no OTLP exporter" (the sentence E5-06 quotes).
- **Probe:** `startBrowserSdk({ serviceName: 'x', instrumentations: [] })` and one log record sent `["http://localhost:4318/v1/logs"]`.
- **Source,** `dist/logs/startLogsSdk.js` and `dist/traces/startTracesSdk.js`: with `exportConfig.url` they add a `BatchLogRecordProcessor` or `BatchSpanProcessor` with the OTLP HTTP exporter for that URL ("Note: this config expects the full URL. Signal path is not added.", README); without one they warn and, with no processor, return an invalid no-op SDK; unless `setGlobals` is `false` they set the global logger provider, or the global tracer provider, propagator and context manager.
- **Docs:** the SDK README: "The standalone signal SDKs (`startLogsSdk` and `startTracesSdk`) do not take it" (the `instrumentations` option); "`@opentelemetry/api` is a **peer dependency** and **1.10.x is required**". The instrumentation README: "You can also enable them yourself. Call `enable()` on each one", with `tracerProvider`, `loggerProvider` and `propagator` as the dependencies `enable()` takes.
- **npm:** both packages declare `"@opentelemetry/api": ">=1.10.0 <1.11.0"` as a peer; `pnpm why @opentelemetry/sdk-metrics` shows it only under `@opentelemetry/otlp-transformer`.

**E5-19** The browser instrumentations and export transport.

- **Source,** `dist/utils/url.js`: `matchesUrl` compares a string with `url === urlToMatch` against `parseUrl(...).href`; `dist/fetch/instrumentation.js`: `attributes[ATTR_URL_FULL] = sanitizeUrl ? sanitizeUrl(url) : url`, and headers are injected when `location.origin === urlOrigin` or the URL matches `propagateTraceHeaderCorsUrls`; the README lists `sanitizeUrl` with no default.
- **Source,** `dist/errors/instrumentation.js`: listeners on `window` `error` and `unhandledrejection` emit `{ eventName: "exception", severityNumber: SeverityNumber.ERROR, attributes: { exception.type, exception.message, exception.stacktrace } }`.
- **Source,** `@opentelemetry/otlp-exporter-base` 0.301.2 `fetch-transport.mjs`: `let fetchApi = globalThis.fetch; if (typeof fetchApi.__original === "function") fetchApi = fetchApi.__original;` and the request runs under `suppressTracing(context.active())` with `mode` `"cors"` for another origin.
- **Probe,** Chromium: one fetch span with `url.full` `http://localhost:23315/api/thing?code=REDACTED&ok=1`, whose trace ID matched the `traceparent` the API received; one preflight `OPTIONS` and one `POST /v1/traces` with `content-type: application/json`; no span for the export request. Two records for one dispatched `ErrorEvent` and one `PromiseRejectionEvent`, without Vitest reporting an unhandled error. With the receiver answering 503, the application's fetch and `console.log` kept working and scheduled exports raised nothing, while an awaited `shutdown()` rejected with `OTLPExporterError: Export failed with retryable status`.

**E5-20** React root options with TanStack Router.

- **Probe,** `createRoot(container, { onCaughtError: reportCaughtError, onUncaughtError: reportCaughtError })` with a route component that throws an `Error` and one that throws `notFound()`: one exported record (`react.component_stack`, `exception.type`, `exception.message`, `exception.stacktrace`) and `console.error` called once, with the `Error`. A component throwing outside any boundary: one record and one `console.error` call, and no error surfaced to `window`.

**E5-21** The classic configuration script under Vite.

- **Probe,** `vite build`: `<script src="/runtime-config.js"> in "/index.html" can't be bundled without type="module" attribute`; `dist/index.html` kept the tag, with the bundle's `<script type="module" crossorigin …>` after it in `<head>`. Vite's source warns this way for any classic script whose URL is not a public file.
- **Probe,** Vite's dev server with `proxy: { '/runtime-config.js': target }`: `dev /runtime-config.js 200 text/javascript window.__RUNTIME_CONFIG__ = {…};` and the served `index.html` kept the classic script before the module entry.

**E5-22** Lint and type checks on the backend code as first planned. The `processors` parameter of `configure_logging` and its two callers in Task 5, which replaced core logging's import of `add_trace_context`, have not been probed.

- **Probe,** `ty check` on a draft of Tasks 3 and 5's modules: one diagnostic, "Annotating the return type as `-> Iterator[Foo]` with `@contextmanager` is deprecated. Use `-> Generator[Foo]` instead."; the hooks, the `ReadableSpan` narrowing, the filter returning `bool | logging.LogRecord` and the instrumentors' calls passed.
- **Probe,** `ruff check --extend-select I`: `except Exception:` followed by `structlog.get_logger(__name__).exception(…)` raised `BLE001 Do not catch blind exception: Exception`; with a module-level `logger = structlog.get_logger(__name__)` and `logger.exception(…)` it passed.

**E5-23** The request lines that carry URLs.

- **Source,** Uvicorn 0.54.0 `protocols/http/httptools_impl.py`: `self.access_logger.info('%s - "%s %s HTTP/%s" %d', get_client_addr(self.scope), self.scope["method"], get_path_with_query_string(self.scope), self.scope["http_version"], status_code)`, where `get_path_with_query_string` appends `?` and the raw query.
- **Source,** httpx2 2.16.2 `_client.py`: `logger = logging.getLogger("httpx2")` and `logger.info('HTTP Request: %s %s "%s %d %s"', request.method, request.url, response.http_version, response.status_code, response.reason_phrase)` in both clients.

**E5-24** Running a background process in the packaged container.

- **Help,** `docker compose exec --help`: "-d, --detach            Detached mode: Run command in the background".
