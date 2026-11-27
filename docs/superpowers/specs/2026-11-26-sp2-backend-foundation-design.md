# SP2 — Backend foundation: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** BE-01–BE-24, BE-39, BE-60, BT-01–BT-12, PC-18–PC-23.
- **Depends on:** SP1 (`template/`, sentinels, `task verify`).
- **Delivers:** the FastAPI application factory, core settings, structured logging, the settings-aware launcher, Problem Details errors, SQLite/SQLAlchemy/Alembic with sessions, the `owners` example (D0-14), the shared outbound HTTP client, `GET /healthz`, and backend tooling and tasks.

## 1. Intent

The backend gives every later feature a dependable base:
- errors that clients can parse and that the generated client can type;
- settings validated at startup;
- one structured log stream;
- a database layer whose transactions and foreign keys behave predictably on SQLite;
- one way to start the server, the same in development and production.

## 2. Goals, non-goals, anti-goals

- **Goals:**
  - The units in §8.
  - An OpenAPI document that describes the real error responses and does not change with runtime settings.
- **Non-goals:**
  - Telemetry export and trace correlation (SP5).
  - Authentication (SP7).
  - Scheduling (SP6).
  - Serving the SPA (SP4).
- **Anti-goals:**
  - Error bodies that leak exception text.
  - A second way to start Uvicorn.
  - Synchronous database work on the event loop.
  - Sessions or transactions whose owner is unclear.
  - Migrations that change `PRAGMA foreign_keys` inside a transaction.

## 3. Constraints

The units in §8, plus IN-01, IC-01–IC-07 and CI-14. CPython 3.15 (BE-01).

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| Application construction | (a) Factory `create_app(settings)` started with Uvicorn's `factory=True`. (b) Module-level `app`. | **(a).** Tests and the migration environment build isolated apps with temporary settings and databases (BT-09), and nothing reads the environment at import time. Uvicorn supports factories directly (E2-02). |
| Transaction ownership | (a) A request-scoped session dependency, with the handler or service owning `with session.begin():`. (b) A dependency that commits after `yield`. | **(a).** The commit, or the rollback and its error, happens before the response is produced. The boundary is visible in the code that does the work (BE-22). |
| Operation IDs | (a) The route function name, with uniqueness enforced by a test. (b) FastAPI's documented example `f"{tag}-{name}"`, followed by stripping the prefix from `openapi.json`. | **(a).** It reaches the end state FastAPI's guide describes ("renamed … to just `get_items`", E2-06) without rewriting the exported schema. This is a deliberate, recorded departure from the guide's example code (IC-03). |

## 5. Design

**D2-01 Package layout and application factory.** `backend/app/` is the import package `app` (D0-04).

| Module | Provides |
|---|---|
| `main.py` | `create_app(settings: Settings \| None = None) -> FastAPI` |
| `settings.py` | D2-02 |
| `logging.py` | D2-06 |
| `launcher.py` | D2-03 |
| `problems.py` | D2-04, D2-05 |
| `db.py` | D2-07 |
| `http_client.py` | D2-08 |
| `health.py` | D2-12 |
| `owners/` | D2-11 |

`create_app` does the following:
1. Loads and validates settings.
2. Calls `configure_logging()`.
3. Builds the engine and session factory and stores them on `app.state`.
4. Composes the lifespan: one `@asynccontextmanager` that enters each feature's lifespan context manager on a `contextlib.AsyncExitStack` and records the cleanup deadline at shutdown (D0-10). SP2 enters only the outbound client.
5. Registers the exception handlers (D2-04, D2-08).
6. Includes the routers.

Every later feature integrates here (D0-06). The launcher starts the app as `uvicorn.run("app.main:create_app", factory=True, …)` (E2-02).

**D2-02 Core settings.** `Settings(BaseSettings)` in `app/settings.py` is the one core class (BE-13, PC-18), cached by `get_settings()` with `functools.lru_cache` as FastAPI's settings guide shows. It reads the process environment only and sets no `env_file` (D0-08).
- **`backend/.env`:** `get_settings()` first loads it into the process environment with python-dotenv's `load_dotenv(ENV_FILE)`, where `ENV_FILE = Path(__file__).resolve().parents[1] / ".env"`, so the working directory never matters. A variable already set in the environment wins, and a missing file loads nothing (E2-29).
- **The one reader:** that call is the only place a dotenv file is read. Every entry point passes through `get_settings()`: the launcher, `task dev`, Alembic's `env.py`, `create_app()` when given no settings, and the OpenAPI export.

| Field | Environment variable | Default |
|---|---|---|
| `database_path: Path` | `DATABASE_PATH` | `data/app.db`, relative to `backend/` |
| `host: str` | `HOST` | `127.0.0.1` |
| `port: int` | `PORT` | `8000` |
| `log_level: str` | `LOG_LEVEL` | `INFO` |
| `shutdown_drain_timeout: int` | `SHUTDOWN_DRAIN_TIMEOUT` | `10` seconds (D0-10) |
| `shutdown_cleanup_timeout: int` | `SHUTDOWN_CLEANUP_TIMEOUT` | `15` seconds (D0-10) |
| `forwarded_allow_ips: str` | `FORWARDED_ALLOW_IPS` | Exactly as PC-18 specifies: `validation_alias="FORWARDED_ALLOW_IPS"`, `env_ignore_empty=False`, default `127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7`. An explicit empty value is preserved (PC-20). |

