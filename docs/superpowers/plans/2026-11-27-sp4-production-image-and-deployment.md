# SP4 — Production image and deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The application ships as one non-root container image that serves the SPA and the API from one origin, migrates its SQLite database on a named volume before serving, recovers on its own, stops within its budget and can be backed up and restored; `compose.yaml` runs it from a download, and `task image:check` proves all of it against the image itself.

**Architecture:** FastAPI serves the Vite build through `router.frontend()` on a router whose dependency keeps `/api/` paths out of the SPA fallback, and a middleware marks entry HTML `no-cache` (D4-03). A multi-stage `Dockerfile` builds the SPA on Node, installs only runtime dependencies with uv, and runs `python -m app.serve` (migrate, then the launcher) as PID 1 under UID/GID 10001 (D4-01, D4-02). `task image:check` starts `compose.yaml` plus a one-line override that swaps in the image under test, then runs three packaged suites: Playwright `packaged`, the Vitest contract tests, and pytest `packaged` (D4-08).

**Tech Stack:** Docker with BuildKit, Docker Compose, `python:3.15-slim-trixie`, `node:26-trixie-slim`, uv's container image, pnpm, FastAPI, Uvicorn, Alembic, Python's `sqlite3`, `urllib.request` and `tempfile`, pytest, Playwright Test, Vitest, Task.

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp4-production-image-and-deployment-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs, and the "Interfaces for later sub-projects" sections of the SP1, SP2 and SP3 plans, before starting; this plan implements what the designs decide and cites their decisions and evidence by ID.

**Prerequisite:** SP3 (Frontend and local development) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → SP4 → … → SP8). This plan starts from SP3's finished state: `template/backend/` and `template/frontend/` with every SP2 and SP3 task, the root `template/Taskfile.yml` (`setup`, `dev`, `check`, `check:api`, `check:dev`, `api:generate`, `format`), `playwright.config.ts` with `BASE_URL` and no projects, and SP1's `task test` and `task verify`, all passing.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP4 owns PC-01, PC-02, PC-03, PC-04, PC-05, PC-06, PC-07, PC-08, PC-09, PC-10, PC-11, PC-12, PC-13, PC-14, PC-15, PC-16, PC-17, PC-24, PC-31, PC-32, PC-33, PC-35, PC-38, PC-39, PC-40 and FE-19, and completes LI-01 (owned by SP1) by checking `THIRD-PARTY-NOTICES` inside the image. SP4's checks also back units SP8 owns (PC-34, PC-36, PC-37, CI-04, CI-05, CI-07); those stay SP8's.
- D0-02: SP4 starts from SP3's finished state and keeps every earlier check green: `task test`, `task verify` and `task --dir template check` pass at the end of every task, and from Task 5 on so does `task --dir template image:check`.
- D0-11: acceptance runs through the application's own tasks in output that the template materializes: `task verify` (setup and check) and, from SP4 on, `task verify:image` (setup and `image:check`). The packaged suites (pytest marker `packaged`, Playwright project `packaged`) run only inside `image:check`. The handoff lists the checks run, their results, and every verification not yet possible with its consequence (IC-05).
- D0-12: this plan adds no Python or npm dependency. It names no version beyond these: `python:3.15-slim-trixie` (CPython 3.15) and Node.js 26 LTS, whose official image tag is `node:26-trixie-slim` (E4-05). The uv image tag is the then-current uv release, selected when Task 4 adds it; pnpm's version is read from `devEngines.packageManager`. Versions in the Evidence are observations, not pins.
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

- **Prerequisites for the implementer:** SP3's (git, Task, uv, pnpm) plus Docker with BuildKit and Docker Compose 2.24.0 or later, which the optional `env_file` entry needs (E4-11). Port 8000 must be free while `image:check` runs.
- **Commands:** every command in this plan is one command, run from the repository root. Backend commands use `uv run --directory template/backend …`, frontend commands `pnpm --dir template/frontend …`, application tasks `task --dir template …`. Each `Dockerfile` `RUN` line holds one command. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** SP4's files carry the project's identity only in `compose.yaml` (`ghcr.io/spa-template-owner/spa-template-app:latest`) and the root `template/Taskfile.yml` (the `IMAGE` variable and the Compose project name `spa-template-app-check`). No formatter touches either file. The longest substituted project name, 70 characters (`<64-character slug>-check`), works for Compose's containers, network and volume (E4-24).
- **Tests:** SP2's rules hold: test modules never import each other or `conftest.py`, shared behaviour is a fixture, and every `subprocess.run` passes `check=`. The packaged suite is marked `packaged`, which `backend:test` already deselects (SP2).
- **Formatting:** code blocks fix content, not layout; run `task --dir template format` before `task --dir template check`, as in SP3.
- **Commits:** each task ends green: `task --dir template check`, `task test` and `task verify`, plus `task --dir template image:check` from Task 5 on.

## Review Focus

Inputs the designs imply that no unit's own check exercises and that are most likely to bite an operator. Each line names the test or step that pins it.

- **A backup taken with the wrong `DATABASE_PATH`, or before the first start:** opening a missing SQLite file normally creates an empty one, which then backs up as a "valid" empty snapshot (E4-29). The backup opens the live database read-only, so it fails, writes nothing to stdout and creates no file. Pinned by `test_backup_of_a_missing_database_fails_and_writes_nothing` (Task 3).
- **Restoring an empty or non-SQLite file**, such as what `> app-backup.db` leaves when the backup command failed: SQLite reports an empty file as `ok` under `PRAGMA integrity_check` (E4-29), so restore checks the 16-byte SQLite header first and refuses before anything reaches the volume. Pinned by `test_restore_rejects_input_that_is_not_a_sqlite_database` (Task 3).
- **Restoring onto a volume that still holds data**, because `docker compose down --volumes` was skipped: restore refuses and the existing database is untouched. Pinned by `test_restore_refuses_to_replace_an_existing_database` (Task 3).
- **`task dev`'s backend still listening on 127.0.0.1:8000 when `image:check` starts:** on the macOS Docker used for the probe, publishing 8000 succeeded anyway and requests to 127.0.0.1:8000 reached the host process, so the packaged suites would have tested the wrong server (E4-27). The `image:check` precondition stops first with a message. Pinned by Task 5 Step 9.
- **A reload on a nested route whose last segment contains a dot** (`/owners/ada.lovelace`): many static servers treat it as a missing file. It must get the entry HTML. Pinned by the `dotted` case of `test_navigations_get_the_entry_html_with_no_cache` (Task 1).

## File structure

Paths are relative to `template/` unless they start with `initializer/`, `Taskfile.yml` at the repository root, or `docs/`.

| Path | Responsibility | Task |
|---|---|---|
| `backend/app/settings.py` | Adds `static_dir` (`STATIC_DIR`) to the core `Settings` | 1 |
| `backend/app/frontend.py` | `RESERVED_PREFIXES`, `not_reserved`, `add_frontend` (D4-03) | 1 |
| `backend/app/main.py` | `create_app` wires the frontend last when `static_dir` is set | 1 |
| `backend/app/serve.py` | Container entry point: migrate, then the launcher (D4-02) | 2 |
| `backend/app/healthcheck.py` | Docker health check against `/healthz` (D4-05) | 2 |
| `backend/app/backup.py`, `backend/app/restore.py` | Snapshot to stdout; restore from stdin (D4-06) | 3 |
| `backend/tests/test_frontend.py`, `test_serve.py`, `test_healthcheck.py`, `test_backup_restore.py`, `test_compose.py` | In-process and subprocess tests that need no Docker | 1, 2, 3, 5 |
| `backend/tests/conftest.py` | Adds the `run_module` fixture | 2 |
| `Dockerfile`, `.dockerignore` | The image (D4-01) | 4 |
| `compose.yaml` | The one-service deployment (D4-04) | 5 |
| `backend/tests/packaged/compose.check.yaml`, `conftest.py`, `test_packaged.py` | The pytest `packaged` suite and its image override (D4-08) | 5 |
| `frontend/playwright.config.ts`, `frontend/e2e/packaged/smoke.spec.ts` | The Playwright `packaged` project (D4-08) | 6 |
| `frontend/Taskfile.yml` | `frontend:e2e` runs the `dev` project only | 6 |
| `Taskfile.yml` (application root) | `IMAGE`, `image:build`, `image:check` | 4, 5, 6 |
| `Taskfile.yml` (repository root), `initializer/pyproject.toml`, `initializer/tests/test_verify_image.py`, `initializer/tests/test_taskfile.py` | The template task `verify:image` (D4-08, D1-08) | 7 |
| `README.md`, `AGENTS.md.tmpl` | The `STATIC_DIR` row, the `image:check` entry in Checks, operator documentation (D4-07) and agent rules | 1, 6, 8 |

---

### Task 1: SPA delivery inside FastAPI