Both shutdown timeouts are whole seconds, matching Uvicorn's `timeout_graceful_shutdown: int | None` (E2-03). Feature settings live in feature packages (D0-08). Neither Docker nor the Taskfile repeats the `FORWARDED_ALLOW_IPS` default (PC-19).

**D2-03 Launcher.** `app/launcher.py` defines `main(argv=None)`, guarded by `if __name__ == "__main__":` (PC-19, E2-01), and runs as `python -m app.launcher [--reload]`.
1. It loads `get_settings()` and calls `configure_logging()`.
2. It calls `uvicorn.run("app.main:create_app", factory=True, host=…, port=…, proxy_headers=True, forwarded_allow_ips=settings.forwarded_allow_ips, timeout_graceful_shutdown=settings.shutdown_drain_timeout, log_config=None, reload=args.reload)`.
   - With `--reload`, `reload_dirs` is restricted to `app/`.
   - Reload requires an import string, which this is (E2-01).
   - `log_config=None` stops Uvicorn installing its own handlers, so its records reach the root pipeline (E2-04).
   - The drain timeout reaches Uvicorn unchanged, with no `int(...)` truncation, because `shutdown_drain_timeout` is already whole seconds (D2-02).
3. `backend:dev` passes `--reload`. Production startup (SP4) calls `main()` after migrations, without `--reload`.

It is the only way the server is started. It runs one Uvicorn process with no workers option (BE-14, BE-38).

**D2-04 Problem Details.** Every error response uses `application/problem+json` (BE-02), with one exception handler per error type:

| Error | Status | Body |
|---|---|---|
| `RequestValidationError` | 422 | `type: "about:blank"`, `title: "Unprocessable Content"`, `status`, `detail: "Request validation failed."`, plus the `errors` extension |
| Starlette `HTTPException`, including FastAPI's own 404 and 405 | `exc.status_code` | `type: "about:blank"`, the status phrase as `title`, `status`, and `detail` when the exception carries a string detail and the status is below 500. `exc.headers` are copied onto the response. On a 405, `Allow` is recomputed as the union of the methods of every route matching the path, because Starlette lists only the first matching route's methods (`DELETE /api/owners` reports `Allow: GET` although POST is also allowed, E2-09). A 405 raised without `Allow`, as `app.frontend()` does for non-GET requests (SP4), gets `Allow: GET, HEAD` (BE-06). |
| `Exception` | 500 | `type`, `title: "Internal Server Error"`, `status` only, with no detail, exception text or trace (BE-07). The handler logs the exception with its traceback through structured logging. |
| httpx2 failures | 502 or 504 | D2-08 |

The `errors` extension (BE-03) is documented in the README and in the OpenAPI schema as `ValidationProblem`. It is an array of `{detail, pointer, location}`, where:
- `detail` is Pydantic's message.
- `location` is one of `body`, `query`, `path`, `header` or `cookie`, from `loc[0]`.
- `pointer` is an RFC 6901 JSON Pointer in fragment form, relative to that location's content. The `body` pointer follows RFC 9457's own `errors` example of `detail` with `pointer` (E2-05).

Discriminator tags are removed from Pydantic's `loc` before the pointer is built. The request body's JSON Schema is walked alongside `loc`. At a node with a `discriminator`, a `loc` element equal to one of its tag values is skipped. So `["body","pets",0,"cat","lives"]` becomes `location: "body"`, `pointer: "#/pets/0/lives"` (FE-08).
- **Other unions are left alone.** `list[int] | None` already reports `["body","tags",1]` with no branch label. Untagged unions add Pydantic's own labels (E2-09), so `AGENTS.md.tmpl` says request bodies use discriminated unions.
- **Malformed JSON:** a malformed body (`json_invalid`, whose `loc` ends in a character offset) gets `pointer: "#"`, the whole body.

The 422 body uses `type: "about:blank"` because a generated project has no domain at which to publish a problem-type page. The extension is documented in the schema instead. Clients must ignore extension members they do not recognize (E2-05).

**D2-05 OpenAPI contract.**
- **Operation IDs:** `FastAPI(generate_unique_id_function=lambda route: route.name)`. Every path operation has a tag and a unique function name, which a test asserts (E2-06).
- **Documented errors:** error responses are declared through FastAPI's additional-responses mechanism with `application/problem+json` content and the `Problem` / `ValidationProblem` schemas (BE-04). That means 500 on every operation, 422 on every operation that accepts input, and 409 on `create_owner`.
- **No leftover default:** FastAPI's default `HTTPValidationError` must not appear. A test walks the schema and asserts that every documented error status carries only `application/problem+json` with the matching schema.
- **No settings dependence:** every route is registered whatever the configuration, so the schema does not depend on settings (D3-05).

**D2-06 Structured logging foundation.** `configure_logging(level)` sets up structlog's standard-library integration, so all output passes through one pipeline (BE-39):
- **Structlog events:** application code logs with `structlog.get_logger()`.
- **Root handler:** a single `logging.StreamHandler(sys.stdout)` with `structlog.stdlib.ProcessorFormatter`, whose `foreign_pre_chain` covers records from standard-library loggers (Uvicorn, SQLAlchemy, APScheduler, Authlib).
- **Rendering:** JSON lines when stdout is not a terminal, as in containers and CI. Structlog's console renderer when it is.
- **Uvicorn:** its loggers are left unconfigured (`log_config=None`), so they propagate to root (E2-04).
- **Called twice:** the launcher calls it, and so does `create_app()` inside the reload worker. Under reload, Uvicorn reconfigures logging in each child (E2-04), so both calls are needed.

SP5 adds trace correlation, redaction and OTLP export to this same pipeline. Redaction and structlog's context-variable processor are core and live in this module. The trace-context processor is telemetry's: SP5 gives `configure_logging` a keyword-only `processors` parameter, whose processors are appended to the shared chain that serves both the main chain and `foreign_pre_chain`, and `create_app` passes the processor through it. Core logging therefore imports nothing from telemetry (D0-06, D5-04).

**D2-07 Database layer.** `app/db.py` provides the following.
- **Engine:** `create_engine_for(settings) -> Engine` creates `sqlite:///<database_path>` (pysqlite, which is `sqlite3`; BE-15, BE-16). The parent directory is created if missing.
  - Every connection runs with the `sqlite3` driver's `autocommit=False`, set through `connect_args`. This is the mode SQLAlchemy 2.1's SQLite foreign-key recipe assumes, and the one BE-18's "temporary `autocommit` switch" refers to.
  - Its documented `connect` event listener enables `PRAGMA foreign_keys=ON` on every new DBAPI connection by switching the connection to autocommit for the pragma and back, as that recipe does (BE-17).
  - Without this mode, DDL survives a rollback, and a rejected batch migration leaves an `_alembic_tmp_*` table behind (E2-08).
- **Session factory:** `sessionmaker(engine, expire_on_commit=False)`, stored on `app.state`.
- **Request scope:** `get_session()` is a synchronous generator dependency (`SessionDep`) that opens a `Session` and always closes it. The handler or service that writes owns the transaction with `with session.begin():`, which commits on success and rolls back on any exception (BE-22).
- **Own-transaction work:** `owned_session(factory)` is a context manager yielding a session inside its own `begin()` block. Background tasks and scheduled jobs use it, so each owns its session and transaction (BE-22, BE-57).
- **Off the event loop:** database-backed endpoints are plain `def` handlers, which FastAPI runs in its threadpool (BE-21).
- **ORM and Core:** mapped records use the ORM. Read-only lists and bulk operations use Core `select()` and `insert()` (BE-20).

**D2-08 Outbound HTTP client.** `app/http_client.py` provides:
- **One shared client:** `create_app()` constructs one `httpx2.AsyncClient()` with httpx2's default timeouts (BE-09) and stores it on `app.state`, so SP5 can instrument it before the application starts. A lifespan context closes it on shutdown, following httpx2's client-reuse and cleanup guidance (BE-08). An application instance therefore runs one lifespan, as it does under Uvicorn, and tests build a fresh application for each `TestClient`.
- **A dependency:** `HttpClientDep`, used by async handlers that make outbound calls.
- **Exception handlers:** httpx2 timeout errors become 504 problems, and other httpx2 errors (transport and status errors) become 502 problems. Each is logged with its exception. Application code can therefore let an outbound failure propagate and still return a consistent, safe response.

Tests use httpx2's documented `MockTransport` (BE-10) to drive connection failure, timeout and upstream error status through a test-only route that uses the dependency.

**D2-09 Background tasks.** BE-60 is a usage rule. The baseline does no post-response work, so it ships no `BackgroundTasks` call in application code.
- **Rule:** `AGENTS.md.tmpl` states it. Use FastAPI `BackgroundTasks` for short, best-effort work after a response, and give each task its own session through `owned_session(request.app.state.session_factory)`.
- **Test:** a test-only route schedules a background write through `owned_session(…)`, then asserts that the row exists after the response and that the session was closed (BE-22, BE-23).

**D2-10 Alembic environment.**
- **Layout:** `backend/migrations/` holds `env.py` and `versions/`.
- **Engine:** `env.py` builds its engine with `create_engine_for(get_settings())`, so foreign keys are enforced on Alembic connections by default (BE-17).
- **Autogenerate:** `env.py` sets `render_as_batch=True` for SQLite autogenerate, and `target_metadata` is the ORM metadata.
- **First revision:** creates the `owners` tables (BE-24).
- **The BE-18 procedure:**
  1. A revision that recreates a referenced table declares the module attribute `foreign_keys_off = True`.
  2. Before running, `env.py` lists the revisions between the current and target heads, in the upgrade or downgrade direction.
  3. If any declares the attribute, `env.py`:
     - disables enforcement outside any transaction, using SQLAlchemy's temporary `autocommit` switch;
     - runs every migration in one transaction (`transactional_ddl=True`);
     - runs `PRAGMA foreign_key_check` before commit, and on any reported row rolls back and exits non-zero;
     - in every outcome re-enables enforcement and confirms that `PRAGMA foreign_keys` reads 1.