**Decisions:** D4-03 (the `frontend()` router with the `not_reserved` dependency, the reserved prefixes, the `text/html` cache middleware), D0-07 (paths not claimed by the API go to the SPA in production; `/api/…` keeps the API's errors), D0-08 (`STATIC_DIR` is a core setting), D0-06 (`create_app` is the integration point; SP7 adds `/auth/` to the reserved list), D2-01 (the frontend is wired last, after the routers), D2-02 (core settings with `env_ignore_empty=False`), D2-04 (the 404 renders as Problem Details, and a 405 keeps its `Allow` union), D2-05 (the OpenAPI schema does not depend on settings), D2-15 (the README's Configuration table).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-08 | Deployment | Image | HTTP origin | Serve the SPA and API from the same HTTP origin. | [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) · [Starlette static files](https://starlette.dev/staticfiles/) |
| PC-09 | HTTP | SPA | History fallback | Serve the SPA entry HTML for GET/HEAD browser navigation requests so direct links and reloads work on nested routes. Serve the Vite build output with FastAPI’s `app.frontend()`, which checks path operations first and uses its fallback only for GET and HEAD requests that explicitly accept HTML. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-10 | HTTP | SPA | Entry HTML caching | Send every SPA entry HTML response with `Cache-Control: no-cache` so caches revalidate it and browsers load the current image’s hashed assets after a newer image starts. Verify the header against the packaged application at `/` and on a nested-route direct link. | [Vite load error handling](https://vite.dev/guide/build.html#load-error-handling) · [RFC 9111 no-cache](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.4) |
| PC-11 | HTTP | SPA | Backend and asset separation | Keep backend endpoints, authentication endpoints and static assets handled separately, preserving their normal responses and errors. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |

**Files:**

- Create: `template/backend/app/frontend.py`, `template/backend/tests/test_frontend.py`
- Modify: `template/backend/app/settings.py`, `template/backend/app/main.py`, `template/backend/tests/test_settings.py`, `template/README.md`

**Interfaces:**

- Consumes: `Settings`, `create_app`, and the `settings`, `app` and `client` fixtures (SP2); SP2's handler that renders any Starlette `HTTPException` as `application/problem+json` and recomputes `Allow` on a 405.
- Produces:
  - `Settings.static_dir: Path | None = None`, read from `STATIC_DIR`. Unset in development, where Vite serves the SPA; the image sets `/app/static` (Task 4). SP2's autouse `isolated_environment` derives its variable list from `Settings.model_fields`, so tests never see a developer's `STATIC_DIR`.
  - `app.frontend.RESERVED_PREFIXES: tuple[str, ...] = ("/api/",)`. SP7 appends `"/auth/"`.
  - `app.frontend.not_reserved(request: Request) -> None`: raises `HTTPException(status_code=404)` when `request.url.path.startswith(RESERVED_PREFIXES)`.
  - `app.frontend.add_frontend(app: FastAPI, directory: Path) -> None`: builds `APIRouter(dependencies=[Depends(not_reserved)])`, calls `router.frontend("/", directory=directory)` with `frontend()`'s defaults, includes the router, and registers an `@app.middleware("http")` function that sets `Cache-Control: no-cache` on every response whose `content-type` starts with `text/html`. This is FastAPI's documented `router.frontend(...)` then `app.include_router(router)` form (E4-22).
  - `create_app` ends with `add_frontend(app, settings.static_dir)` when `settings.static_dir is not None`. With `frontend()`'s default `check_dir`, a `STATIC_DIR` that does not exist stops `create_app` with `RuntimeError` (E4-22).

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/test_frontend.py`

The module overrides SP2's `settings` fixture, so the `app` and `client` fixtures build an application that serves a small fake build.

```python
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

HTML = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}  # a browser navigation
ANY = {"Accept": "*/*"}  # how a browser loads a script


@pytest.fixture
def settings(settings, tmp_path):
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<!doctype html><title>SPA</title>", encoding="utf-8")
    (static / "assets/index-abc123.js").write_text("export {}", encoding="utf-8")
    return settings.model_copy(update={"static_dir": static})


@pytest.mark.parametrize("path", ["/", "/nested/route", "/owners/ada.lovelace"], ids=["root", "nested", "dotted"])
def test_navigations_get_the_entry_html_with_no_cache(client, path):
    response = client.get(path, headers=HTML)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert "<title>SPA</title>" in response.text


def test_a_head_navigation_gets_the_entry_html_headers(client):
    response = client.head("/nested/route", headers=HTML)
    assert (response.status_code, response.headers["cache-control"]) == (200, "no-cache")


def test_hashed_assets_are_served_without_no_cache(client):
    response = client.get("/assets/index-abc123.js", headers=ANY)
    assert response.status_code == 200
    assert "cache-control" not in response.headers


def test_a_missing_asset_is_a_problem_404(client):
    response = client.get("/assets/does-not-exist.js", headers=ANY)
    assert (response.status_code, response.headers["content-type"]) == (404, "application/problem+json")


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_navigation_to_an_unknown_api_path_gets_the_api_404(client, method):
    response = client.request(method, "/api/does-not-exist", headers=HTML)
    assert (response.status_code, response.headers["content-type"]) == (404, "application/problem+json")


def test_api_routing_keeps_its_normal_responses(client):
    redirect = client.get("/api/owners/", follow_redirects=False)
    assert redirect.status_code == 307
    assert redirect.headers["location"].endswith("/api/owners")
    assert client.post("/api/does-not-exist", json={}).status_code == 404
    not_allowed = client.delete("/api/owners")
    assert (not_allowed.status_code, not_allowed.headers["allow"]) == (405, "GET, POST")
    assert client.get("/healthz").json() == {"status": "ok"}


def test_the_frontend_changes_nothing_in_openapi_and_needs_static_dir(app, settings):
    plain = create_app(settings.model_copy(update={"static_dir": None}))
    try:
        assert app.openapi() == plain.openapi()
        assert TestClient(plain).get("/", headers=HTML).status_code == 404
    finally:
        plain.state.engine.dispose()
```

In `tests/test_settings.py`, add `assert settings.static_dir is None` to `test_defaults`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/test_frontend.py tests/test_settings.py -v`

Expected: FAIL. `model_copy(update=…)` sets even an undeclared key without validation (E4-22), so the fixtures build, but `create_app` serves nothing at `/`: the navigation, HEAD and asset tests get 404. `test_defaults` fails with `AttributeError: 'Settings' object has no attribute 'static_dir'`.

- [ ] **Step 3: Implement `static_dir`, `app/frontend.py` and the `create_app` call**

Exactly as the Interfaces block gives them. `not_reserved` runs only after a frontend route has matched, so path operations, trailing-slash redirects and 405s keep their usual behaviour; catch-all GET/HEAD routes were rejected because they shadow those (E4-18).

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/test_frontend.py tests/test_settings.py -v`

Expected: all pass (E4-22 shows the same statuses and headers in a probe).

Note: FastAPI's own `/docs` and `/redoc` pages are also `text/html`, so they get `no-cache` too (E4-22). That is harmless, and PC-10 asks only that entry HTML carry it.

- [ ] **Step 5: Document the setting**

In `template/README.md`'s Configuration table, add the row `STATIC_DIR` | unset | the directory of the built SPA that FastAPI serves at every path the API does not claim. It stays unset in development, where Vite serves the SPA; the production image sets `/app/static`.

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. `check:api` shows no diff, because frontend routes stay out of OpenAPI (D2-05).

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/settings.py template/backend/app/frontend.py template/backend/app/main.py template/backend/tests/test_frontend.py template/backend/tests/test_settings.py template/README.md
```

```bash
git commit -m "feat(backend): serve the SPA build from FastAPI with no-cache entry HTML and reserved API paths"
```

---

### Task 2: Container startup and the health check

**Decisions:** D4-02 (`python -m app.serve`: logging, `alembic upgrade head` through the same environment, exit 1 on failure, then `launcher.main([])` in the same process), D4-05 (`python -m app.healthcheck` with the standard library), D2-03 (the launcher is the only way to start Uvicorn), D2-10 (`migrations/env.py` without a connection uses `get_settings()`), D2-06 (`configure_logging`), D2-12 (`GET /healthz`), D0-10 (shutdown is Uvicorn's drain, then the lifespan; `serve` adds nothing to it).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-03 | Deployment | Container | Shutdown | Run the settings-aware Uvicorn launcher as the container’s main process, without a separate worker or process supervisor. Use FastAPI lifespan to shut down the scheduler and application resources. Set an explicit Compose `stop_grace_period` that exceeds the configured application shutdown budget, including job completion and telemetry flushing; work exceeding that budget may be interrupted. | [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [Uvicorn shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-14 | Database | Alembic | Migration execution | On production application-container startup, run `alembic upgrade head` before starting Uvicorn. If migration fails, exit with a non-zero status. Run migrations once per container startup. | [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html) · [FastAPI container startup](https://fastapi.tiangolo.com/deployment/docker/) |
| PC-24 | Operations | Health | Container and browser checks | Use this endpoint for the production image’s Docker health check and the home page’s API connectivity check through the generated client. A successful response after container startup indicates that the startup migrations completed and FastAPI is serving. | [Docker HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck) |
| PC-31 | Deployment | Compose | Service definition | Ship a one-service `compose.yaml` in generated projects. After successful migrations, run the web application with its in-process scheduler. | [Compose application model](https://docs.docker.com/compose/intro/compose-application-model/) |

**Files:**

- Create: `template/backend/app/serve.py`, `template/backend/app/healthcheck.py`, `template/backend/tests/test_serve.py`, `template/backend/tests/test_healthcheck.py`
- Modify: `template/backend/tests/conftest.py`

**Interfaces:**

- Consumes: `get_settings`, `configure_logging`, `app.launcher.main(argv)`, the Alembic configuration in `backend/pyproject.toml` `[tool.alembic]`, and the `settings`, `launcher` and `launcher_env` fixtures (SP2).
- Produces:
  - `app.serve.PYPROJECT = Path("pyproject.toml")`, relative to the working directory, which is the `alembic` CLI's own default (E4-23). In the image the working directory is `/app`, which holds `pyproject.toml` and `migrations/` (Task 4).
  - `app.serve.main(pyproject: Path = PYPROJECT) -> None`, run as `python -m app.serve`, guarded by `if __name__ == "__main__": main()`.
  - `app.healthcheck.main() -> None`, run as `python -m app.healthcheck`: exits 0 when `http://127.0.0.1:<PORT>/healthz` answers 200 and 1 otherwise. It never exits 2, which Docker reserves (E4-28).
  - The `run_module` fixture in `tests/conftest.py`: `run_module(module: str, env: Mapping[str, str], stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]`, which runs `[sys.executable, "-m", module]` with `env={**env, "PYTHON_DOTENV_DISABLED": "1"}`, `input=stdin`, `capture_output=True`, `timeout=60` and `check=False`. `PYTHON_DOTENV_DISABLED=1` keeps `get_settings()`'s `load_dotenv(ENV_FILE)` from reading a developer's `backend/.env`. Task 3 reuses it.

- [ ] **Step 1: Write the failing tests**

`tests/test_serve.py` runs `serve.main` in-process with the launcher replaced. It never calls `get_settings()`: the `launches` fixture replaces it with a function that returns the `settings` fixture, whose database is `<tmp_path>/app.db`, both in `serve` and in `app.settings`, from which `migrations/env.py` takes it when given no connection:

```python
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app import serve

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def launches(monkeypatch, settings):
    calls: list[list[str]] = []
    monkeypatch.setattr(serve.launcher, "main", calls.append)
    monkeypatch.setattr(serve, "get_settings", lambda: settings)
    monkeypatch.setattr("app.settings.get_settings", lambda: settings)  # migrations/env.py takes it when given no connection
    return calls


def test_serve_migrates_to_head_before_starting_the_launcher(launches, tmp_path):
    serve.main(BACKEND / "pyproject.toml")
    assert launches == [[]]
    with closing(sqlite3.connect(tmp_path / "app.db")) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"alembic_version", "owner", "pet"} <= tables


def test_a_failed_migration_exits_1_and_never_starts_the_launcher(launches, monkeypatch, capsys):
    def fail(*_: object) -> None:
        raise RuntimeError("migration failed on purpose")

    monkeypatch.setattr(serve.command, "upgrade", fail)
    with pytest.raises(SystemExit) as exited:
        serve.main(BACKEND / "pyproject.toml")
    assert exited.value.code == 1
    assert launches == []
    lines = capsys.readouterr().out.splitlines()
    (failure,) = [json.loads(line) for line in lines if "startup migration failed" in line]
    assert "migration failed on purpose" in failure["exception"]
```

`tests/test_healthcheck.py` checks the command against SP2's real launcher, which listens on a free port, so the test also proves the check follows `PORT`:

```python
def test_the_health_check_follows_the_served_health_endpoint(launcher, launcher_env, run_module):
    launched = launcher()
    port = launched.url.rsplit(":", 1)[1]
    assert run_module("app.healthcheck", launcher_env(PORT=port)).returncode == 0
    launched.stop()
    assert run_module("app.healthcheck", launcher_env(PORT=port)).returncode == 1
```

Add the `run_module` fixture to `tests/conftest.py` as the Interfaces block gives it.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/test_serve.py tests/test_healthcheck.py -v`

Expected: FAIL. `test_serve.py` cannot import `serve` from `app`, and the health check's subprocess exits 1 with `No module named app.healthcheck` while the server is up.

- [ ] **Step 3: Implement `app/serve.py` and `app/healthcheck.py`**

`serve.main`, in this order (D4-02):

1. `settings = get_settings()`, then `configure_logging(settings.log_level)`.
2. `command.upgrade(Config(toml_file=pyproject), "head")`, with `command` from `alembic` and `Config` from `alembic.config`. On any `Exception`, call `logger.exception("startup migration failed")`, where `logger = structlog.get_logger(__name__)` is a module-level name, and `raise SystemExit(1) from None`. Ruff's BLE001 accepts a broad `except` whose exception is logged with exception info (E4-31), but only through a logger it recognizes by name: the inline `structlog.get_logger(__name__).exception(…)` form is flagged (E4-32).
3. `launcher.main([])`, with `launcher` imported as `from app import launcher`, so the attribute lookup happens at call time and the test can replace it.

Uvicorn starts only if step 2 succeeded. `serve` runs once per container start, so migrations run once per start (PC-14). The process stays PID 1 (Task 4's exec-form `CMD`), with no supervisor or worker; Docker's SIGTERM reaches Uvicorn's handler, which drains requests and then runs the lifespan (E4-17, E4-24).

`healthcheck.main` opens `f"http://127.0.0.1:{get_settings().port}/healthz"` with `urllib.request.urlopen(url, timeout=5)`. It treats `response.status == 200` as healthy and any `OSError` as unhealthy; `URLError`, `HTTPError` and timeouts are all `OSError` subclasses (E4-29). It ends with `raise SystemExit(0 if healthy else 1)`.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/test_serve.py tests/test_healthcheck.py -v`

Expected: all pass.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, `ty check` included (E4-31).

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/serve.py template/backend/app/healthcheck.py template/backend/tests/conftest.py template/backend/tests/test_serve.py template/backend/tests/test_healthcheck.py
```

```bash
git commit -m "feat(backend): migrate before serving in the container entry point and add the health check command"
```

---

### Task 3: Backup and restore commands

**Decisions:** D4-06 (`python -m app.backup` writes an integrity-checked snapshot to stdout through a temporary file outside the volume; `python -m app.restore` reads stdin, checks it, refuses an existing database and moves the file into place), D2-06 (both log to stderr through `configure_logging(level, sys.stderr)`, so stdout carries only database bytes), D2-02 (`DATABASE_PATH`), D0-14 (the tests back up and restore `owners` data).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-38 | Database | SQLite | Snapshot command | Document and ship an on-demand backup command an operator can run from the Compose deployment without a source checkout. It writes a consistent snapshot of the running database to an operator-selected destination outside the application data volume. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-39 | Database | SQLite | Restore verification | Document and test restoring into a fresh volume with the application container stopped, restarting it and verifying the recovered data. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |

**Files:**

- Create: `template/backend/app/backup.py`, `template/backend/app/restore.py`, `template/backend/tests/test_backup_restore.py`

**Interfaces:**

- Consumes: `get_settings`, `configure_logging`, and the `app`, `client`, `settings`, `launcher_env` and `run_module` fixtures.
- Produces:
  - `app.backup.main() -> None`, run as `python -m app.backup`.
  - `app.restore.SQLITE_HEADER = b"SQLite format 3\x00"`, the 16 bytes every SQLite database file begins with (E4-29), and `app.restore.main() -> None`, run as `python -m app.restore`.
  - Both exit 0 on success and 1 on any failure, after an `error` log record on stderr.

- [ ] **Step 1: Write the failing tests** in `tests/test_backup_restore.py`

The `client` fixture keeps the application running on `<tmp_path>/app.db`, and `launcher_env()` points the commands at that same file, so the backup reads a live database.

```python
import sqlite3
from contextlib import closing

import pytest

from app.restore import SQLITE_HEADER

TOM = {"kind": "cat", "name": "Tom", "lives": 9}


def test_backup_snapshots_the_running_database_and_restore_recovers_it(client, run_module, launcher_env, tmp_path):
    assert client.post("/api/owners", json={"name": "Ada", "pets": [TOM]}).status_code == 201
    backup = run_module("app.backup", launcher_env())
    assert backup.returncode == 0, backup.stderr
    assert backup.stdout.startswith(SQLITE_HEADER)
    target = tmp_path / "restored" / "app.db"
    restore = run_module("app.restore", launcher_env(DATABASE_PATH=str(target)), stdin=backup.stdout)
    assert restore.returncode == 0, restore.stderr
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT name FROM owner").fetchall() == [("Ada",)]


def test_backup_of_a_missing_database_fails_and_writes_nothing(run_module, launcher_env, tmp_path):
    missing = tmp_path / "missing" / "app.db"
    result = run_module("app.backup", launcher_env(DATABASE_PATH=str(missing)))
    assert result.returncode == 1
    assert result.stdout == b""
    assert not missing.exists()


@pytest.mark.parametrize("snapshot", [b"", b"not a database\n", SQLITE_HEADER + bytes(84)], ids=["empty", "text", "header-only"])
def test_restore_rejects_input_that_is_not_a_sqlite_database(run_module, launcher_env, tmp_path, snapshot):
    target = tmp_path / "data" / "app.db"
    result = run_module("app.restore", launcher_env(DATABASE_PATH=str(target)), stdin=snapshot)
    assert result.returncode == 1
    assert not any(target.parent.iterdir())  # neither the database nor a temporary file is left


def test_restore_refuses_to_replace_an_existing_database(app, settings, run_module, launcher_env):
    before = settings.database_path.read_bytes()
    result = run_module("app.restore", launcher_env(), stdin=before)
    assert result.returncode == 1
    assert settings.database_path.read_bytes() == before
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/test_backup_restore.py -v`

Expected: FAIL. Collection stops with `ModuleNotFoundError: No module named 'app.restore'`.

- [ ] **Step 3: Implement `app/backup.py` and `app/restore.py`**

`backup.main`:

1. `settings = get_settings()`, then `configure_logging(settings.log_level, sys.stderr)`.
2. Open the live database read-only as `sqlite3.connect(f"{settings.database_path.resolve().as_uri()}?mode=ro", uri=True)`. A missing file then raises `OperationalError` instead of being created empty (E4-29).
3. Inside `tempfile.TemporaryDirectory()` (under `/tmp` in the image, outside the data volume), back up into `snapshot.db` with `source.backup(target)`. The default `pages=-1` copies the whole database in one step, so the snapshot is consistent (E4-29). Close both connections with `contextlib.closing`.
4. Require `PRAGMA integrity_check` on the copy to return `[("ok",)]`.
5. Copy the file to `sys.stdout.buffer` with `shutil.copyfileobj`, then flush.

Any `sqlite3.Error`, or a failed integrity check, is logged as an `error` (with exception info when there is one) and ends with `raise SystemExit(1)` before anything is written to stdout.

`restore.main`:

1. `settings = get_settings()`, then `configure_logging(settings.log_level, sys.stderr)`; `target = settings.database_path`.
2. If `target.exists()`, log `refusing to restore over an existing database` and exit 1.
3. `target.parent.mkdir(parents=True, exist_ok=True)`, then copy `sys.stdin.buffer` into `tempfile.NamedTemporaryFile(dir=target.parent, delete=False)`. Being in the same directory keeps the final rename on one filesystem.
4. Reject the file unless it starts with `SQLITE_HEADER`, opens without `sqlite3.DatabaseError`, and passes `PRAGMA integrity_check` with `[("ok",)]`. An empty file passes that pragma, and a header-only file raises `file is not a database` (E4-29). Each rejection logs `snapshot rejected` with the reason, and exits 1.
5. `Path(tmp.name).rename(target)`, then log `database restored`.
6. In a `finally`, `unlink(missing_ok=True)` the temporary file, so a rejected snapshot leaves nothing behind.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/test_backup_restore.py -v`

Expected: all pass.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/backup.py template/backend/app/restore.py template/backend/tests/test_backup_restore.py
```

```bash
git commit -m "feat(backend): add backup and restore commands that stream an integrity-checked SQLite snapshot"
```

---

### Task 4: The Dockerfile and `task image:build`

**Decisions:** D4-01 (the four stages, runtime-only installation, UID/GID 10001, the prepared `/data`, the environment, `USER`, `EXPOSE`, `HEALTHCHECK` and exec-form `CMD`; the `.dockerignore` list), D4-05 (the image's `HEALTHCHECK` runs `python -m app.healthcheck`), D4-02 (the `CMD` is `python -m app.serve`), D4-08 (`image:build` tags `<image>:check`), D0-04 (the `IMAGE` variable holds the image sentinel), D0-05 (`Dockerfile` and `.dockerignore` at the application root), D0-09 (`image:build` is a public task), D0-12 (the uv image tag is selected now), D3-01 (pnpm's version is declared once, in `devEngines.packageManager`), D3-02 (the frontend stage runs `pnpm run build`), D2-14 (the uv project and `--locked`), D1-07 (`THIRD-PARTY-NOTICES` goes into the image).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-05 | Deployment | Image | Base image references | Reference Dockerfile base images by version tag alone. | [Official Python image](https://hub.docker.com/_/python) |
| PC-06 | Deployment | Image | Build stages | Build the React SPA in the Node.js frontend stage. Copy the built static assets into the final `FROM python:3.15-slim-trixie` stage with the FastAPI application. | [Official Python image](https://hub.docker.com/_/python) |
| PC-07 | Deployment | Image | Runtime user | Run the application process and startup migrations as a dedicated non-root user with stable UID/GID. Prepare the default named-volume directory with suitable permissions; document ownership requirements for the supported host bind mount. | [Docker runtime user](https://docs.docker.com/build/building/best-practices/#user) |
| LI-01 | Licensing | MIT |  | License the template under MIT, copyright holder `trackness`. Include its copyright and permission notice in each initialized application’s `THIRD-PARTY-NOTICES`, and copy that file into the production image. The consuming project chooses the licence for its own work. | [MIT](https://opensource.org/license/mit) |

**Files:**

- Create: `template/Dockerfile`, `template/.dockerignore`
- Modify: `template/Taskfile.yml`

**Interfaces:**

- Consumes: `frontend/package.json` (`devEngines`, the `build` script), `frontend/pnpm-lock.yaml`, `backend/pyproject.toml` and `uv.lock`, `backend/migrations/`, `THIRD-PARTY-NOTICES`, and `python -m app.serve` and `python -m app.healthcheck` (Task 2).
- Produces:
  - The image layout: `/app/.venv` (runtime dependencies and the `app` package, non-editable), `/app/pyproject.toml`, `/app/migrations/`, `/app/static/` (the Vite build), `/app/THIRD-PARTY-NOTICES`, and `/data` owned by `10001:10001`. User and group `app` are 10001; the working directory is `/app`; the environment sets `PATH=/app/.venv/bin:…`, `DATABASE_PATH=/data/app.db`, `HOST=0.0.0.0` and `STATIC_DIR=/app/static`. Port 8000 is exposed.
  - A top-level `vars:` entry in `template/Taskfile.yml`, `IMAGE: ghcr.io/spa-template-owner/spa-template-app`, and the public task `image:build`, which runs `docker build -t '{{.IMAGE}}:check' .`.

- [ ] **Step 1: Confirm the task is missing**

Run: `task --dir template image:build`

Expected: FAIL with `task: Task "image:build" does not exist`.

- [ ] **Step 2: Write `template/.dockerignore`**

One entry per line: `.git`, `.task`, `**/.env`, `**/node_modules`, `**/.venv`, `**/dist`, `**/__pycache__`, `**/.pytest_cache`, `**/.ruff_cache`, `**/.coverage`, `backend/data`, `frontend/coverage`, `frontend/.tanstack`, `frontend/.vitest`, `frontend/test-results`. These mirror the ignore rules in `template/.gitignore` plus the caches that ignore themselves. Excluding `**/.venv` keeps a host's environment out of the image's `/app/.venv`, and `**/.env` keeps local secrets out of the build context.

- [ ] **Step 3: Write `template/Dockerfile`**

`<uv version>` is the current uv release (https://github.com/astral-sh/uv/releases/latest), the exact tag uv's guide says to pin (E4-03).

```dockerfile
# Dependabot's docker ecosystem updates FROM lines only, so uv's binaries come from a named stage (CI-19).
FROM ghcr.io/astral-sh/uv:<uv version> AS uv

FROM node:26-trixie-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/pnpm-lock.yaml ./
# pnpm's version is declared once, in devEngines.packageManager.
RUN npm install -g pnpm@$(node -p "require('./package.json').devEngines.packageManager.version")
# A full install, which also installs the Node.js that devEngines.runtime declares; the build runs on it.
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm run build

FROM python:3.15-slim-trixie AS backend-build
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
COPY backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

FROM python:3.15-slim-trixie
RUN groupadd --gid 10001 app
RUN useradd --no-log-init --uid 10001 --gid 10001 --no-create-home app
RUN install -d -o 10001 -g 10001 /data
COPY --from=backend-build /app/.venv /app/.venv
COPY backend/pyproject.toml /app/
COPY backend/migrations /app/migrations
COPY --from=frontend /frontend/dist /app/static
COPY THIRD-PARTY-NOTICES /app/
ENV PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/app.db HOST=0.0.0.0 STATIC_DIR=/app/static
WORKDIR /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --start-period=60s CMD ["python", "-m", "app.healthcheck"]
CMD ["python", "-m", "app.serve"]
```

- **The dependency layer** follows uv's intermediate-layer pattern (E4-03), but mounts `pyproject.toml` beside `uv.lock` and uses `--locked`. Mounting only `uv.lock` with `--frozen`, as the guide at uv 0.13.10 does, prints a warning that a lock without a `pyproject.toml` is experimental. Mounting both installs the same packages without that warning, and fails the build on a stale lock at the first layer (E4-20).
- **No `--system` on the user commands:** `useradd --system` warns that UID 10001 is above `SYS_UID_MAX`. `--no-log-init` is Docker's documented workaround for large UIDs (E4-21).
- **`/data`:** `install -d -o 10001 -g 10001` is D4-01's `mkdir` plus `chown` as one command. A new named volume copies this directory's ownership (E4-07, E4-24).
- **`FORWARDED_ALLOW_IPS`** is not repeated here; the launcher's default applies (PC-19).
- **`HEALTHCHECK`:** the 60-second start period covers startup migrations. During it Docker checks every 5 s, its default start interval, and failures do not count; afterwards the defaults apply: every 30 s, 30 s timeout, unhealthy after 3 failures (E4-28). The first check passes about 5 s after Uvicorn starts (E4-24).
- **Network at build time:** `pnpm install` downloads the declared Node.js runtime, and uv downloads wheels.

- [ ] **Step 4: Add `IMAGE` and `image:build` to `template/Taskfile.yml`**

Add a top-level block between `includes:` and `tasks:`:

```yaml
vars:
  IMAGE: ghcr.io/spa-template-owner/spa-template-app
```

Add the task:

```yaml
  image:build:
    desc: Build the production image from the Dockerfile, tagged with the project's image name and ':check'
    cmds:
      - docker build -t '{{.IMAGE}}:check' .
```

- [ ] **Step 5: Build it**

Run: `task --dir template image:build`

Expected: the build succeeds. In the `frontend` stage, `pnpm install --frozen-lockfile` reports `+ node <devEngines.runtime version>`, and `pnpm run build` runs `tsr generate && tsc -b` before `vite build` (FE-63). The `backend-build` stage lists only runtime packages, with no `pytest`, `pytest-cov`, `ruff` or `ty` (BT-03). A frontend probe showed the build running on the declared Node.js, not the image's own (E4-19).

- [ ] **Step 6: Check the image's contents**

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check id`

Expected: `uid=10001(app) gid=10001(app) groups=10001(app)`.

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check python --version`

Expected: `Python 3.15.<n>`, which is BE-01 in the image.

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check python -c "import pytest"`

Expected: FAIL with `ModuleNotFoundError: No module named 'pytest'`, showing only runtime dependencies are installed (BT-03).

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check stat -c %u:%g /data`

Expected: `10001:10001`.

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check ls /app/static /app/static/assets`

Expected: `index.html` and the hashed bundles Vite wrote.

Run: `docker image inspect --format '{{json .Config.Healthcheck}} {{json .Config.Cmd}} {{.Config.User}} {{.Config.WorkingDir}}' ghcr.io/spa-template-owner/spa-template-app:check`

Expected: `{"Test":["CMD","python","-m","app.healthcheck"],"StartPeriod":60000000000} ["python","-m","app.serve"] 10001:10001 /app`.

Record each output for the handoff. Task 5's packaged suite checks the notices file and the running behaviour permanently.

- [ ] **Step 7: Prove a stale lock fails the image build** (BT-02)

Run: `uv add --directory template/backend --frozen idna`

Run: `task --dir template image:build`

Expected: FAIL at the first `uv sync` with ``error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.`` (E4-20).

Run: `git restore template/backend/pyproject.toml`

Run: `task --dir template image:build`

Expected: PASS. Record both outcomes for the handoff.

- [ ] **Step 8: Run the template checks**

Run: `task --dir template --list`

Expected: `* image:build:` with its description (CI-14).

Run: `task test`

Expected: all pass, `1 deselected`. The rendered `Taskfile.yml` carries the substituted image, and no sentinel text is left over.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 9: Commit**

```bash
git add template/Dockerfile template/.dockerignore template/Taskfile.yml
```

```bash
git commit -m "feat(image): build the production image with a Node frontend stage, uv runtime install and non-root user"
```

---

### Task 5: `compose.yaml`, `task image:check` and the packaged lifecycle suite

**Decisions:** D4-04 (`compose.yaml` exactly as designed), D4-08 (`image:check`, `CHECK_IMAGE`, `compose.check.yaml`, the project `<slug>-check`, `up --wait`, `defer` cleanup, the pytest suite's nine checks, port 8000 failing fast), D4-06 (backup through `exec -T`, restore through `run --rm --no-deps -T` into a fresh volume), D4-02 (one process, which migrates on every start), D4-05 (healthy means migrated and serving), D0-10 (`stop_grace_period: 30s` exceeds the budget, and a test fails if the defaults reach it), D0-04 (the image and project sentinels), D0-05 (`compose.yaml` at the root), D0-09 (`image:check` is public), D0-11 (packaged suites run only in `image:check`; LI-01 completed here), D0-14 (`owners` data written, backed up and restored).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-01 | Deployment | Container | Single application container | Deploy the generated application as exactly one container. All included runtime features operate within that application container. |  |
| PC-02 | Deployment | Container | External operator services | Operator-owned external identity providers, reverse proxies and telemetry destinations remain supported without becoming services in the generated deployment. |  |
| PC-03 | Deployment | Container | Shutdown | Run the settings-aware Uvicorn launcher as the container’s main process, without a separate worker or process supervisor. Use FastAPI lifespan to shut down the scheduler and application resources. Set an explicit Compose `stop_grace_period` that exceeds the configured application shutdown budget, including job completion and telemetry flushing; work exceeding that budget may be interrupted. | [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [Uvicorn shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-04 | Deployment | Container | Lifecycle verification | Against the shipped production image, verify startup, restart after unexpected application-process exit and intentional stopping within the configured shutdown budget. Scheduled-job execution and in-flight completion are covered by Backend → Scheduled jobs → APScheduler → Logging and verification. | [Compose restart](https://docs.docker.com/reference/compose-file/services/#restart) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-07 | Deployment | Image | Runtime user | Run the application process and startup migrations as a dedicated non-root user with stable UID/GID. Prepare the default named-volume directory with suitable permissions; document ownership requirements for the supported host bind mount. | [Docker runtime user](https://docs.docker.com/build/building/best-practices/#user) |
| PC-13 | Database | SQLite | Persistence | Mount the SQLite data directory on a Docker-managed local named volume by default. Document how to bind-mount a local host directory at the same container path instead. Include bind-mount ownership and permission setup in the application README. | [Docker volumes](https://docs.docker.com/engine/storage/volumes/) · [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) |
| PC-14 | Database | Alembic | Migration execution | On production application-container startup, run `alembic upgrade head` before starting Uvicorn. If migration fails, exit with a non-zero status. Run migrations once per container startup. | [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html) · [FastAPI container startup](https://fastapi.tiangolo.com/deployment/docker/) |
| PC-16 | Deployment | Hosting | Single host | Support running the application on one Docker host. | [Compose in production](https://docs.docker.com/compose/how-tos/production/) |
| PC-24 | Operations | Health | Container and browser checks | Use this endpoint for the production image’s Docker health check and the home page’s API connectivity check through the generated client. A successful response after container startup indicates that the startup migrations completed and FastAPI is serving. | [Docker HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck) |
| PC-31 | Deployment | Compose | Service definition | Ship a one-service `compose.yaml` in generated projects. After successful migrations, run the web application with its in-process scheduler. | [Compose application model](https://docs.docker.com/compose/intro/compose-application-model/) |
| PC-32 | Deployment | Compose | Restart policy | Set `restart: unless-stopped` in the Compose service. Document automatic recovery after container exit or Docker restart, and intentional operator stops. | [Compose restart](https://docs.docker.com/reference/compose-file/services/#restart) |
| PC-33 | Deployment | Compose | HTTP publication | Publish the application’s HTTP port on the host’s network interfaces by default so a browser on another machine can reach it using the Docker host’s address. | [Compose ports](https://docs.docker.com/reference/compose-file/services/#ports) |
| PC-35 | Deployment | Compose | Operator launch | The operator downloads the generated project’s `compose.yaml`, whose `image:` is `ghcr.io/<owner>/<repo>:latest`, and runs `docker compose up -d` in that directory. Compose pulls the image and mounts the default local named volume containing the application SQLite database. No source checkout or local build is required. To run a newer image, the operator runs `docker compose pull` and then `docker compose up -d`. | [Compose up](https://docs.docker.com/reference/cli/docker/compose/up/) · [Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/) |
| PC-38 | Database | SQLite | Snapshot command | Document and ship an on-demand backup command an operator can run from the Compose deployment without a source checkout. It writes a consistent snapshot of the running database to an operator-selected destination outside the application data volume. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-39 | Database | SQLite | Restore verification | Document and test restoring into a fresh volume with the application container stopped, restarting it and verifying the recovered data. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| LI-01 | Licensing | MIT |  | License the template under MIT, copyright holder `trackness`. Include its copyright and permission notice in each initialized application’s `THIRD-PARTY-NOTICES`, and copy that file into the production image. The consuming project chooses the licence for its own work. | [MIT](https://opensource.org/license/mit) |

**Files:**

- Create: `template/compose.yaml`, `template/backend/tests/packaged/compose.check.yaml`, `template/backend/tests/packaged/conftest.py`, `template/backend/tests/packaged/test_packaged.py`, `template/backend/tests/test_compose.py`
- Modify: `template/Taskfile.yml`

**Interfaces:**

- Consumes: the image and `image:build` (Task 4); `app.backup` and `app.restore` (Task 3); `Settings` (SP2); the `packaged` marker (SP2).
- Produces:
  - `compose.yaml`, exactly D4-04's file. One service, `app`, with no `build` key; the image referenced literally; `restart: unless-stopped`; `"8000:8000"`; the optional `.env`; the named volume `data` on `/data`; `stop_grace_period: 30s`. The health check is the image's own.
  - `backend/tests/packaged/compose.check.yaml`, which overrides only the image: `services: {app: {image: "${CHECK_IMAGE:?set CHECK_IMAGE to the image under test}"}}`. Compose replaces a single-value field such as `image` (E4-14), and refuses to run without `CHECK_IMAGE` (E4-25). SP7's `compose.auth.yaml` sits beside it.
  - The public task `image:check`. Its `env` block sets `CHECK_IMAGE` (the caller's value, or `<IMAGE>:check`), `COMPOSE_PROJECT_NAME: spa-template-app-check`, `COMPOSE_FILE` (the absolute paths of `compose.yaml` and `compose.check.yaml`, joined by `:`), and `BASE_URL` and `API_BASE_URL` as `http://localhost:8000`. Every `docker compose` call inside it therefore addresses the check project without `-p` or `-f`, whether Task or a test runs it (E4-25, E4-26). An explicit `-f` still wins over `COMPOSE_FILE`.
  - Fixtures in `backend/tests/packaged/conftest.py`:
    - `compose`, returning `compose(*args: str, stdin: IO[bytes] | None = None, stdout: IO[bytes] | None = None, check: bool = True) -> str`. It runs `docker compose <args>` and returns its stdout as text, or `""` when `stdout` is redirected. With `check`, a non-zero exit fails the test with the command and its stderr.
    - `inspect`, returning `inspect(template: str) -> str`: `docker inspect --format <template> <id>`, where the ID is `compose("ps", "--all", "--quiet", "app")`, stripped. `--all` keeps a stopped container visible (E4-25).
  - The suite `backend/tests/packaged/test_packaged.py` (marker `packaged`), which SP5 and SP6 extend: SP6 asserts its `scheduler stopped` event in the stop test. SP7 adds its authentication-enabled run as a second Compose run inside `image:check`, with its own `compose.auth.yaml` beside `compose.check.yaml` (D7-06).

- [ ] **Step 1: Write the failing grace-period test** in `tests/test_compose.py` (D0-10)

```python
import re
from pathlib import Path

from app.settings import Settings

APP = Path(__file__).resolve().parents[2]


def test_the_default_shutdown_budget_is_below_the_stop_grace_period():
    compose = (APP / "compose.yaml").read_text(encoding="utf-8")
    (grace,) = re.findall(r"^    stop_grace_period: (\d+)s$", compose, re.MULTILINE)
    defaults = Settings()
    assert defaults.shutdown_drain_timeout + defaults.shutdown_cleanup_timeout < int(grace)
```

Run: `uv run --directory template/backend pytest tests/test_compose.py -v`

Expected: FAIL with `FileNotFoundError` for `compose.yaml`.

- [ ] **Step 2: Write `compose.yaml` and `compose.check.yaml`**

`template/compose.yaml`, exactly as D4-04 gives it:

```yaml
services:
  app:
    image: ghcr.io/spa-template-owner/spa-template-app:latest
    restart: unless-stopped
    ports:
      - "8000:8000"
    env_file:
      - path: .env
        required: false
    volumes:
      - data:/data
    stop_grace_period: 30s
volumes:
  data:
```

`template/backend/tests/packaged/compose.check.yaml`:

```yaml
services:
  app:
    image: ${CHECK_IMAGE:?set CHECK_IMAGE to the image under test}
```

Run: `uv run --directory template/backend pytest tests/test_compose.py -v`

Expected: PASS (10 + 15 < 30).

- [ ] **Step 3: Write the packaged fixtures and the failing suite**

Write `backend/tests/packaged/conftest.py` with the `compose` and `inspect` fixtures from the Interfaces block. Then write `backend/tests/packaged/test_packaged.py`. Its tests run in file order, and each leaves the service running and healthy, which is why the suite runs last in `image:check`.

```python
import json
import os
import time
import uuid
from pathlib import Path

import httpx2
import pytest

pytestmark = pytest.mark.packaged
APP = Path(__file__).resolve().parents[3]
UP = ("up", "--detach", "--wait", "--wait-timeout", "120")


def api(method: str, path: str, **kwargs) -> httpx2.Response:
    return httpx2.request(method, os.environ["BASE_URL"] + path, **kwargs)


def owner_exists(name: str) -> bool:
    return any(owner["name"] == name for owner in api("GET", "/api/owners").json())


def test_the_application_and_its_migrations_run_as_the_dedicated_user(compose):
    status = compose("exec", "-T", "app", "cat", "/proc/1/status")
    assert "Uid:\t10001\t10001\t10001\t10001" in status
    assert "Gid:\t10001\t10001\t10001\t10001" in status
    assert compose("exec", "-T", "app", "stat", "-c", "%u:%g", "/data/app.db").strip() == "10001:10001"


def test_startup_migrations_reached_head(compose):
    assert "(head)" in compose("exec", "-T", "app", "alembic", "current")


def test_an_owner_is_written_to_the_named_volume(inspect):
    name = f"Packaged {uuid.uuid4()}"
    assert api("POST", "/api/owners", json={"name": name, "pets": []}).status_code == 201
    assert owner_exists(name)
    (data,) = [mount for mount in json.loads(inspect("{{json .Mounts}}")) if mount["Destination"] == "/data"]
    assert (data["Type"], data["Name"]) == ("volume", f"{os.environ['COMPOSE_PROJECT_NAME']}_data")


def test_the_started_service_is_healthy(inspect):
    assert inspect("{{.State.Health.Status}}") == "healthy"
    assert api("GET", "/healthz").json() == {"status": "ok"}


def test_an_exit_docker_did_not_initiate_is_restarted(compose, inspect):
    restarts = int(inspect("{{.RestartCount}}"))
    kill = "import os, signal; os.kill(1, signal.SIGTERM)"
    compose("exec", "-T", "app", "python", "-c", kill, check=False)  # the exec may end with PID 1
    deadline = time.monotonic() + 120
    while inspect("{{.RestartCount}} {{.State.Health.Status}}") != f"{restarts + 1} healthy":
        if time.monotonic() > deadline:
            pytest.fail(compose("logs", "--no-log-prefix", "app"))
        time.sleep(1)


def test_an_intentional_stop_finishes_within_the_shutdown_budget(compose, inspect):
    budget = float(compose("exec", "-T", "app", "python", "-c", "from app.settings import get_settings; s = get_settings(); print(s.shutdown_drain_timeout + s.shutdown_cleanup_timeout)"))
    shipped = json.loads(compose("-f", str(APP / "compose.yaml"), "config", "--format", "json"))
    grace = int(shipped["services"]["app"]["stop_grace_period"].removesuffix("s"))
    restarts = int(inspect("{{.RestartCount}}"))
    shutdowns = compose("logs", "--no-log-prefix", "app").count("Application shutdown complete.")
    started = time.monotonic()
    compose("stop")
    assert time.monotonic() - started < budget < grace
    assert inspect("{{.State.Status}} {{.State.ExitCode}} {{.RestartCount}}") == f"exited 0 {restarts}"
    assert compose("logs", "--no-log-prefix", "app").count("Application shutdown complete.") == shutdowns + 1
    compose(*UP)


def test_a_backup_restores_into_a_fresh_volume(compose, tmp_path):
    name = f"Restored {uuid.uuid4()}"
    assert api("POST", "/api/owners", json={"name": name, "pets": []}).status_code == 201
    snapshot = tmp_path / "app-backup.db"
    with snapshot.open("wb") as out:
        compose("exec", "-T", "app", "python", "-m", "app.backup", stdout=out)
    assert snapshot.read_bytes().startswith(b"SQLite format 3\x00")
    compose("down", "--volumes")
    with snapshot.open("rb") as backup:
        compose("run", "--rm", "--no-deps", "-T", "app", "python", "-m", "app.restore", stdin=backup)
    compose(*UP)
    assert owner_exists(name)


def test_the_shipped_deployment_is_one_service_from_a_published_image(compose):
    shipped = ("-f", str(APP / "compose.yaml"), "config")
    assert compose(*shipped, "--services").splitlines() == ["app"]
    app = json.loads(compose(*shipped, "--format", "json"))["services"]["app"]
    assert "build" not in app
    assert app["image"].startswith("ghcr.io/")
    assert app["image"].endswith(":latest")
    assert app["restart"] == "unless-stopped"
    assert [(port["target"], port["published"], port.get("host_ip")) for port in app["ports"]] == [(8000, "8000", None)]


def test_the_image_carries_the_third_party_notices(compose):
    notices = (APP / "THIRD-PARTY-NOTICES").read_text(encoding="utf-8")
    assert compose("exec", "-T", "app", "cat", "/app/THIRD-PARTY-NOTICES") == notices
```

What each test proves, in the design's order (D4-08):

1. The application, and the migrations it runs before serving, run as UID/GID 10001 (PC-07).
2. `alembic current` reports `(head)` (PC-14).
3. A write lands on the named volume `<project>_data` (PC-13). Tests 1–3 back PC-37, which SP8 owns.
4. The service is healthy (PC-24).
5. SIGTERM from inside the container is an exit Docker did not initiate; the restart count rises and the service is healthy again (PC-04, PC-32). Docker restarts even a container that has been up less than 10 seconds (E4-24).
6. An intentional `stop` finishes within the container's own configured budget, which D0-10 keeps below the grace period, with exit 0 rather than 137, no restart, and one more `Application shutdown complete.` (PC-03, PC-04).
7. Backup, then the documented restore into a fresh volume, recovers the owner (PC-38, PC-39).
8. The shipped file is one service with no `build`, a published image, `unless-stopped`, and port 8000 on all interfaces, since no `host_ip` is set (PC-01, PC-31, PC-33, PC-35; CI-05 in SP8).
9. `/app/THIRD-PARTY-NOTICES` equals the application's file, which completes LI-01 (D0-11).

- [ ] **Step 4: Add `image:check` to `template/Taskfile.yml`**

```yaml
  image:check:
    desc: Run the packaged checks against CHECK_IMAGE, or against a fresh image:build when it is unset (needs Docker and port 8000)
    env:
      CHECK_IMAGE: '{{.CHECK_IMAGE | default (print .IMAGE ":check")}}'
      COMPOSE_PROJECT_NAME: spa-template-app-check
      COMPOSE_FILE: '{{.ROOT_DIR}}/compose.yaml:{{.ROOT_DIR}}/backend/tests/packaged/compose.check.yaml'
      BASE_URL: http://localhost:8000
      API_BASE_URL: http://localhost:8000
    preconditions:
      - sh: uv run --no-project --python 3.15 python -c 'import socket, sys; sys.exit(socket.socket().connect_ex(("127.0.0.1", 8000)) == 0)'
        msg: Port 8000 is already in use, for example by task dev's backend. Stop that process, then run task image:check again.
    cmds:
      - task: image:build
        if: '[ -z "{{.CHECK_IMAGE}}" ]'
      - defer: docker compose down --volumes
      - docker compose up --detach --wait --wait-timeout 120
      - uv run --directory backend pytest -m packaged --no-cov
```

- **`if:`** sees the caller's `CHECK_IMAGE`, not the task's own `env` default, so `image:build` runs only when none was given (E4-26). SP8 passes a pushed digest this way.
- **`defer`** is registered before `up`, so a failed `--wait` is cleaned up too; it runs after a later command fails (E4-16, E4-26). D4-08 lists the two steps the other way round, but the outcome is the same, and cleanup is guaranteed.
- **The precondition** runs before the build, so a taken port fails at once (E4-27).
- **`--no-cov`:** coverage measures nothing here, as in `check:dev`.

- [ ] **Step 5: Run the suite and see it pass**

Run: `task --dir template image:check`

Expected: the build (or a cached build), `Container spa-template-app-check-app-1 Healthy`, then `9 passed` from pytest. The deferred `down --volumes` removes the container, network and volume.

- [ ] **Step 6: Prove the restart and notices checks fail when they should**

In `template/compose.yaml`, change `restart: unless-stopped` to `restart: "no"`.

Run: `task --dir template image:check`

Expected: FAIL in `test_an_exit_docker_did_not_initiate_is_restarted`, at the deadline, with the service's log as the message (it ends with `Finished server process`). The tests after it fail too, because the service stays down, and `test_the_shipped_deployment_is_one_service_from_a_published_image` also fails on `restart`.

Run: `git restore template/compose.yaml`

- [ ] **Step 7: Prove a failing startup migration stops the container** (PC-14, design §7)

Run: `uv run --directory template/backend alembic heads`

Create `template/backend/migrations/versions/zz_fail_on_purpose.py`: a revision with `revision = "fail_on_purpose"`, `down_revision` set to the head just printed, and an `upgrade()` that raises `RuntimeError("migration made to fail on purpose")`.

Run: `task --dir template image:build`

Run: `docker run --rm ghcr.io/spa-template-owner/spa-template-app:check`

Expected: exit status 1. The output holds a JSON record with `"event": "startup migration failed"` and the `RuntimeError` in `exception`, and no `Started server process` line (E4-24).

Run: `rm template/backend/migrations/versions/zz_fail_on_purpose.py`

Run: `task --dir template image:build`

Record the outcome for the handoff.

- [ ] **Step 8: Prove `CHECK_IMAGE` skips the build**

Run: `env CHECK_IMAGE=ghcr.io/spa-template-owner/spa-template-app:check task --dir template image:check`

Expected: no `task: [image:build]` line, then `9 passed`.

- [ ] **Step 9: Prove a taken port fails fast** (Review Focus)

In a second terminal, run `uv run --no-project --python 3.15 python -m http.server --bind 127.0.0.1 8000`.

Run: `task --dir template image:check`

Expected: FAIL at once with `task: Port 8000 is already in use, for example by task dev's backend. Stop that process, then run task image:check again.`, before any build. Then stop the listener with Ctrl-C.

- [ ] **Step 10: Run the template checks**

Run: `task --dir template check`

Expected: all pass, `test_compose.py` included; the packaged tests are deselected.

Run: `task --dir template --list`

Expected: `* image:build:` and `* image:check:` with their descriptions.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 11: Commit**

```bash
git add template/compose.yaml template/Taskfile.yml template/backend/tests/test_compose.py template/backend/tests/packaged
```

```bash
git commit -m "feat(image): ship compose.yaml and check the packaged lifecycle, backup and restore with task image:check"
```

---

### Task 6: The Playwright `packaged` project and the packaged contract run

**Decisions:** D4-08 (the Playwright `packaged` suite's checks and the contract run with `API_BASE_URL`, before pytest), D3-11 (`playwright.config.ts` keeps `BASE_URL`, and `e2e/first-run.spec.ts` stays runnable alone), D3-10 (the `browser` project runs only `*.contract.test.tsx` against a running instance when `API_BASE_URL` is set), D3-02 (the `e2e` script stays the one definition, and tasks pass `--project`), D3-07 (the router's not-found page), D3-08 (the home page's "API connected"), D0-07 (one origin; unknown `/api/` paths keep the API's 404), D0-11 (the `packaged` project runs only in `image:check`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-19 | Testing | Playwright | Packaged application smoke test | In CI, run a small smoke test against the built release image to verify that it serves the React UI and FastAPI API together. Extend the packaged-app smoke test with the SPA delivery direct-link/reload and backend/static-path separation checks. | [Playwright base URL and web server](https://playwright.dev/docs/test-webserver) |
| PC-08 | Deployment | Image | HTTP origin | Serve the SPA and API from the same HTTP origin. | [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) · [Starlette static files](https://starlette.dev/staticfiles/) |
| PC-09 | HTTP | SPA | History fallback | Serve the SPA entry HTML for GET/HEAD browser navigation requests so direct links and reloads work on nested routes. Serve the Vite build output with FastAPI’s `app.frontend()`, which checks path operations first and uses its fallback only for GET and HEAD requests that explicitly accept HTML. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-10 | HTTP | SPA | Entry HTML caching | Send every SPA entry HTML response with `Cache-Control: no-cache` so caches revalidate it and browsers load the current image’s hashed assets after a newer image starts. Verify the header against the packaged application at `/` and on a nested-route direct link. | [Vite load error handling](https://vite.dev/guide/build.html#load-error-handling) · [RFC 9111 no-cache](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.4) |
| PC-11 | HTTP | SPA | Backend and asset separation | Keep backend endpoints, authentication endpoints and static assets handled separately, preserving their normal responses and errors. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-12 | HTTP | SPA | Packaged verification | Verify direct navigation and reload against the packaged application, including unknown API paths and missing assets. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |

**Files:**

- Create: `template/frontend/e2e/packaged/smoke.spec.ts`
- Modify: `template/frontend/playwright.config.ts`, `template/frontend/Taskfile.yml`, `template/Taskfile.yml`, `template/README.md`

**Interfaces:**

- Consumes: `projectName` (SP3), the router's `RouteNotFound` heading `Page not found` (SP3), the home page's `role="status"` with `API connected` (SP3), the `browser` Vitest project and `API_BASE_URL` (SP3), and `image:check` (Task 5).
- Produces:
  - `playwright.config.ts` with root `testDir: './e2e'` and `use.baseURL` unchanged, and `projects: [{ name: 'dev', testIgnore: ['packaged/**'] }, { name: 'packaged', testDir: './e2e/packaged' }]`. `pnpm exec playwright test e2e/first-run.spec.ts` still selects exactly that file, in `dev` (E4-30). SP7 adds its `auth` project (`testDir: './e2e/auth'`) and `'auth/**'` to `dev`'s `testIgnore`.
  - `frontend:e2e` runs `pnpm run e2e --project dev`. pnpm passes options after the script name to the script (E4-30).
  - `image:check` runs, after `up` and before pytest: `pnpm --dir frontend run e2e --project packaged`, then `pnpm --dir frontend exec vitest run --project browser contract`.

- [ ] **Step 1: Write the failing smoke spec** in `template/frontend/e2e/packaged/smoke.spec.ts`

`/nested/route` is a path the SPA does not define, so the router's not-found page is the expected result (design §10).

```ts
import { expect, test } from '@playwright/test'
import { projectName } from '../../src/project'

test('the packaged SPA shows the name, reaches the API and sends / with no-cache', async ({ page }) => {
  const home = await page.goto('/')
  expect(home?.headers()['cache-control']).toBe('no-cache')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(projectName)
  await expect(page.getByRole('status')).toHaveText('API connected')
})

test('a direct link to a nested route returns the SPA, also after a reload', async ({ page }) => {
  const direct = await page.goto('/nested/route')
  expect(direct?.status()).toBe(200)
  expect(direct?.headers()['cache-control']).toBe('no-cache')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  const reloaded = await page.reload()
  expect(reloaded?.status()).toBe(200)
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
})

test('an unknown API path keeps the API’s 404 for a browser navigation', async ({ request }) => {
  const response = await request.get('/api/does-not-exist', { headers: { Accept: 'text/html' } })
  expect(response.status()).toBe(404)
  expect(response.headers()['content-type']).toBe('application/problem+json')
})

test('a missing asset is a 404 when requested as a browser loads scripts', async ({ request }) => {
  const response = await request.get('/assets/does-not-exist.js', { headers: { Accept: '*/*' } })
  expect(response.status()).toBe(404)
  expect(response.headers()['content-type']).toBe('application/problem+json')
})

test('/healthz answers JSON', async ({ request }) => {
  const response = await request.get('/healthz')
  expect(await response.json()).toEqual({ status: 'ok' })
})
```

Playwright lower-cases response header names (E4-30).

- [ ] **Step 2: Run it to see it fail**

Run: `pnpm --dir template/frontend exec playwright test --list --project packaged`

Expected: FAIL with `Error: Project(s) "packaged" not found` (E4-30).

- [ ] **Step 3: Add the projects and wire the runs**

Write the `projects` array from the Interfaces block into `playwright.config.ts`. In `template/frontend/Taskfile.yml`, change `e2e`'s command to `pnpm run e2e --project dev` and its `desc` to `Run the dev-server Playwright tests against BASE_URL (default http://localhost:5173; start task dev first)`. In `image:check`, insert the two commands from the Interfaces block between `docker compose up …` and `uv run --directory backend pytest …`. The contract run selects only `*.contract.test.tsx`, so component tests are not repeated per architecture (PC-36, SP8).

Run: `pnpm --dir template/frontend exec playwright test --list --project packaged`

Expected: the five tests, each prefixed `[packaged] › packaged/smoke.spec.ts`.

Run: `pnpm --dir template/frontend exec playwright test --list e2e/first-run.spec.ts`

Expected: `[dev] › first-run.spec.ts … › the first page shows the project name and a connected API` and `Total: 1 test in 1 file`.

- [ ] **Step 4: Run the packaged checks**

Run: `task --dir template image:check`

Expected: Playwright's `5 passed` in Chromium, then Vitest's `browser` project with the contract tests passing (`Test Files  1 passed`) against `http://localhost:8000`, then pytest's `9 passed`.

- [ ] **Step 5: Prove the separation check fails when it should**

In `template/backend/app/frontend.py`, set `RESERVED_PREFIXES` to `()`.

Run: `task --dir template image:check`

Expected: FAIL in `an unknown API path keeps the API’s 404 for a browser navigation`: the status is 200, because the SPA swallowed the API path. The image is rebuilt first, since `CHECK_IMAGE` is unset.

Run: `git restore template/backend/app/frontend.py`

Record the outcome for the handoff.

- [ ] **Step 6: Document the checks**

In `template/README.md`'s `## Checks`, change the `task frontend:e2e` line to say it runs the `dev` project against `BASE_URL`. Then add one item: `task image:check` builds the production image (`task image:build`) and runs the packaged checks against it through `compose.yaml`:

- the Playwright `packaged` project: UI and API together, a nested-route direct link and reload, `no-cache` entry HTML, an unknown API path, a missing asset;
- the contract tests against the container;
- the pytest `packaged` suite: non-root user, migrations, writes on the named volume, health, restart, stop within the budget, backup and restore, one service, notices.

It needs Docker and a free port 8000, and removes its containers and volume afterwards. `CHECK_IMAGE=<image> task image:check` checks an existing image instead of building one.

- [ ] **Step 7: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. `check:dev` still runs `e2e/first-run.spec.ts` (`1 passed`), and `tsc -b` type-checks the new spec through `tsconfig.test.json`.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 8: Commit**

```bash
git add template/frontend/playwright.config.ts template/frontend/e2e/packaged/smoke.spec.ts template/frontend/Taskfile.yml template/Taskfile.yml template/README.md
```

```bash
git commit -m "test(image): smoke-test SPA delivery and the API contract against the packaged image"
```

---

### Task 7: The template's `verify:image` task

**Decisions:** D4-08 (`verify:image` initializes an application, then runs its `task setup` and `task image:check`; SP8's template CI runs it per architecture), D1-08 (a template check that materializes an application uses `initialized_app`, registers its own marker, and is deselected by `task test`), D0-11 (acceptance on initialized output), D0-04 (the maximum-length, non-ASCII identifiers give the 70-character project name `<slug>-check`, E4-24).

**Files:**

- Create: `initializer/tests/test_verify_image.py`
- Modify: `Taskfile.yml` (repository root), `initializer/pyproject.toml`, `initializer/tests/test_taskfile.py`, `AGENTS.md` (repository root, template-only)

**Interfaces:**

- Consumes: the `initialized_app` fixture and SP1's `[tool.pytest]` with `strict = true` (E1-11).
- Produces:
  - The pytest marker `image`, registered as `"image: materializes an application and runs its own setup and image:check tasks (task verify:image)"`.
  - `task test` runs `uv run pytest -m "not verify and not image"` in `initializer/`.
  - `task verify:image` runs `uv run pytest -m image -s` in `initializer/`.
  - `initializer/tests/test_verify_image.py::test_initialized_application_passes_its_image_checks`.

- [ ] **Step 1: Make the discovery test expect the new task**

In `initializer/tests/test_taskfile.py`, change the expected set to `{"init", "test", "verify", "verify:image"}`. The existing pattern `^\* (\S+?):\s+\S` captures `verify:image` from `* verify:image:   …`.

Run: `uv run --directory initializer pytest tests/test_taskfile.py -v`

Expected: FAIL; `verify:image` is missing.

- [ ] **Step 2: Register the marker and add the task**

Append the marker to `markers` in `initializer/pyproject.toml`. In the root `Taskfile.yml`, change `test`'s command to `uv run pytest -m "not verify and not image"`, and add:

```yaml
  verify:image:
    desc: Initialize an application in a temporary directory and run its own setup and image:check tasks (needs Docker)
    dir: initializer
    cmds:
      - uv run pytest -m image -s
```

In the template-only root `AGENTS.md`, change SP1's sentence about `task --list` so it names `init`, `test`, `verify` and `verify:image`, and add one sentence: scaffold changes that affect the image, `compose.yaml` or the packaged checks must also pass `task verify:image`, which needs Docker (RI-02, D1-09).

- [ ] **Step 3: Write the acceptance test** in `initializer/tests/test_verify_image.py`

```python
import subprocess

import pytest


@pytest.mark.image
def test_initialized_application_passes_its_image_checks(initialized_app):
    print(f"\nInitialized application: {initialized_app}")
    subprocess.run(["task", "setup"], cwd=initialized_app, check=True)
    subprocess.run(["task", "image:check"], cwd=initialized_app, check=True)
```

- [ ] **Step 4: Run them**

Run: `uv run --directory initializer pytest tests/test_taskfile.py -v`

Expected: PASS.

Run: `task test`

Expected: all pass, with `2 deselected`.

Run: `task verify:image`

Expected: `1 passed`. The streamed output shows the application's `task setup`, the image built as `ghcr.io/verify-owner/verify.max_length-repository-xxx…:check`, the Compose project `verify-max-length-repository-xxx…-check` becoming healthy, and the three packaged suites passing.

- [ ] **Step 5: Commit**

```bash
git add Taskfile.yml AGENTS.md initializer/pyproject.toml initializer/tests/test_taskfile.py initializer/tests/test_verify_image.py
```

```bash
git commit -m "feat(initializer): add task verify:image to run image:check in an initialized application"
```

---

### Task 8: Operator documentation

**Decisions:** D4-07 (the README sections), D4-06 (the backup command and the four-step restore), D4-04 (what `compose.yaml` does and the loopback alternative for `ports`), D0-10 (the budget and `stop_grace_period`), D0-08 (deployments take settings from `.env` beside `compose.yaml`), D2-15 (SP2's Configuration, Reverse proxy and Error responses sections stay where they are), D3-15 (SP3's README and `AGENTS.md.tmpl` structure).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-02 | Deployment | Container | External operator services | Operator-owned external identity providers, reverse proxies and telemetry destinations remain supported without becoming services in the generated deployment. |  |
| PC-07 | Deployment | Image | Runtime user | Run the application process and startup migrations as a dedicated non-root user with stable UID/GID. Prepare the default named-volume directory with suitable permissions; document ownership requirements for the supported host bind mount. | [Docker runtime user](https://docs.docker.com/build/building/best-practices/#user) |
| PC-13 | Database | SQLite | Persistence | Mount the SQLite data directory on a Docker-managed local named volume by default. Document how to bind-mount a local host directory at the same container path instead. Include bind-mount ownership and permission setup in the application README. | [Docker volumes](https://docs.docker.com/engine/storage/volumes/) · [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) |
| PC-15 | Database | Alembic | Upgrade coordination | Document stopping the application container before upgrades that change the schema, so application requests and scheduled jobs finish or stop before migrations begin. | [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html) |
| PC-16 | Deployment | Hosting | Single host | Support running the application on one Docker host. | [Compose in production](https://docs.docker.com/compose/how-tos/production/) |
| PC-17 | Deployment | Hosting | Operator setup | Document connecting its HTTP endpoint to an operator-managed reverse proxy. The operator supplies the host, domain, DNS and HTTPS. | [Compose in production](https://docs.docker.com/compose/how-tos/production/) · [FastAPI HTTPS deployment](https://fastapi.tiangolo.com/deployment/https/) |
| PC-32 | Deployment | Compose | Restart policy | Set `restart: unless-stopped` in the Compose service. Document automatic recovery after container exit or Docker restart, and intentional operator stops. | [Compose restart](https://docs.docker.com/reference/compose-file/services/#restart) |
| PC-35 | Deployment | Compose | Operator launch | The operator downloads the generated project’s `compose.yaml`, whose `image:` is `ghcr.io/<owner>/<repo>:latest`, and runs `docker compose up -d` in that directory. Compose pulls the image and mounts the default local named volume containing the application SQLite database. No source checkout or local build is required. To run a newer image, the operator runs `docker compose pull` and then `docker compose up -d`. | [Compose up](https://docs.docker.com/reference/cli/docker/compose/up/) · [Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/) |
| PC-38 | Database | SQLite | Snapshot command | Document and ship an on-demand backup command an operator can run from the Compose deployment without a source checkout. It writes a consistent snapshot of the running database to an operator-selected destination outside the application data volume. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-39 | Database | SQLite | Restore verification | Document and test restoring into a fresh volume with the application container stopped, restarting it and verifying the recovered data. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-40 | Database | SQLite | Scheduling | Each deployment owns backup scheduling. |  |

**Files:**

- Modify: `template/README.md`, `template/AGENTS.md.tmpl` (never hard-wrapped)

**Interfaces:**

- Consumes: every command from Tasks 1–7; SP2's `## Configuration` (with `### Shutdown budget`), `## Reverse proxy` and `## Error responses`; SP3's `## Prerequisites`, `## Checks` and `## Updating toolchain versions`.
- Produces: the README section `## Deployment` and its subsections, and the agent section `## Production image`. SP5 and SP7 add their deployment settings to `## Configuration`, and SP8 adds "Publishing".

- [ ] **Step 1: Amend the existing sections**

- `## Prerequisites`: the Docker item becomes "Docker with Docker Compose 2.24.0 or later, for `task image:build` and `task image:check`" (E4-11).
- `## Configuration`: add one paragraph saying that the image sets `DATABASE_PATH=/data/app.db`, `HOST=0.0.0.0` and `STATIC_DIR=/app/static`. In a deployment, settings go in `.env` beside `compose.yaml`, one `NAME=value` per line, and `docker compose up -d` applies them by recreating the container. Inside the container `PORT` stays 8000, or the `ports:` mapping must change with it.
- `### Shutdown budget`: add that `compose.yaml` sets `stop_grace_period: 30s`, which exceeds the default 25-second budget. Docker kills anything still running after 30 s. Raising either timeout so that their sum reaches 30 s requires raising `stop_grace_period` above it (PC-03).

- [ ] **Step 2: Write `## Deployment`** after `## Error responses` and before `## Updating toolchain versions`

1. **Introduction:** the application ships as one image, `ghcr.io/spa-template-owner/spa-template-app:latest`, run by one Compose service, `app`, on one Docker host (PC-16). Identity providers, reverse proxies and telemetry destinations stay outside the deployment and are reached through settings (PC-02).
2. **`### Running it`:** copy this repository's `compose.yaml` into an empty directory on the Docker host, optionally create `.env` beside it, then run `docker compose up -d`. Compose pulls the image and creates the named volume for the database; no checkout or build is needed (PC-35). Port 8000 is published on every host interface, so other machines reach `http://<docker-host>:8000`. Repeat Docker's warning that a published port bypasses host firewall rules, and show `"127.0.0.1:8000:8000"` for keeping it local, for example behind a reverse proxy on the same host (E4-15).
3. **`### Startup and health`:** every start runs `alembic upgrade head` before serving. If a migration fails, the container logs `startup migration failed` with the cause, exits with status 1, and Docker keeps restarting it until the cause is fixed (E4-24); `docker compose logs app` shows the error. `docker compose ps` shows `health: starting` until `/healthz` first answers, then `healthy`, which means migrations completed and FastAPI is serving. It shows `unhealthy` after three failed checks in a row (PC-24, E4-28).
4. **`### Updating`:** run `docker compose pull`, then `docker compose up -d`. `up` alone keeps a `latest` image already on the host (E4-13).
5. **`### Schema upgrades`:** when a new image changes the schema, run `docker compose pull`, then `docker compose stop`, so requests and scheduled jobs finish or stop within the shutdown budget before migrations begin, then `docker compose up -d`, which migrates before serving (PC-15).
6. **`### Restarts and stopping`:** with `restart: unless-stopped`, the container starts again after it exits for any reason and after Docker or the host restarts. After `docker compose stop` or `docker compose down` it stays stopped, across Docker restarts too, until `docker compose up -d` (PC-32, E4-08). `stop` lets requests drain and cleanup run within the shutdown budget (Configuration).
7. **`### Data`:**
   - The database is `/data/app.db` on the named volume `data`. `docker compose down` keeps the volume; `docker compose down --volumes` deletes it (E4-10).
   - **Bind mount instead:** replace `- data:/data` with `- ./data:/data`, and prepare the directory, giving each command on its own line: `mkdir data`, then `sudo chown 10001:10001 data`, then `chmod 0750 data`. The application runs as UID 10001 and GID 10001 and must own the directory (PC-07, PC-13).
8. **`### Backup and restore`:**
   - **Backup:** from the deployment directory, while the service runs, `docker compose exec -T app python -m app.backup > app-backup.db`. It writes a consistent, integrity-checked snapshot of the live database, using SQLite's online backup API, to the file you name, outside the data volume. `-T` keeps the output binary-clean, and log lines go to stderr. A non-zero exit status means the file is not a backup. No checkout is needed (PC-38).
   - **Scheduling:** each deployment schedules its own backups, for example with cron on the host; the application schedules none (PC-40).
   - **Restore:** warn that step 1 deletes the current database, so take a backup first. Then give D4-06's four steps as a table: `docker compose down --volumes`; `docker compose run --rm --no-deps -T app python -m app.restore < app-backup.db`; `docker compose up -d`; then open `/api/owners`, or the application's own pages, to confirm the data. `restore` refuses to overwrite an existing database and rejects input that is not an intact SQLite database (PC-39).
9. **`### Behind a reverse proxy`:** point the operator's reverse proxy at `http://<docker-host>:8000`. The operator supplies the host, domain, DNS and HTTPS. Link to `## Reverse proxy` for forwarded headers (PC-17).

- [ ] **Step 3: Write the agent section**

In `template/AGENTS.md.tmpl`, after `## Frontend`, add `## Production image`:

- `task check` does not build the image. Run `task image:check` (it needs Docker) before committing changes to `Dockerfile`, `.dockerignore`, `compose.yaml`, migrations, or `backend/app/frontend.py`, `serve.py`, `healthcheck.py`, `backup.py` or `restore.py`.
- A backend path family that a browser may navigate to, as `/api/` is, belongs in `RESERVED_PREFIXES` in `backend/app/frontend.py`, so unknown paths under it return the API's 404 instead of the SPA.
- The image runs as UID/GID 10001 and writes only to `/data` and temporary files.

- [ ] **Step 4: Review both files**

Read each against Steps 1–3 and D4-07; every item must be present, with each paragraph and list item on one line.

Run: `task test`

Expected: all pass, `2 deselected`. The rendered README shows the substituted image name and no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "docs: explain deploying, updating, restarting, backing up and restoring the production image"
```

---

### Task 9: SP4 acceptance and handoff

**Decisions:** D0-11 (acceptance through `task verify` and, from SP4 on, `task image:check` in initialized output; LI-01 completed; the handoff), D1-08 (`task verify` runs `setup` and `check`).

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 2: Run both acceptance gates**

Run: `task verify`

Expected: `1 passed`, with SP2's and SP3's checks plus `test_frontend.py`, `test_serve.py`, `test_healthcheck.py`, `test_backup_restore.py` and `test_compose.py` in the backend suite.

Run: `task verify:image`

Expected: `1 passed`, as in Task 7 Step 4.

- [ ] **Step 3: Run the packaged checks in the template checkout**

Run: `task --dir template image:check`

Expected: Playwright `5 passed`, the contract tests passing, pytest `9 passed`, and cleanup.

- [ ] **Step 4: Check discovery**

Run: `task --list`

Expected: `init`, `test`, `verify` and `verify:image`, each with its description.

Run: `task --dir template --list`

Expected: SP3's list plus `image:build` and `image:check`, each with its description (CI-14).

- [ ] **Step 5: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–4, Task 4 Steps 6 and 7, Task 5 Steps 6–9 and Task 6 Step 5, with its observed result line, the operating system, and the Docker engine and CPU architecture it ran on.
  - **Completed from earlier handoffs:** LI-01's image copy (packaged test 9). From SP2's handoff: BT-02 in the image build (Task 4 Step 7), BT-03 and BE-01 in the image (Task 4 Step 6), PC-19's production path (`app.serve` calls the launcher), PC-21's container recreation (`docker compose up -d` applies `.env`), and the D0-10 test against `stop_grace_period`. From SP3's handoff: FE-02, FE-04 and FE-63 in the image's frontend stage (Task 4 Step 5).
  - **Outstanding verification, each with its consequence:**
    - **FE-19 "in CI", both architectures:** `image:check` ran only on this machine's native architecture. CI on `linux/amd64` and `linux/arm64` arrives with SP8 (PC-34, PC-37, CI-04, CI-05). Until then, the other architecture's image is unverified.
    - **PC-03 and PC-31, the scheduler and telemetry flushing:** the stop check proves drain and lifespan shutdown within the budget, but no scheduler (SP6) or telemetry (SP5) runs in the lifespan yet. Their shutdown inside the budget is unverified until those sub-projects extend the packaged stop test.
    - **PC-11, authentication endpoints, and PC-02, external identity providers and telemetry destinations:** `/auth/` is not reserved and no external service is configurable until SP5 and SP7.
    - **The port-8000 check, measured on one Docker:** E4-27 was observed with OrbStack on macOS; Linux Docker's behaviour with a loopback listener was not exercised. The precondition fails first either way.
    - **IC-01:** only the contributor's own operating system was exercised.

## Interfaces for later sub-projects

These names are fixed; SP5–SP8 plans reuse them exactly.

- **Image** (`template/Dockerfile`): stages `uv`, `frontend`, `backend-build` and the final stage. `/app` holds `.venv`, `pyproject.toml`, `migrations/`, `static/` and `THIRD-PARTY-NOTICES`; `/data` holds `app.db`; user and group `app` are 10001; the working directory is `/app`. The environment sets `DATABASE_PATH=/data/app.db`, `HOST=0.0.0.0` and `STATIC_DIR=/app/static`. `EXPOSE 8000`, `HEALTHCHECK … python -m app.healthcheck` with a 60-second start period, and `CMD ["python", "-m", "app.serve"]`.
- **Commands in the image:** `python -m app.serve` (migrate, then the launcher; exit 1 on a failed migration), `python -m app.healthcheck`, `python -m app.backup` (snapshot to stdout, logs to stderr), `python -m app.restore` (snapshot from stdin; refuses an existing database).
- **Backend:** `Settings.static_dir` (`STATIC_DIR`); `app.frontend.RESERVED_PREFIXES` (SP7 appends `"/auth/"`), `not_reserved` and `add_frontend(app, directory)`, which `create_app` calls last; `app.serve.PYPROJECT`, `app.serve.main(pyproject=PYPROJECT)`; `app.restore.SQLITE_HEADER`; the `run_module(module, env, stdin=b"")` fixture in `backend/tests/conftest.py`.
- **Compose:** `compose.yaml` with the one service `app` and the volume `data`; `backend/tests/packaged/compose.check.yaml` (image override only, `${CHECK_IMAGE:?…}`). SP7's `compose.auth.yaml` lives beside it.
- **Tasks:** `IMAGE` (a root Taskfile variable), `image:build` (tags `{{.IMAGE}}:check`), and `image:check`, which honours `CHECK_IMAGE` and exports `COMPOSE_PROJECT_NAME=<slug>-check`, `COMPOSE_FILE`, `BASE_URL` and `API_BASE_URL`. Its order is: port precondition, conditional build, deferred `down --volumes`, `up --wait`, Playwright `packaged`, Vitest contract, pytest `packaged`. `frontend:e2e` runs the `dev` project.
- **Packaged suites:**
  - pytest: `backend/tests/packaged/` (marker `packaged`); fixtures `compose(*args, stdin=None, stdout=None, check=True) -> str` and `inspect(template) -> str`; `test_packaged.py` with the nine tests named in Task 5. SP6 adds its `scheduler stopped` assertion to `test_an_intentional_stop_finishes_within_the_shutdown_budget`.
  - Playwright: projects `dev` (`testIgnore: ['packaged/**']`) and `packaged` (`testDir: './e2e/packaged'`); SP7 adds `auth` and its `testIgnore` entry.
  - Vitest: `pnpm --dir frontend exec vitest run --project browser contract` with `API_BASE_URL`.
- **Template:** `task verify:image` (`uv run pytest -m image -s` in `initializer/`); marker `image`; `task test` is `-m "not verify and not image"`.
- **Documentation:** README `## Deployment` (`### Running it`, `### Startup and health`, `### Updating`, `### Schema upgrades`, `### Restarts and stopping`, `### Data`, `### Backup and restore`, `### Behind a reverse proxy`); `AGENTS.md.tmpl` `## Production image`.

## Evidence

The designs' evidence entries E4-01 to E4-18, and SP1's, SP2's and SP3's (E1-11, E2-03, E2-07, E3-19 among them), are cited above without re-verification. The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS (Apple silicon) with Docker Engine 29.8.2 (OrbStack, `linux/arm64`), Docker Compose v5.5.0, Task 3.54.0, uv 0.13.1 on the host and the `ghcr.io/astral-sh/uv:0.13.10` image, CPython 3.15.0 on the host and 3.15.2 in `python:3.15-slim-trixie`, Node.js 26.13.1 in `node:26-trixie-slim`, pnpm 12.23.0, Vite 8.3.8, FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, Alembic 1.20.1, Playwright 1.65.1 (Chromium 1255), Ruff 0.17.6 and ty 0.0.112. The probes used a throwaway project shaped like SP2's backend and SP3's frontend; every probe container, network, volume and image was removed afterwards. The versions are observations, not pins (D0-12).

**E4-19** The frontend stage.

- **Probe:** `node:26-trixie-slim` ships `node`, `npm` and `npx` in `/usr/local/bin` and no `corepack`. In a probe `Dockerfile`, `RUN npm install -g pnpm@$(node -p "require('./package.json').devEngines.packageManager.version")` installed pnpm 12.23.0. npm printed `install scripts not yet covered by allowScripts` for pnpm's scripts, and `pnpm --version` still printed `12.23.0`. `npm view pnpm@12.23.0` lists `optionalDependencies` including `@pnpm/exe.linux-x64` and `@pnpm/exe.linux-arm64`.
- **Probe, the declared runtime:** with `devEngines.runtime` set to `26.12.1` while the image's own Node.js is `v26.13.1`, `pnpm install --frozen-lockfile` printed `Downloading node@runtime:26.12.1` and `+ node 26.12.1`, `pnpm exec node --version` printed `v26.12.1`, and `pnpm run build` (`node --version && vite build`) printed `v26.12.1` before Vite's output.
- **Probe, `loadEnv` without `../backend`:** a `vite.config.ts` calling `loadEnv(mode, path.resolve(import.meta.dirname, '../backend'), '')`, as SP3's then did, built normally in `/frontend` with no `/backend` directory and returned the default `PORT=8000`. SP3's `vite.config.ts` now reads `PORT` from the environment only; that form has not been probed in the frontend stage.

**E4-20** uv's dependency layer.

- **Docs** (`docs/guides/integration/docker.md` at tag 0.13.10): the intermediate-layer example mounts only `uv.lock` and runs `uv sync --frozen --no-install-project`, then `COPY . /app` and `uv sync --locked`. It explains "uv cannot assert that the `uv.lock` file is up-to-date without the project and workspace member `pyproject.toml` files, so we use `--frozen` instead of `--locked`". The multi-stage example uses `--no-editable`, `ENV UV_PYTHON_DOWNLOADS=0` and `COPY --from=builder /app/.venv /app/.venv`.
- **Probe, the documented layer:** with uv 0.13.10 it printed "warning: Using `uv.lock` without a `pyproject.toml` is experimental and may change without warning."
- **Probe, the planned layer:** mounting `uv.lock` and `pyproject.toml` with `uv sync --locked --no-install-project --no-editable` printed no warning and installed the same 29 runtime packages. The second `uv sync --locked --no-editable` built and installed only the project. With a `pytest` dev dependency in the lock, the image had no `pytest` (`ModuleNotFoundError`), and `/app/.venv/bin` had no `pytest`.
- **Probe, a stale lock:** after `uv add --frozen idna`, the build failed at the first layer with ``error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.`` and `cause: Requirements for `probe-app==0.1.0` differ; added: idna`.

**E4-21** The final stage's user and data directory.

- **Docs** (https://docs.docker.com/build/building/best-practices/#user): "If a service can run without privileges, use `USER` to change to a non-root user", the example `useradd --no-log-init -r -g postgres postgres`, "if it's critical, you should assign an explicit UID/GID", and the note on large UIDs filling `/var/log/faillog`, worked around with `--no-log-init`.
- **Probe:** `python:3.15-slim-trixie` has `/usr/sbin/groupadd` and `/usr/sbin/useradd`. `useradd --system … --uid 10001` printed "useradd warning: app's uid 10001 is greater than SYS_UID_MAX 999"; without `--system` there was no warning. `install -d -o 10001 -g 10001 /data` gave `drwxr-xr-x 10001 10001 /data`, and `stat -c %u:%g /data` printed `10001:10001`. In the built image, `id` printed `uid=10001(app) gid=10001(app) groups=10001(app)`, and `docker image inspect` showed `{"Test":["CMD","python","-m","app.healthcheck"],"StartPeriod":60000000000}`, `["python","-m","app.serve"]`, `10001:10001` and `/app`.

**E4-22** SPA delivery in FastAPI 0.165.0.

- **Source,** `fastapi/routing.py`: `APIRouter.frontend(path, *, directory, fallback="auto", check_dir="auto")`, whose docstring shows `router = APIRouter()`, `router.frontend("/", directory="dist")` and `app.include_router(router)`. Frontend routes are appended to `self._low_priority_routes`. With `check_dir="auto"` and `FASTAPI_ENV` not `development`, a missing directory raises `RuntimeError("Frontend directory '…' does not exist. …")`. The fallback serves `index.html` with status 200 only when `_is_frontend_navigation_request` finds `text/html` or `application/xhtml+xml` with a non-zero quality, and otherwise raises `HTTPException(status_code=404)`.
- **Probe,** with `add_frontend` as Task 1 specifies and a Problem Details handler, through `TestClient`:

| Request | Accept | Status | Content type | `Cache-Control` |
|---|---|---|---|---|
| `GET /`, `HEAD /`, `GET /nested/route`, `GET /owners/ada.lovelace` | browser HTML | 200 | `text/html; charset=utf-8` | `no-cache` |
| `GET /assets/index-abc123.js` | `*/*` | 200 | `text/javascript; charset=utf-8` | none |
| `GET /assets/does-not-exist.js` | `*/*` | 404 | `application/problem+json` | none |
| `GET`, `HEAD`, `POST /api/does-not-exist` | browser HTML | 404 | `application/problem+json` | none |
| `GET /api/owners/` | `*/*` | 307 to `/api/owners` | none | none |
| `GET /docs` | browser HTML | 200 | `text/html; charset=utf-8` | `no-cache` |

  The OpenAPI schemas with and without `static_dir` were equal, and without it `GET /` returned 404.
- **Probe, `model_copy`:** on a `BaseSettings` subclass with `extra="ignore"` that declares only `port`, `model_copy(update={"static_dir": "x"})` returned a copy whose `static_dir` was `'x'`; the undeclared key was set without validation.

**E4-23** Alembic's default configuration file (Alembic 1.20.1, `alembic/config.py`). `CommandLine._inis_from_config` defaults `default_pyproject_toml = "pyproject.toml"` and passes it as `Config(file_=ini, toml_file=toml, …)`; the TOML file is read when `self._toml_file_path.exists()`, with `here = self._toml_file_path.absolute().parent`. A relative `toml_file` is therefore resolved against the working directory, as the `alembic` CLI does. In the image, `alembic current` run in `/app` printed two JSON log lines, then `0001 (head)`.

**E4-24** The container lifecycle under Compose (probe image built from Task 4's `Dockerfile`, `compose.yaml` as D4-04, the override, and `COMPOSE_PROJECT_NAME=verify-max-length-repository-` followed by 35 `x` and `-check`, 70 characters).

- **Names:** the network `…-check_default`, the volume `…-check_data` and the container `…-check-app-1` were created; `up --detach --wait --wait-timeout 120` printed `Healthy`.
- **User and volume:** `/proc/1/status` showed `Name: python`, `Uid: 10001 10001 10001 10001` and `Gid: 10001 10001 10001 10001`. `/data/app.db` belonged to `10001 10001`, and `docker inspect` showed the mount `{"Type":"volume","Name":"…-check_data",…,"Destination":"/data",…}`.
- **Restart:** `docker compose exec -T app python -c "import os, signal; os.kill(1, signal.SIGTERM)"` returned 0. The container then showed `RestartCount` 1 and `ExitCode` 0, and its log ran "Shutting down", "Application shutdown complete.", "Finished server process [1]", then the Alembic lines and "Started server process [1]" again. Migrations ran once per start.
- **Intentional stop:** `docker compose stop` took 0.44 s (`real 0.44`). Afterwards the container was `exited 0` with `RestartCount` still 1.
- **Restart of a container that exits at once:** the docs say "A restart policy only takes effect after a container starts successfully … up for at least 10 seconds" (https://docs.docker.com/engine/containers/start-containers-automatically/). Yet `docker run -d --restart unless-stopped python:3.15-slim-trixie python -c "raise SystemExit(1)"` showed `RestartCount` 1, then 5, with status `restarting`.
- **Failed migration:** with a revision that raises, `docker run --rm <image>` exited 1, printing `{"event": "startup migration failed", "level": "error", …, "exception": "Traceback … RuntimeError: probe: migration made to fail on purpose"}` and no "Started server process".
- **Backup and restore:** `docker compose exec -T app python -m app.backup > app-backup.db` wrote a file beginning `SQLite format 3.` (`xxd`), with the log line on stderr. After `docker compose down --volumes`, `docker compose run --rm --no-deps -T app python -m app.restore < app-backup.db` recreated the volume and logged `database restored`. After `up`, the row was back and the file belonged to UID 10001. A second restore exited 1 with `refusing to restore over an existing database`.
- **Notices:** `docker compose exec -T app cat /app/THIRD-PARTY-NOTICES` printed the file byte for byte.

**E4-25** Compose's CLI and configuration.

- **Help** (`docker compose … --help`, v5.5.0): `up` lists `--wait` ("Wait for services to be running|healthy. Implies detached mode.") and `--wait-timeout int` ("Maximum duration in seconds to wait for the project to be running|healthy"). `run` lists `-T, --no-tty`, `--rm`, `--no-deps` and `-i, --interactive` ("Keep STDIN open even if not attached (default true)"). `ps` lists `-a, --all` and `-q, --quiet`. `logs` lists `--no-log-prefix`.
- **Docs** (https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_PROJECT_NAME` "Project names must contain only lowercase letters, decimal digits, dashes, and underscores, and must begin with a lowercase letter or decimal digit". `COMPOSE_FILE` "Specifying multiple Compose files is supported", separated by `:` on macOS and Linux.
- **Probe:** with `COMPOSE_FILE` naming both files, `docker compose -f compose.yaml config --format json` rendered `compose.yaml` alone: `"image": "ghcr.io/probe-owner/probe-app:latest"`, `"restart": "unless-stopped"`, `"stop_grace_period": "30s"`, ports `{"mode": "ingress", "target": 8000, "published": "8000", "protocol": "tcp"}` with no `host_ip`, no `build`, and no `env_file` while `.env` was absent. `config --services` printed `app`. Without `CHECK_IMAGE`, `config` failed with "required variable CHECK_IMAGE is missing a value: set CHECK_IMAGE to the image under test". After `stop`, `ps --all --quiet app` printed the container ID.

**E4-26** Task 3.54.0 (probe Taskfile). A `task: image:build` command with `if: '[ -z "{{.CHECK_IMAGE}}" ]'` ran the build when the caller set no `CHECK_IMAGE`, and skipped it under `env CHECK_IMAGE=… task image:check`. That held although the task's own `env:` set `CHECK_IMAGE: '{{.CHECK_IMAGE | default (print .IMAGE ":check")}}'`, which commands saw as `ghcr.io/probe-owner/probe-app:check` in the first case and the caller's value in the second. `{{.ROOT_DIR}}` expanded to the Taskfile's absolute directory under `task --dir`. A `defer:` registered before a failing command ran, and Task exited 201. A failing `preconditions` entry printed its `msg` and `task: precondition not met`. The precondition command of Task 5 parsed and passed with the port free.

**E4-27** A loopback listener and a published port. With `python -m http.server --bind 127.0.0.1 8000` running on the macOS host, `docker run -d -p 8000:8000 python:3.15-slim-trixie python -m http.server 8000` started without error. A request to `http://127.0.0.1:8000/` returned the host server's directory listing, not the container's. While the port was held, `uv run --no-project --python 3.15 python -c 'import socket, sys; sys.exit(socket.socket().connect_ex(("127.0.0.1", 8000)) == 0)'` exited 1, and it exited 0 once the port was free.

**E4-28** `HEALTHCHECK` (https://docs.docker.com/reference/dockerfile/#healthcheck): options `--interval` (default 30s), `--timeout` (30s), `--start-period` (0s), `--start-interval` (5s) and `--retries` (3). "start period provides initialization time for containers that need time to bootstrap. Probe failure during that period will not be counted towards the maximum number of retries." "start interval is the time between health checks during the start period. This option requires Docker Engine version 25.0 or later." The exit statuses are "0: success", "1: unhealthy" and "2: reserved - don't use this exit code". In E4-24's probe, the first `GET /healthz` arrived about 5 s after Uvicorn started.

**E4-29** SQLite and the standard library.

- **Docs** (https://sqlite.org/fileformat.html): "Every valid SQLite database file begins with the following 16 bytes (in hex): 53 51 4c 69 74 65 20 66 6f 72 6d 61 74 20 33 00." (https://sqlite.org/pragma.html): "If pragma integrity_check finds no errors, a single row with the value 'ok' is returned." (https://docs.python.org/3.15/library/sqlite3.html): `backup(target, *, pages=-1, progress=None, name='main', sleep=0.250)`, where for `pages` "If equal to or less than `0`, the entire database is copied in a single step. Defaults to `-1`", and the read-only example `sqlite3.connect("file:tutorial.db?mode=ro", uri=True)`.
- **Probes (CPython 3.15.0):**
  - `PRAGMA integrity_check` on an empty file returned `[('ok',)]`.
  - On a text file, and on a header followed by 84 zero bytes, it raised `sqlite3.DatabaseError: file is not a database`.
  - Opening a missing file as `<path>.as_uri() + '?mode=ro'` with `uri=True` raised `sqlite3.OperationalError: unable to open database file`, while a plain `sqlite3.connect` created a 0-byte file.
  - `issubclass(urllib.error.HTTPError, OSError)`, `issubclass(urllib.error.URLError, OSError)` and `issubclass(TimeoutError, OSError)` are all `True`.
  - The probe health check exited 1 with nothing listening.

**E4-30** Playwright 1.65.1 and pnpm.

- **Probe:** with `projects: [{ name: 'dev', testIgnore: ['packaged/**'] }, { name: 'packaged', testDir: './e2e/packaged' }]`, `--list` showed `[dev] › first-run.spec.ts` and `[packaged] › packaged/smoke.spec.ts`. Filtering by `e2e/first-run.spec.ts` gave `Total: 1 test in 1 file` in `dev`, and `--project packaged` listed only the packaged file. `--project nope` failed with `Error: Project(s) "nope" not found. Available projects: "dev", "packaged"`.
- **Probe, against the running probe image** with `BASE_URL=http://localhost:8000`: a spec with Task 6's assertions, apart from those needing the real router, gave `5 passed`. Headers were read as `headers()['cache-control']` and `headers()['content-type']`, with values `no-cache`, `text/html; charset=utf-8` and `application/problem+json`.
- **Docs** (https://pnpm.io/cli/run): "Options listed after the script's name are passed to the executed script", with the example `pnpm run watch --no-color` running `webpack --watch --no-color`.

**E4-31** Ruff 0.17.6 and ty 0.0.112 on the probe's `frontend.py`, `serve.py`, `healthcheck.py`, `backup.py` and `restore.py`: `ruff check --extend-select I` printed "All checks passed!", and so did `ty check`. `ruff rule BLE001` says "Exceptions that are logged with `exc_info` enabled will _not_ be flagged", with the example `except BaseException: logging.exception("Something went wrong")`.

**E4-32** Ruff's BLE001 and the logger's form (checked during plan review on 2026-11-27, Ruff 0.17.6 through `uvx --isolated ruff@0.17.6 check --isolated --select BLE001`). An `except Exception:` block calling `structlog.get_logger(__name__).exception("startup migration failed")` and then `raise SystemExit(1) from None` was reported: `BLE001 Do not catch blind exception: Exception`. The same block calling `logger.exception(…)` on a module-level `logger = structlog.get_logger(__name__)` passed. The SP5 plan's author reported the same result independently.