- **Testing the procedure:** a test-only migration chain under `backend/tests/migrations/` recreates a referenced table in two cases, one clean and one that leaves an orphan. The tests assert the committed result, the rollback with non-zero exit, that no `_alembic_tmp_*` table remains, and enforcement reading 1 afterwards in both cases.

**D2-11 `owners` example (D0-14).** `app/owners/` holds the feature:
- **ORM models** `Owner` and `Pet`. `Pet.owner_id` is a foreign key to `owner.id` with `ON DELETE CASCADE`, and `owner.name` is unique.
- **Pydantic v2 schemas** (BE-12): `OwnerCreate {name, pets: list[Cat | Dog]}`, discriminated on `kind`; `Cat {kind: "cat", name, lives: int 1–9}`; `Dog {kind: "dog", name}`; and `Owner` (the response).
- **Router** `APIRouter(prefix="/api/owners", tags=["owners"])` with two synchronous handlers:
  - `create_owner` (POST, 201) inserts the owner and pets with the ORM inside `session.begin()`. On an `IntegrityError` for the duplicate name, the transaction rolls back and the handler raises 409.
  - `list_owners` (GET) is a Core `select` joined to pets and mapped to `Owner` models.

**D2-12 Health.** `app/health.py`: `GET /healthz`, tag `health`, function `healthz`, returns `{"status": "ok"}` with 200 whenever the application can answer (PC-23). It checks no dependencies. Its operation ID gives the generated `healthzOptions()` (SP3).

**D2-13 Reverse-proxy verification.** Tests in `backend/tests/proxy/` start the real launcher (`python -m app.launcher`, reload off) as a subprocess against a temporary database, with `PYTHON_DOTENV_DISABLED=1` so that a developer's `backend/.env` stays out (D0-08). They use two observable effects:
- the client address in the structured `uvicorn.access` record;
- the scheme of the trailing-slash redirect `GET /healthz/` → `Location`. `/healthz` belongs to the core, so no feature's routes can affect it.

| Case | Expected |
|---|---|
| Default trust, servers bound to `127.0.0.1` and `::1` | Forwarded client and `https` honoured on both |
| `FORWARDED_ALLOW_IPS=192.0.2.1` (replacement) | Loopback no longer trusted; headers ignored |
| `FORWARDED_ALLOW_IPS=` (empty) | Nothing trusted |
| `FORWARDED_ALLOW_IPS=*` | Everything trusted |

A settings unit test proves the empty value is preserved and the default is exact (PC-18–PC-20, PC-22).

**D2-14 Tooling and tasks.**
- **`backend/pyproject.toml`:**
  - `name = "spa-template-app"` (the sentinel slug) and `requires-python` on the 3.15 line, with `.python-version` set to `3.15` (BE-01).
  - A build backend, so that `uv sync --no-editable` installs the `app` package into the environment SP4's image copies.
  - Runtime dependencies: FastAPI, Uvicorn, Pydantic v2, pydantic-settings, python-dotenv, SQLAlchemy 2.x, Alembic, httpx2 and structlog. python-dotenv is declared because `get_settings()` imports it, although pydantic-settings already requires it (E2-29).
  - `dev` dependency group: pytest, pytest-cov, Ruff and ty.
  - Ruff lint rules include import sorting (`I`) (BT-05).
  - pytest configuration enables coverage with `--cov=app` (BT-12, informational, no threshold) and defines the markers `workflow` (D3-14) and `packaged` (SP4).
  - `uv.lock` is committed (BT-01).
- **`backend/Taskfile.yml`** (namespace `backend`, each task with a `desc`):

| Task | Runs |
|---|---|
| `setup` | `uv sync --locked`, which fails on a stale lock (BT-02, E2-07), then `alembic upgrade head` |
| `dev` | `python -m app.launcher --reload` |
| `lint` | `ruff check` |
| `format:check` | `ruff format --check` (BT-06) |
| `format` | `ruff format` and `ruff check --fix` |
| `types` | `ty check` (BT-04) |
| `test` | `pytest -m "not workflow and not packaged"` (BT-07) |
| `migrations:check` | `alembic upgrade head` then `alembic check`, against a temporary database (BT-11) |
| `check` | All of the above checks |

The root `check` and `setup` call these (D0-09). CI sets `UV_LOCKED=1`, so no `uv run` there can relock (E2-07; SP8). The image build installs runtime dependencies only (BT-03, SP4).

**D2-15 README sections.** SP2 adds these sections to `template/README.md`:
- **Configuration:** the core settings table with the `.env` option, and the shutdown budget (D0-10).
- **Error responses:** Problem Details and the `errors` extension (BE-03).
- **Reverse proxy:** optional `FORWARDED_ALLOW_IPS` overrides, the warning that any caller in an allowed network can supply forwarded information, and how to apply changes. Changes take effect by restarting the launcher or recreating the container, because hot reload does not reload server configuration (PC-21).

## 6. Interfaces

- **Produces:**
  - `create_app(settings)` and the lifespan composition point.
  - `Settings` and `get_settings()`.
  - `python -m app.launcher [--reload]` and `launcher.main()`.
  - `configure_logging()`.
  - `create_engine_for()`, `SessionDep`, `owned_session(factory)` and `app.state.session_factory`.
  - `app.project.PROJECT_NAME`, the sentinel display name in one short constant (D0-04), used for the FastAPI title.
  - `HttpClientDep`.
  - The `Problem` and `ValidationProblem` schemas.
  - `GET /healthz`.
  - The `owners` API with operation IDs `create_owner` and `list_owners`.
  - The `backend:*` tasks.
- **Consumes:** SP1's sentinels and `task verify`.

## 7. Verification

The tests live in `backend/tests/` (pytest, `TestClient` from `fastapi.testclient` with httpx2, BT-08). Shared fixtures create `Settings` with `database_path` under `tmp_path`, run `alembic upgrade head` programmatically, build `create_app(settings)` and enter `TestClient` as a context manager so the lifespan runs (BT-09). No test reads a developer's `backend/.env` (D0-08):
- In-process tests build settings explicitly and never call `get_settings()`, except `get_settings()`'s own tests, which point `ENV_FILE` at a `.env` they write under `tmp_path` and call `get_settings.cache_clear()`. The autouse `isolated_environment` fixture removes the core settings variables, and each feature adds its own prefix.
- A test that starts the application as a separate process sets `PYTHON_DOTENV_DISABLED=1` in its environment (E2-29).

| Check | Proves |
|---|---|
| 422 (nested body), 404 (unknown path), 405 (wrong method, with `Allow` equal to the allowed methods) and 500 (a test route that raises) all return `application/problem+json` with matching `status`. The 500 body contains no exception text, and its log record contains the traceback. | BE-02, BE-03, BE-05, BE-06, BE-07 |
| The schema walk finds problem media types and schemas on every documented error, no `HTTPValidationError`, and unique operation IDs | BE-04, BE-11, BE-12 |
| Union-branch stripping: `lives: 10` on a cat gives pointer `#/pets/0/lives`; nested query and path errors give the right `location` | BE-03 |
| `MockTransport` connection, timeout and upstream-status failures give 502/504 problems and log records; the shared client is closed after lifespan shutdown | BE-08–BE-10 |
| POST then GET persists. A duplicate name gives 409, and the owner and pets from that request are absent. A pet with an unknown `owner_id` is rejected with a foreign-key `IntegrityError`. Sessions are closed after success and after failure (counted with SQLAlchemy session events). The background-task route writes through its own session. | BE-15–BE-23, BE-60, BT-10 |
| The test migration chain covers clean and violating table recreation, and enforcement reads 1 afterwards | BE-18, BE-24 |
| `backend:migrations:check` passes on a fresh application and fails after a model-only change in a throwaway branch | BT-11 |
| JSON log lines from application code and from `uvicorn.access` share one structured shape | BE-39 |
| Reverse-proxy matrix (D2-13) | PC-18–PC-22 |
| `GET /healthz` returns 200 `{"status":"ok"}` | PC-23 |
| `backend:setup` fails on a stale `uv.lock`; `backend:lint`, `backend:format:check` and `backend:types` pass | BT-01, BT-02, BT-04–BT-07 |
| `pytest` output includes the coverage table | BT-12 |
| Launcher started with `--reload` serves requests | BE-14 |
| Review: CPython 3.15 pin; SQLite and `sqlite3` driver | BE-01, BE-13, BE-15, BE-16 |

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-01 | Runtime | Python |  | Use standard CPython 3.15 for local development, CI and the production image. | [Python 3.15 documentation](https://docs.python.org/3.15/) |
| BE-02 | API | Errors | Response format | Return RFC 9457 Problem Details using `application/problem+json`. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) |
| BE-03 | API | Errors | Field validation | Define and document a Problem Details extension member that identifies each invalid input field and its validation message. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/) |
| BE-04 | API | Errors | OpenAPI contract | Describe the actual error status, media type and body in the operation’s OpenAPI responses. | [Additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/) · [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) |
| BE-05 | API | Errors | Response verification | Verify that request validation errors, framework-generated 404 and 405 errors, and unexpected application exceptions return the specified Problem Details format with matching HTTP status and `application/problem+json`. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-06 | API | Errors | Response headers | Preserve required response headers, including `Allow` for 405 responses. | [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-07 | API | Errors | Unexpected failures | Unexpected failures return safe public details and retain exception diagnostics in backend logs. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-08 | HTTP | Outbound client | Client lifecycle | Use `httpx2` as the default client for outbound HTTP calls from backend application code. Follow its documented client reuse and cleanup patterns. | [HTTPX2 clients](https://httpx2.pydantic.dev/advanced/clients/) · [Async support and cleanup](https://httpx2.pydantic.dev/async/) |
| BE-09 | HTTP | Outbound client | Timeouts | Retain httpx2’s default timeouts unless the application needs different values. | [Timeouts](https://httpx2.pydantic.dev/advanced/timeouts/) |
| BE-10 | HTTP | Outbound client | Failure testing | Use httpx2’s documented transport-testing facilities to test application handling of outbound HTTP failures. | [Mock transports](https://httpx2.pydantic.dev/advanced/transports/#mock-transports) |
| BE-11 | API | Framework |  | Implement the HTTP API with FastAPI. | [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/) |
| BE-12 | API | Models | Requests and responses | Define structured JSON request and response bodies with Pydantic v2 `BaseModel` classes. | [Request bodies](https://fastapi.tiangolo.com/tutorial/body/) · [Response models](https://fastapi.tiangolo.com/tutorial/response-model/) |
| BE-13 | Configuration | Settings | Startup | Use `pydantic-settings` to load and validate backend settings at startup. | [FastAPI settings](https://fastapi.tiangolo.com/advanced/settings/) · [Pydantic settings sources](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) |
| BE-14 | Runtime | Application server |  | Serve the FastAPI application with Uvicorn. | [Running FastAPI with Uvicorn](https://fastapi.tiangolo.com/deployment/manually/) |
| BE-15 | Database | SQLite | Engine | Use SQLite as the template’s default database engine. | [When to use SQLite](https://sqlite.org/whentouse.html) |
| BE-16 | Database | SQLite | Driver | Access SQLite through Python’s `sqlite3` driver. | [Python sqlite3](https://docs.python.org/3/library/sqlite3.html) · [SQLAlchemy SQLite dialect](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#pysqlite) |
| BE-17 | Database | SQLite | Foreign-key enforcement | Enable SQLite foreign-key enforcement on every application connection and by default on Alembic connections. | [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) |
| BE-18 | Database | SQLite | Migration exception | Where a SQLite batch migration, in its upgrade or its downgrade, recreates a table that foreign keys reference (including its own), follow SQLite’s documented procedure for other kinds of table schema changes. `PRAGMA foreign_keys` is a no-op inside a transaction, so never change it inside a migration; the revision instead declares that it needs enforcement disabled. Before an upgrade or downgrade that runs such a revision, Alembic’s `env.py` disables enforcement on its connection outside any transaction, using the temporary `autocommit` switch from SQLAlchemy’s foreign-key recipe; runs the migrations in one transaction (`transactional_ddl=True`); runs `PRAGMA foreign_key_check` before committing, rolling back and exiting non-zero if it reports any violation; and in every outcome restores enforcement and confirms it reads 1. | [Alembic batch migrations and referencing foreign keys](https://alembic.sqlalchemy.org/en/latest/batch.html#dealing-with-referencing-foreign-keys) · [SQLite procedure for other schema changes](https://sqlite.org/lang_altertable.html#otheralter) · [SQLite foreign_keys pragma](https://sqlite.org/pragma.html#pragma_foreign_keys) · [SQLite foreign-key integrity check](https://sqlite.org/pragma.html#pragma_foreign_key_check) · [Alembic transactional DDL](https://alembic.sqlalchemy.org/en/latest/api/runtime.html#alembic.runtime.environment.EnvironmentContext.configure.params.transactional_ddl) · [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) |
| BE-19 | Database | SQLite | Foreign-key verification | Verify that invalid references are rejected through the generated application’s database configuration. | [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) · [SQLite foreign-key integrity check](https://sqlite.org/pragma.html#pragma_foreign_key_check) |
| BE-20 | Database | SQLAlchemy | Queries and persistence | Use SQLAlchemy 2.x ORM for mapped records and SQLAlchemy Core for queries and bulk operations that do not need ORM objects. | [SQLAlchemy unified tutorial](https://docs.sqlalchemy.org/en/21/tutorial/) |
| BE-21 | Database | SQLAlchemy | Synchronous execution | Keep synchronous SQLAlchemy and `sqlite3` operations off the event loop. Supply a working database-backed example using synchronous FastAPI handlers or explicit thread offloading. | [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-22 | Database | SQLAlchemy | Session ownership | Define session ownership and transaction boundaries; close sessions reliably and roll back failed transactions. Background tasks own their sessions. | [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-23 | Database | SQLAlchemy | Session verification | Verify commit, rollback and session cleanup. | [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-24 | Database | Alembic | Schema migrations | Manage versioned SQLite schema changes with Alembic. | [Autogeneration from SQLAlchemy models](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) · [SQLite batch migrations](https://alembic.sqlalchemy.org/en/latest/batch.html) |
| BE-39 | Telemetry | Logs | Formatting and integration | Use structlog for backend application events. Integrate Uvicorn and other standard-library loggers so the container emits consistently structured logs. | [structlog standard-library integration](https://www.structlog.org/en/stable/standard-library.html#rendering-using-structlog-based-formatters-within-logging) |
| BE-60 | Background tasks | FastAPI | In-process tasks | Use FastAPI BackgroundTasks for short, best-effort work after an HTTP response. | [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| BT-01 | Dependencies | Python | Declaration and locking | Declare Python dependencies in `pyproject.toml`, commit `uv.lock`, and use uv for dependency management. | [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| BT-02 | Dependencies | Python | Lockfile verification | CI and image builds must fail if the lockfile is stale. | [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| BT-03 | Dependencies | Python | Production installation | Install only runtime dependencies in the production image. | [Docker integration](https://docs.astral.sh/uv/guides/integration/docker/) |
| BT-04 | Quality | Type checking |  | Check Python types with ty. | [Checking a project with ty](https://docs.astral.sh/ty/type-checking/) |
| BT-05 | Quality | Linting | Imports and source | Run `ruff check` for Python linting and enable its import-sorting rules. | [Linter and rule selection](https://docs.astral.sh/ruff/linter/) · [Formatter and import sorting](https://docs.astral.sh/ruff/formatter/#sorting-imports) |
| BT-06 | Quality | Formatting |  | Use the Ruff formatter for Python source. Run `ruff format --check` to verify formatting. | [Ruff formatter](https://docs.astral.sh/ruff/formatter/) |
| BT-07 | Testing | pytest | Runner | Run backend tests with pytest. | [pytest getting started](https://docs.pytest.org/en/stable/getting-started.html) |
| BT-08 | Testing | HTTP | In-process tests | Use `fastapi.testclient.TestClient` with `httpx2` by default. Use the client as a context manager when testing application startup and shutdown. | [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Starlette TestClient and lifespan](https://starlette.dev/testclient/) |
| BT-09 | Testing | Database | Isolated migration-built fixtures | Provide isolated SQLite test fixtures using the application’s production connection configuration with a temporary database location. Apply Alembic migrations to prepare the test schema. | [pytest temporary paths](https://docs.pytest.org/en/stable/how-to/tmp_path.html) · [FastAPI testing dependencies](https://fastapi.tiangolo.com/advanced/testing-dependencies/) · [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html#running-our-first-migration) |
| BT-10 | Testing | Database | Persistence and rollback | Test the generated database-backed example through TestClient, covering persistence and rollback. | [FastAPI testing dependencies](https://fastapi.tiangolo.com/advanced/testing-dependencies/) |
| BT-11 | Testing | Database | Schema drift | Include `alembic check` in project checks to detect supported model/schema differences. | [Alembic check and detection limits](https://alembic.sqlalchemy.org/en/latest/autogenerate.html#running-alembic-check-to-test-for-new-upgrade-operations) |
| BT-12 | Testing | Coverage |  | Measure backend test coverage with Coverage.py through pytest-cov when running pytest. | [pytest-cov usage](https://pytest-cov.readthedocs.io/en/latest/readme.html) · [Coverage.py](https://coverage.readthedocs.io/en/stable/) |
| PC-18 | HTTP | Reverse proxy | Trust defaults | Define `forwarded_allow_ips: str` in the existing `pydantic-settings` class, with `validation_alias="FORWARDED_ALLOW_IPS"`, `env_ignore_empty=False`, and default `127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7`. This trusts IPv4/IPv6 loopback, RFC 1918 IPv4 networks and IPv6 unique-local networks. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-19 | HTTP | Reverse proxy | Settings-aware launcher | A shared Python launcher loads settings before calling `uvicorn.run` with the application import string, `proxy_headers=True` and `forwarded_allow_ips=settings.forwarded_allow_ips`. Use a guarded launcher entry point for reload compatibility. Both local `task dev` (reload enabled) and production startup after successful migrations (reload disabled) invoke this launcher. Do not duplicate the default in Docker or Taskfile; a bare Uvicorn command bypassing the launcher is not an equivalent startup path. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-20 | HTTP | Reverse proxy | Trust overrides | An explicitly supplied `FORWARDED_ALLOW_IPS` replaces the complete default: comma-separated addresses/CIDRs restrict trust, `*` trusts all sources, and an empty string trusts none. Preserve an explicit empty value. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-21 | HTTP | Reverse proxy | README configuration | In the application README, document optional environment overrides, restarting the launcher or recreating the container to apply changes (application hot reload does not reload server configuration), and that any caller in an allowed network can supply forwarded information. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-22 | HTTP | Reverse proxy | Verification | Verify default IPv4/IPv6 handling, ignored headers from untrusted sources, replacement overrides, empty trust, wildcard trust, and HTTPS redirect behaviour. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-23 | Operations | Health | Endpoint | FastAPI serves `GET /healthz` and returns HTTP 200 when it can answer requests. | [Docker HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck) |

## 9. Evidence

Each entry was checked on 2026-11-26.

- **E2-01** Reload needs an import string; guard the call (uvicorn 0.54.0).
  - `uvicorn/main.py`: "You must pass the application as an import string to enable 'reload' or 'workers'.", followed by `sys.exit(STARTUP_FAILURE)`.
  - `docs/settings.md`: "When using `reload=True` or `workers=NUM`, you should put `uvicorn.run` into an `if __name__ == '__main__'` clause in the main module."
  - `uvicorn/_subprocess.py`: `spawn = multiprocessing.get_context("spawn")`.
- **E2-02** Application factories (https://uvicorn.dev/settings/, uvicorn 0.54.0 `docs/settings.md`). Quote: "`--factory` - Treat `APP` as an application factory, i.e. a `() -> <ASGI app>` callable." `uvicorn.run` accepts `factory: bool = False` (`uvicorn/main.py`).
- **E2-03** Graceful shutdown order (uvicorn 0.54.0 `uvicorn/server.py`, lines 281–329). The server closes connections, then waits with `await asyncio.wait_for(self._wait_tasks_to_complete(), timeout=self.config.timeout_graceful_shutdown)`, cancelling tasks on timeout. Only then does it run `if not self.force_exit: await self.lifespan.shutdown()`. `lifespan/on.py` awaits the shutdown event with no timeout. `docs/settings.md`: "`--timeout-graceful-shutdown <int>` - Maximum number of seconds to wait for graceful shutdown. After this timeout, the server will start terminating requests."
- **E2-04** Logging configuration (uvicorn 0.54.0 `uvicorn/config.py`).
  - `if self.log_config is not None:` guards all of Uvicorn's handler setup.
  - The default configuration gives `"uvicorn": {"handlers": ["default"], …, "propagate": False}` and `"uvicorn.access": {"handlers": ["access"], …, "propagate": False}`.
  - `uvicorn/_subprocess.py` says "Logging needs to be setup again for each child." and calls `config.configure_logging()`.
- **E2-05** RFC 9457 (https://www.rfc-editor.org/rfc/rfc9457, Sections 3 and 3.2).
  - The 422 example carries `"errors": [{"detail": "must be a positive integer", "pointer": "#/age"}, …]` and says: "Each member is an object containing "detail" to describe the issue and "pointer" to locate the problem within the request's content using a JSON Pointer [JSON-POINTER]."
  - "Problem type definitions MAY extend the problem details object with additional members that are specific to that problem type."
  - "Clients consuming problem details MUST ignore any such extensions that they don't recognize".
- **E2-06** Operation IDs (https://fastapi.tiangolo.com/advanced/generate-clients/, FastAPI 0.165.0).
  - "You can **modify** the way these operation IDs are **generated** to make them simpler and have **simpler method names** in the clients. In this case, you will have to ensure that each operation ID is **unique** in some other way."
  - "You can then pass that custom function to **FastAPI** as the `generate_unique_id_function` parameter".
  - "the operation IDs would be renamed from things like `items-get_items` to just `get_items`".
- **E2-08** SQLite autocommit mode. Probed with SQLAlchemy 2.1.9, Alembic 1.20.1 and CPython 3.15.0.
  - With default driver settings, a real Alembic batch recreate of `owner` followed by a rollback left an `_alembic_tmp_owner` table.
  - With `connect_args={"autocommit": False}`, the rollback was clean.
  - The SQLAlchemy 2.1 SQLite foreign-key recipe (linked from BE-17 and BE-18) is quoted as saying: "the sqlite3 driver will not set PRAGMA foreign_keys if autocommit=False; set to True temporarily".
- **E2-09** Starlette's `Allow` and Pydantic union locations. Probed with FastAPI 0.165.0, Starlette 1.10.0 and Pydantic 2.14.4.
  - `DELETE /api/owners` (GET and POST registered as separate routes) returned 405 with `Allow: GET`.
  - An invalid element of `list[int] | None` reported `["body","tags",1]`.
  - Malformed JSON reported `["body", <offset>]`.
- **E2-07** Lockfile checks (uv 0.13.10, `crates/uv-cli/src/lib.rs`).
  - `--locked`: "Assert that the `uv.lock` will remain unchanged [env: UV_LOCKED=] … If the lockfile is missing or needs to be updated, uv will exit with an error."
  - `docs/concepts/projects/sync.md`: "If the lockfile is not up-to-date, uv will raise an error instead of updating the lockfile."
- **E2-29** python-dotenv's `load_dotenv`. This entry is the SP2 plan's, read during plan review on 2026-11-27, and is carried here because D2-02 and D0-08 cite it.
  - **Source,** python-dotenv 1.2.4 `dotenv/main.py`: `load_dotenv(dotenv_path=None, stream=None, verbose=False, override=False, interpolate=True, encoding="utf-8")` (lines 388–395) looks for a file with `find_dotenv()` only when both `dotenv_path` and `stream` are `None` (lines 424–425). A given `dotenv_path` is opened as is when it names a file; otherwise `_get_stream` yields an empty stream (lines 61–73) and `set_as_environment_variables` returns before setting anything (lines 101–102), so a missing file loads nothing. `set_as_environment_variables` skips a key already in `os.environ` unless `override` is true (line 105), and writes every other key whose value is not `None` into `os.environ` itself (lines 104–108).
  - **Docs,** the README (the package's `METADATA`): python-dotenv is added to an application "to make it load the configuration from a `.env` file when it is present (e.g. in development) while remaining configurable via the environment", and `load_dotenv` does "**Not override** existing environment variables (`override=False`)" by default.
  - **Source,** the same file: `load_dotenv`'s docstring says "If the environment variable `PYTHON_DOTENV_DISABLED` is set to a truthy value, .env loading is disabled", and its first statement returns `False` before finding or reading any file or stream when `_load_dotenv_disabled()` holds (lines 415–422). **Docs,** the README ("Disable load_dotenv"): "Set `PYTHON_DOTENV_DISABLED=1` to disable `load_dotenv()` from loading .env files or streams."
  - **Metadata:** pydantic-settings 2.16.3 declares `Requires-Dist: python-dotenv>=1.2.2`, so python-dotenv is installed wherever pydantic-settings is.

## 10. Left to the builder

- Alembic's configuration location (`alembic.ini` or `pyproject.toml`), following Alembic's current recommendation for the version selected (IC-02).
- Internal helper names below the interfaces listed in §6.
- How the 500 handler avoids a duplicate log record if Starlette or Uvicorn also logs the exception. Exactly one record must carry the traceback.
- The exact Ruff rule selection beyond import sorting.
