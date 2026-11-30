# SP2 — Backend foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `template/backend/` becomes a working FastAPI application — settings, structured logging, one launcher, Problem Details errors, SQLite through SQLAlchemy and Alembic, the `owners` example, the shared outbound client and `GET /healthz` — and the application gains the `setup` and `check` tasks that make SP1's `task verify` pass.

**Architecture:** `backend/app/` is the import package `app`, built by `create_app(settings)` and started only by `python -m app.launcher` (D2-01, D2-03). Each concern is one module (`settings`, `logging`, `launcher`, `problems`, `db`, `http_client`, `health`) plus the `owners` feature package, and every later feature plugs into `create_app()` (D0-06). Tests build isolated applications on migrated temporary databases, and the reverse-proxy tests run the real launcher as a subprocess.

**Tech Stack:** CPython 3.15, uv (with the `uv_build` backend), FastAPI, Uvicorn (`standard` extra), Pydantic v2, pydantic-settings, python-dotenv, SQLAlchemy 2.1, Alembic, httpx2, structlog, pytest with pytest-cov, Ruff, ty, Task.

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp2-backend-foundation-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs and the SP1 plan's "Interfaces for later sub-projects" before starting; this plan implements what the designs decide and cites their decisions and evidence by ID.

**Prerequisite:** SP1 (Template repository and initializer) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → … → SP8). This plan starts from SP1's finished state: the `template/` skeleton, `task init`, `task test` and `task verify`, whose step 3 fails until Task 1 below.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP2 owns BE-01, BE-02, BE-03, BE-04, BE-05, BE-06, BE-07, BE-08, BE-09, BE-10, BE-11, BE-12, BE-13, BE-14, BE-15, BE-16, BE-17, BE-18, BE-19, BE-20, BE-21, BE-22, BE-23, BE-24, BE-39, BE-60, BT-01, BT-02, BT-03, BT-04, BT-05, BT-06, BT-07, BT-08, BT-09, BT-10, BT-11, BT-12, PC-18, PC-19, PC-20, PC-21, PC-22 and PC-23.
- D0-02: SP2 starts from SP1's finished state and keeps every SP1 check green: `task test` and `task verify` pass at the end of every task from Task 1 on.
- D0-11: acceptance runs through the application's own tasks in output that `task verify` materializes. SP2 completes SP1's `task verify` step 3 (D1-08). The handoff lists the checks run, their results, and every verification not yet possible with its consequence (IC-05).
- D0-12: each dependency is added with `uv add` when its task needs it, as the then-current stable release, verified against that release's documentation, and recorded in `template/backend/pyproject.toml` and `template/backend/uv.lock`. This plan names no version beyond CPython 3.15; the versions in its Evidence are observations, not pins.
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

- **Commands:** every command in this plan is one command, run from the repository root. Backend commands use `uv run --directory template/backend …` or `uv add --directory template/backend …`, and application tasks use `task --dir template …`. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** backend files express the project's identity only through the sentinel slug `spa-template-app` (the project `name` in `pyproject.toml`, and therefore `uv.lock`) and the display name `SPA Template App` in `app/project.py`. Nothing else under `template/` contains `spa-template` or `SPA Template` in any letter case; tests import `PROJECT_NAME` instead of repeating it. SP1's `task test` rejects any violation.
- **Lint rules that shape the code:** Ruff's current default rule set includes `B008` (calls in argument defaults), `RUF100` (unused `noqa`), `S110` (`try`/`except`/`pass`), `SIM117` (nested `with`) and `PLW1510` (`subprocess.run` without `check`) (E2-21). So FastAPI dependencies and parameters are written in the `Annotated[...]` form, nested context managers are combined into one `with`, and every `subprocess.run` passes `check=` explicitly. `ty check` exits non-zero on warnings as well as errors (E2-22).
- **Tests:** pytest runs with `--import-mode=importlib` (E2-23). Test modules never import each other or `conftest.py`; shared behaviour is a fixture. No test reads a developer's `backend/.env`: in-process tests build their settings explicitly and never call `get_settings()`, except `get_settings()`'s own tests, which point `ENV_FILE` at a `.env` they write under `tmp_path` and call `get_settings.cache_clear()`, and a test that starts the application as a separate process from inside `template/` sets `PYTHON_DOTENV_DISABLED=1` in that process's environment, so `load_dotenv` loads nothing (E2-29). Every test runs with the core settings variables removed from its environment (the autouse `isolated_environment` fixture, Task 1), so a developer's exported variables never change a result.
- **Commits:** each task ends green: `task --dir template check`, `task test` and `task verify` all pass before its commit.

## Review Focus

Inputs the designs imply that no unit's own check exercises and that are most likely to bite a person using the backend. Each line names the test that pins it.

- **A shared `backend/.env` that also holds feature variables** (`AUTH_…`, `SCHEDULER_…`, `OTEL_…`) must not stop the core settings from loading. `get_settings()` loads the whole file into the environment, and pydantic-settings reads only the variables of a class's own fields from it (E2-17). Pinned by `test_dotenv_is_read_and_feature_variables_are_ignored` (Task 1).
- **An empty or malformed value**, such as `PORT=` left in `.env`: startup stops and names the field, rather than falling back to the default. `env_ignore_empty=False` passes an empty value to validation instead of dropping it, which alone fails only a non-`str` field such as `port`: a `str` or `Path` field accepts `''`, so the field constraints reject it (`host` non-empty, `database_path` non-empty, `log_level` a level name `logging` knows), while `FORWARDED_ALLOW_IPS=` stays valid (PC-20). Pinned by `test_invalid_port_fails_validation` and `test_invalid_setting_fails_validation_naming_it` (Task 1) and `test_invalid_setting_stops_the_launcher_before_serving` (Task 3).
- **A fresh clone has no `backend/data/` directory:** `task setup` must create it rather than fail on a missing directory. Pinned by `test_engine_creates_a_missing_database_directory` (Task 5).
- **An optional discriminated list** (`pets: list[Cat | Dog] | None`): its JSON Schema wraps the array in `anyOf` with `null`, and Pydantic still puts the tag in `loc` (E2-13), so a naive walk would point at `#/pets/0/cat/lives`. The pointer must still be `#/pets/0/lives`. Pinned by `test_optional_discriminated_list_points_at_the_field` (Task 4).
- **A body key containing `/` or `~`**, such as a label `a/b~c` in a `dict[str, int]` field: the pointer must escape it as RFC 6901 requires (`#/labels/a~1b~0c`), or the client resolves the wrong field. Pinned by `test_pointer_escapes_json_pointer_characters` (Task 4).

## File structure

The first four rows are relative to the repository root; every other path is relative to `template/backend/`.

| Path | Responsibility | Task |
|---|---|---|
| `template/Taskfile.yml` | The application's root Taskfile: includes `backend/Taskfile.yml` as `backend` with `dir: backend`; public `setup`, `check`, `format` | 1 |
| `template/.gitignore` | Adds `.env`, `.coverage` and `backend/data/` to SP1's `__pycache__/` | 1, 5 |
| `template/README.md` | Configuration, Reverse proxy and Error responses sections (D2-15) | 1, 3, 4, 8 |
| `template/AGENTS.md.tmpl` | A "Backend" section of agent rules | 4, 6, 7, 8 |
| `pyproject.toml`, `uv.lock`, `.python-version` | uv project `spa-template-app` with the `uv_build` backend; Ruff, pytest and Alembic configuration | 1, 2, 5 |
| `Taskfile.yml` | The `backend` namespace tasks (D2-14) | 1, 3, 5 |
| `app/__init__.py`, `app/project.py` | The import package; `PROJECT_NAME`, the sentinel display name | 1 |
| `app/settings.py` | `Settings`, `get_settings()` (D2-02) | 1 |
| `app/main.py` | `create_app()` and the lifespan composition point (D2-01) | 1, 2, 4, 5, 6, 8 |
| `app/health.py` | `GET /healthz` (D2-12) | 1 |
| `app/logging.py` | `configure_logging()` (D2-06) | 2 |
| `app/launcher.py` | The one way to start Uvicorn (D2-03) | 3 |
| `app/problems.py` | Problem models, exception handlers, documented error responses (D2-04, D2-05) | 4 |
| `app/db.py` | Engine, session factory, `SessionDep`, `owned_session` (D2-07) | 5, 6 |
| `app/owners/` | `models.py` (ORM), `schemas.py` (Pydantic), `routes.py` (router) (D2-11) | 5, 6 |
| `app/http_client.py` | `HttpClientDep` and the outbound-failure handlers (D2-08) | 8 |
| `migrations/` | Alembic `env.py`, `script.py.mako`, `README`, `versions/` (D2-10) | 5, 7 |
| `tests/conftest.py` | Fixtures: `isolated_environment`, `settings`, `app`, `client`, `logs`, `launcher_env`, `launcher`, `alembic_config`, `sessions` | 1, 2, 3, 5, 6 |
| `tests/test_settings.py`, `tests/test_health.py` | Settings and health | 1 |
| `tests/test_logging.py` | The structured log pipeline | 2 |
| `tests/test_launcher.py`, `tests/proxy/test_proxy.py` | The launcher and the reverse-proxy matrix (D2-13) | 3 |
| `tests/test_problems.py`, `tests/test_openapi.py` | Error responses and the OpenAPI contract | 4, 6 |
| `tests/test_db.py` | Database layer and migrations | 5 |
| `tests/owners/test_owners.py`, `tests/test_background_tasks.py` | The example, sessions and background tasks | 6 |
| `tests/migrations/` | `test_foreign_keys_off.py` and the test-only chains `base/`, `clean/`, `orphan/`, `undeclared/` | 7 |
| `tests/test_http_client.py` | The outbound client and the shutdown deadlines | 8 |

---

### Task 1: Backend project, core settings, health endpoint and the application's `setup` and `check`

**Decisions:** D2-01 (the `app` package and `create_app`), D2-02 (core settings), D2-12 (`GET /healthz`), D2-14 (the uv project, its tooling, and the `backend` tasks other than `dev` and `migrations:check`), D2-15 (the README's Configuration section), D0-04 (the sentinel slug and display name), D0-05 (the `backend/` layout), D0-07 (`/healthz` in OpenAPI), D0-08 (one core settings class, `.env` in `backend/`), D0-09 (the root `setup`, `check` and `format` tasks over the `backend` namespace), D0-10 (the shutdown settings and the documented budget), D1-08 (step 3 of `task verify` becomes green), D0-11 (SP2 completes that step).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-01 | Runtime | Python |  | Use standard CPython 3.15 for local development, CI and the production image. | [Python 3.15 documentation](https://docs.python.org/3.15/) |
| BE-11 | API | Framework |  | Implement the HTTP API with FastAPI. | [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/) |
| BE-13 | Configuration | Settings | Startup | Use `pydantic-settings` to load and validate backend settings at startup. | [FastAPI settings](https://fastapi.tiangolo.com/advanced/settings/) · [Pydantic settings sources](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) |
| BT-01 | Dependencies | Python | Declaration and locking | Declare Python dependencies in `pyproject.toml`, commit `uv.lock`, and use uv for dependency management. | [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| BT-02 | Dependencies | Python | Lockfile verification | CI and image builds must fail if the lockfile is stale. | [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| BT-03 | Dependencies | Python | Production installation | Install only runtime dependencies in the production image. | [Docker integration](https://docs.astral.sh/uv/guides/integration/docker/) |
| BT-04 | Quality | Type checking |  | Check Python types with ty. | [Checking a project with ty](https://docs.astral.sh/ty/type-checking/) |
| BT-05 | Quality | Linting | Imports and source | Run `ruff check` for Python linting and enable its import-sorting rules. | [Linter and rule selection](https://docs.astral.sh/ruff/linter/) · [Formatter and import sorting](https://docs.astral.sh/ruff/formatter/#sorting-imports) |
| BT-06 | Quality | Formatting |  | Use the Ruff formatter for Python source. Run `ruff format --check` to verify formatting. | [Ruff formatter](https://docs.astral.sh/ruff/formatter/) |
| BT-07 | Testing | pytest | Runner | Run backend tests with pytest. | [pytest getting started](https://docs.pytest.org/en/stable/getting-started.html) |
| BT-08 | Testing | HTTP | In-process tests | Use `fastapi.testclient.TestClient` with `httpx2` by default. Use the client as a context manager when testing application startup and shutdown. | [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Starlette TestClient and lifespan](https://starlette.dev/testclient/) |
| BT-12 | Testing | Coverage |  | Measure backend test coverage with Coverage.py through pytest-cov when running pytest. | [pytest-cov usage](https://pytest-cov.readthedocs.io/en/latest/readme.html) · [Coverage.py](https://coverage.readthedocs.io/en/stable/) |
| PC-18 | HTTP | Reverse proxy | Trust defaults | Define `forwarded_allow_ips: str` in the existing `pydantic-settings` class, with `validation_alias="FORWARDED_ALLOW_IPS"`, `env_ignore_empty=False`, and default `127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7`. This trusts IPv4/IPv6 loopback, RFC 1918 IPv4 networks and IPv6 unique-local networks. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-20 | HTTP | Reverse proxy | Trust overrides | An explicitly supplied `FORWARDED_ALLOW_IPS` replaces the complete default: comma-separated addresses/CIDRs restrict trust, `*` trusts all sources, and an empty string trusts none. Preserve an explicit empty value. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-23 | Operations | Health | Endpoint | FastAPI serves `GET /healthz` and returns HTTP 200 when it can answer requests. | [Docker HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck) |

**Files:**

- Create: `template/backend/pyproject.toml`, `template/backend/uv.lock`, `template/backend/.python-version`, `template/backend/Taskfile.yml`, `template/backend/app/__init__.py`, `template/backend/app/project.py`, `template/backend/app/settings.py`, `template/backend/app/main.py`, `template/backend/app/health.py`, `template/backend/tests/conftest.py`, `template/backend/tests/test_settings.py`, `template/backend/tests/test_health.py`
- Modify: `template/Taskfile.yml`, `template/.gitignore`, `template/README.md`

**Interfaces:**

- Consumes: SP1's skeleton (`template/Taskfile.yml` is `version: '3'` with `tasks: {}`; `template/.gitignore` is `__pycache__/`; `template/README.md` is titled `# SPA Template App` and ends with `## Licence`), `task test`, `task verify` and its `test_initialized_application_passes_its_checks`.
- Produces:
  - `app.project.PROJECT_NAME = "SPA Template App"`, alone in its file, so the line survives `ruff format` at the longest name `task init` accepts (D0-04, E2-21).
  - `app.settings.Settings(BaseSettings)` with `model_config = SettingsConfigDict(env_ignore_empty=False)` and exactly these fields: `database_path: Path = Path("data/app.db")`, `host: str = Field("127.0.0.1", min_length=1)`, `port: int = Field(8000, ge=1, le=65535)`, `log_level: str = "INFO"`, `shutdown_drain_timeout: int = Field(10, ge=0)`, `shutdown_cleanup_timeout: int = Field(15, ge=0)`, `forwarded_allow_ips: str = Field("127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7", validation_alias="FORWARDED_ALLOW_IPS")`. Two field validators complete the constraints: a `mode="before"` validator on `database_path` rejects an empty value, which `Path` would read as `.`, and one on `log_level` requires a name in `logging.getLevelNamesMapping()` once upper-cased, since `configure_logging` upper-cases it. Every violation is a `ValidationError` naming the field. It reads the process environment only, with no `env_file`, and only the variables of its own fields, so feature variables in the same environment never affect it (E2-17). Every later feature's settings class reads the environment the same way, with no `env_file`.
  - `app.settings.ENV_FILE = Path(__file__).resolve().parents[1] / ".env"`, which is `backend/.env`, so the working directory never matters.
  - `app.settings.get_settings() -> Settings`, decorated with `functools.lru_cache`: it calls python-dotenv's `load_dotenv(ENV_FILE)`, which loads that file into the process environment without overriding a variable already set, and loads nothing when the file does not exist, then returns `Settings()` (E2-29). It is the only place a dotenv file is read, and every entry point passes through it: the launcher (and so `backend:dev`, SP3's `task dev` and SP4's `app.serve`), Alembic's `env.py` when given no connection, and `create_app()` when given no settings, as SP3's OpenAPI export calls it. In SP4's image the `app` package is installed, not editable, in `/app/.venv`, so `ENV_FILE` names a `.env` in its `site-packages`, and the image has none, because `.dockerignore` keeps every `.env` out of the build context: nothing is loaded there. No test reads a developer's `backend/.env`: in-process tests build their settings explicitly and never call `get_settings()`, except `get_settings()`'s own tests, which point `ENV_FILE` at a `.env` they write under `tmp_path` and call `get_settings.cache_clear()`, and a test that starts the application as a separate process from inside `template/` sets `PYTHON_DOTENV_DISABLED=1` in that process's environment, which makes `load_dotenv` load nothing (E2-29).
  - `app.health.Health(BaseModel)` with `status: Literal["ok"]`, and `app.health.router = APIRouter(tags=["health"])` with `healthz() -> Health` at `GET /healthz`.
  - `app.main.create_app(settings: Settings | None = None) -> FastAPI`: uses `settings if settings is not None else get_settings()`, builds `FastAPI(title=PROJECT_NAME)`, stores the settings on `app.state.settings`, and includes `health.router`.
  - The `backend` tasks `setup`, `lint`, `format:check`, `format`, `types`, `test` and `check`, and the root tasks `setup`, `check` and `format`.
  - Fixtures in `tests/conftest.py`: autouse `isolated_environment`, which deletes every core settings variable (`str(field.validation_alias or name).upper()` for each of `Settings.model_fields`) with `monkeypatch.delenv(..., raising=False)`; `settings`, which is `Settings(database_path=tmp_path / "app.db")`; `app`, which is `create_app(settings)`; and `client`, which yields `TestClient(app)` entered as a context manager.
  - pytest markers `workflow` (SP3's `check:dev`) and `packaged` (SP4's packaged suite), both deselected by `backend:test`.

- [ ] **Step 1: Create the package and the uv project**

Create `template/backend/app/__init__.py` (empty) and `template/backend/app/project.py` containing only `PROJECT_NAME = "SPA Template App"`. The build backend needs the package to exist before the first `uv add`.

Run: `uv init --bare --package --build-backend uv --author-from none --name spa-template-app --python 3.15 template/backend`

Expected: ``Initialized project `spa-template-app` at …``. Only `pyproject.toml` is written, holding `[project]` with `name = "spa-template-app"`, `version`, `requires-python = ">=3.15"` and `dependencies = []`, and `[build-system]` with `build-backend = "uv_build"`. `--author-from none` matters: without it uv copies the developer's git identity into `authors` (E2-11).

Run: `uv python pin --directory template/backend 3.15`

Expected: ``Pinned `.python-version` to `3.15` `` (BE-01).

- [ ] **Step 2: Configure the build backend, Ruff and pytest**

Append to `template/backend/pyproject.toml`:

```toml
[tool.uv.build-backend]
module-name = "app"
module-root = ""

[tool.ruff.lint]
extend-select = ["I"]

[tool.pytest]
strict = true
testpaths = ["tests"]
addopts = ["--import-mode=importlib", "--cov=app"]
markers = [
    "workflow: development-workflow checks run by task check:dev, not by backend:test",
    "packaged: checks against the packaged image run by task image:check, not by backend:test",
]
```

`module-root = ""` places the module at `app/` instead of uv's default `src/` layout (E2-11). `extend-select = ["I"]` keeps import sorting on whatever Ruff's default set becomes (BT-05). The pytest table follows SP1's native-TOML, strict form (E1-11).

- [ ] **Step 3: Add the dependencies**

Run: `uv add --directory template/backend fastapi "uvicorn[standard]" pydantic pydantic-settings python-dotenv httpx2`

Expected: `uv.lock` and `.venv/` are created, and the six requirements appear in `dependencies`. `uvicorn[standard]` is FastAPI's documented installation (E2-26). `httpx2` is a runtime dependency (D2-08), and `TestClient` requires it (E2-10). `python-dotenv` is declared because `get_settings()` imports it (BT-01), although pydantic-settings already requires it (E2-29).

Run: `uv add --directory template/backend --dev pytest pytest-cov ruff ty`

Expected: `[dependency-groups]` gains `dev` with the four tools (BT-03: they never reach a `--no-dev` install).

- [ ] **Step 4: Write the Taskfiles and ignores**

Create `template/backend/Taskfile.yml`:

```yaml
version: '3'

tasks:
  setup:
    desc: Install the backend's locked dependencies (fails if uv.lock is stale)
    cmds:
      - uv sync --locked

  lint:
    desc: Lint the backend with Ruff
    cmds:
      - uv run ruff check

  format:check:
    desc: Verify the backend's formatting with Ruff
    cmds:
      - uv run ruff format --check

  format:
    desc: Fix lint findings, then format the backend with Ruff
    cmds:
      - uv run ruff check --fix
      - uv run ruff format

  types:
    desc: Type-check the backend with ty
    cmds:
      - uv run ty check

  test:
    desc: Run the backend tests with coverage
    cmds:
      - uv run pytest -m "not workflow and not packaged"

  check:
    desc: Run every backend check
    cmds:
      - task: lint
      - task: format:check
      - task: types
      - task: test
```

`format` runs the linter's fixes before the formatter, the order Ruff documents (E2-21). Replace `tasks: {}` in `template/Taskfile.yml` so the file reads:

```yaml
version: '3'

includes:
  backend:
    taskfile: backend/Taskfile.yml
    dir: backend

tasks:
  setup:
    desc: Install project dependencies and prepare the local database, without starting servers
    cmds:
      - task: backend:setup

  check:
    desc: Run every project check that needs no Docker
    cmds:
      - task: backend:check

  format:
    desc: Apply the project's formatters
    cmds:
      - task: backend:format
```

Append two lines to `template/.gitignore`: `.env` (local settings may hold secrets) and `.coverage` (pytest-cov's data file). `.venv/`, `.pytest_cache/` and `.ruff_cache/` ignore themselves (E1-10, E1-15).

- [ ] **Step 5: Write the fixtures and the failing tests**

Create `tests/conftest.py` with the four fixtures in the Interfaces block. Then write `tests/test_settings.py`:

```python
import os
from pathlib import Path
from unittest import mock

import pytest
from pydantic import ValidationError

from app.settings import Settings, get_settings

DEFAULT_TRUST = "127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"


@pytest.fixture
def dotenv_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr("app.settings.ENV_FILE", path)
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    get_settings.cache_clear()
    with mock.patch.dict(os.environ):  # undoes what load_dotenv writes
        yield path
    get_settings.cache_clear()


def test_defaults():
    settings = Settings()
    assert settings.database_path == Path("data/app.db")
    assert (settings.host, settings.port, settings.log_level) == ("127.0.0.1", 8000, "INFO")
    assert (settings.shutdown_drain_timeout, settings.shutdown_cleanup_timeout) == (10, 15)
    assert settings.forwarded_allow_ips == DEFAULT_TRUST


@pytest.mark.parametrize("value", ["", "192.0.2.1", "*"], ids=["empty", "replacement", "wildcard"])
def test_forwarded_allow_ips_replaces_the_default(monkeypatch, value):
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", value)
    assert Settings().forwarded_allow_ips == value


def test_dotenv_is_read_and_feature_variables_are_ignored(dotenv_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    dotenv_file.write_text("PORT=9001\nFORWARDED_ALLOW_IPS=\nAUTH_ENABLED=true\n", encoding="utf-8")
    assert Settings().port == 8000
    settings = get_settings()
    assert (settings.port, settings.forwarded_allow_ips) == (9001, "")


def test_environment_wins_over_dotenv(dotenv_file, monkeypatch):
    dotenv_file.write_text("PORT=9001\n", encoding="utf-8")
    monkeypatch.setenv("PORT", "9002")
    assert get_settings().port == 9002


@pytest.mark.parametrize("value", ["", "eighty"], ids=["empty", "not-a-number"])
def test_invalid_port_fails_validation(monkeypatch, value):
    monkeypatch.setenv("PORT", value)
    with pytest.raises(ValidationError, match="port"):
        Settings()
```

`Settings()` reads only the environment, so the first dotenv test checks that it ignores the file before reading the file through `get_settings()`. These are the only in-process tests that call `get_settings()`. The `dotenv_file` fixture points `app.settings.ENV_FILE` at `.env` under `tmp_path`, so `get_settings()` reads only the file the test writes, never a developer's `backend/.env`. It calls `get_settings.cache_clear()` before and after the test, removes `PYTHON_DOTENV_DISABLED`, which a developer may have exported and which would make `load_dotenv` load nothing, and restores `os.environ` with `mock.patch.dict`, because `load_dotenv` writes the file's variables, `AUTH_ENABLED` included, into `os.environ` itself (E2-29).

`tests/test_health.py`:

```python
from app.project import PROJECT_NAME


def test_healthz_answers_ok(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_application_is_titled_with_the_project_name(app):
    assert app.openapi()["info"]["title"] == PROJECT_NAME
```

- [ ] **Step 6: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest`

Expected: conftest fails to import with `ModuleNotFoundError: No module named 'app.main'`.

- [ ] **Step 7: Implement `Settings` and `get_settings` in `app/settings.py`, `Health`, `router` and `healthz` in `app/health.py`, and `create_app` in `app/main.py`**

Exactly as the Interfaces block gives them. `healthz` checks no dependencies (D2-12). `create_app` builds nothing else yet; later tasks extend it in D2-01's order.

- [ ] **Step 8: Run the tests and the backend checks to see them pass**

Run: `uv run --directory template/backend pytest`

Expected: all pass, and the output includes a `coverage: platform …` table of the `app/` modules before the summary line (BT-12, E2-23).

Run: `task --dir template check`

Expected: `ruff check`, `ruff format --check`, `ty check` and `pytest -m "not workflow and not packaged"` all pass.

Run: `task --dir template --list`

Expected: `* check:`, `* format:`, `* setup:` and every `* backend:…:` task, each followed by its description (CI-14).

- [ ] **Step 9: Write the README's Configuration section**

Insert before `## Licence` in `template/README.md`, never hard-wrapped (D2-15):

- One paragraph: the backend reads its settings from environment variables when it starts; in development they can also go in `backend/.env`, and a variable set in the environment wins over the file. An invalid value, an empty one included, stops startup with an error naming the setting.
- A table with columns Variable, Default and Purpose, one row per field: `DATABASE_PATH` (`data/app.db`, relative to `backend/`; the SQLite file, whose directory is created if missing), `HOST` (`127.0.0.1`), `PORT` (`8000`), `LOG_LEVEL` (`INFO`, applied to every logger), `SHUTDOWN_DRAIN_TIMEOUT` (`10`), `SHUTDOWN_CLEANUP_TIMEOUT` (`15`) and `FORWARDED_ALLOW_IPS` (its full default value, with a pointer to the Reverse proxy section).
- One sentence: each feature keeps its own prefixed settings, described in its own section.
- A `### Shutdown budget` subsection (D0-10): on a stop signal the server stops accepting requests and waits up to `SHUTDOWN_DRAIN_TIMEOUT` seconds for in-flight requests, then gives application cleanup up to `SHUTDOWN_CLEANUP_TIMEOUT` seconds, of which the last 5 are kept for flushing telemetry. The budget is their sum, 25 seconds by default; work still running when it is spent may be interrupted.

- [ ] **Step 10: Run the template checks and the acceptance gate**

Run: `task test`

Expected: all pass, `1 deselected`. The initializer's tests render the new backend files, so this proves no sentinel text leaked (for example into `uv.lock`).

Run: `task verify`

Expected: `1 passed`. The streamed output shows the initialized application's `task setup` (`uv sync --locked`) and `task check` passing with the maximum-length, non-ASCII identifiers, which proves the substituted `uv.lock` is still current and `app/project.py` survives `ruff format` (E2-12, E2-21). This completes D1-08 step 3.

- [ ] **Step 11: Commit**

```bash
git add template/Taskfile.yml template/.gitignore template/README.md template/backend/pyproject.toml template/backend/uv.lock template/backend/.python-version template/backend/Taskfile.yml template/backend/app template/backend/tests
```

```bash
git commit -m "feat(backend): add the backend project, core settings, health endpoint and setup and check tasks"
```

- [ ] **Step 12: Verify the stale-lock failure and the runtime-only dependency set**

Run: `uv add --directory template/backend --frozen idna`

Expected: `pyproject.toml` gains `idna` while `uv.lock` is left as it was (E2-12).

Run: `task --dir template backend:setup`

Expected: FAIL with ``error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.`` (BT-02, E2-07).

Run: `git restore template/backend/pyproject.toml`

Run: `uv tree --directory template/backend --no-dev --depth 1`

Expected: only `fastapi`, `httpx2`, `pydantic`, `pydantic-settings`, `python-dotenv` and `uvicorn[standard]` under `spa-template-app`; no `pytest`, `pytest-cov`, `ruff` or `ty` (BT-03). Record both outputs for the handoff.

---

### Task 2: Structured logging

**Decisions:** D2-06 (structlog's standard-library integration, one root handler, JSON off a terminal, called by both the launcher and `create_app`), D2-01 (step 2 of `create_app`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-39 | Telemetry | Logs | Formatting and integration | Use structlog for backend application events. Integrate Uvicorn and other standard-library loggers so the container emits consistently structured logs. | [structlog standard-library integration](https://www.structlog.org/en/stable/standard-library.html#rendering-using-structlog-based-formatters-within-logging) |

**Files:**

- Create: `template/backend/app/logging.py`, `template/backend/tests/test_logging.py`
- Modify: `template/backend/app/main.py`, `template/backend/tests/conftest.py`, `template/backend/pyproject.toml`, `template/backend/uv.lock`

**Interfaces:**

- Consumes: `Settings.log_level`, `create_app`, and the `app` fixture (Task 1).
- Produces:
  - `app.logging.configure_logging(level: str, stream: TextIO | None = None) -> None`. `stream` defaults to `sys.stdout` at call time.
  - The record shape: every line carries `event`, `level`, `logger` and `timestamp` (ISO 8601, UTC), plus `exception` with the formatted traceback when the record has one, plus any keys the call bound.
  - The root handler's name, `app`. Reconfiguring replaces only that handler, so pytest's capture handlers survive.
  - The `logs` fixture: `logs() -> list[dict[str, Any]]`. It calls `configure_logging(app.state.settings.log_level, stream)` with an `io.StringIO` after the `app` fixture has built the application, and parses each line as JSON.
  - `create_app` calls `configure_logging(settings.log_level)` second, after loading settings.

- [ ] **Step 1: Add structlog**

Run: `uv add --directory template/backend structlog`

- [ ] **Step 2: Write the failing tests** in `tests/test_logging.py`, and add the `logs` fixture to `tests/conftest.py`

```python
import io
import json
import logging

import structlog

from app.logging import configure_logging

LOG_KEYS = {"event", "level", "logger", "timestamp"}


def test_application_and_library_records_share_one_shape(logs):
    structlog.get_logger("app.example").info("owner created", owner_id=3)
    logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "203.0.113.7:0", "GET", "/healthz", "1.1", 200)
    records = {record["logger"]: record for record in logs()}
    assert (records["app.example"]["event"], records["app.example"]["owner_id"]) == ("owner created", 3)
    assert records["uvicorn.access"]["event"] == '203.0.113.7:0 - "GET /healthz HTTP/1.1" 200'
    assert LOG_KEYS <= records["app.example"].keys()
    assert LOG_KEYS <= records["uvicorn.access"].keys()


def test_exceptions_carry_their_traceback(logs):
    try:
        raise RuntimeError("database unavailable")
    except RuntimeError:
        logging.getLogger("sqlalchemy.pool").exception("connection failed")
    (record,) = [record for record in logs() if record["logger"] == "sqlalchemy.pool"]
    assert record["level"] == "error"
    assert "RuntimeError: database unavailable" in record["exception"]


def test_level_applies_to_every_logger():
    stream = io.StringIO()
    configure_logging("WARNING", stream)
    structlog.get_logger("app.example").info("hidden")
    logging.getLogger("uvicorn.error").info("hidden")
    logging.getLogger("uvicorn.error").warning("shown")
    assert [json.loads(line)["event"] for line in stream.getvalue().splitlines()] == ["shown"]


def test_reconfiguring_replaces_only_its_own_handler():
    other = logging.NullHandler()
    logging.getLogger().addHandler(other)
    try:
        configure_logging("INFO")
        configure_logging("INFO")
        handlers = logging.getLogger().handlers
        assert [handler.get_name() for handler in handlers].count("app") == 1
        assert other in handlers
    finally:
        logging.getLogger().removeHandler(other)
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/test_logging.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.logging'`.

- [ ] **Step 4: Implement `configure_logging` in `app/logging.py`, and call it from `create_app`**

The pipeline (E2-16):

- `shared = [structlog.stdlib.add_log_level, structlog.stdlib.add_logger_name, structlog.processors.TimeStamper(fmt="iso", utc=True)]`. SP5 adds its trace-context processor to this list, so it reaches both chains.
- `structlog.configure(processors=[structlog.stdlib.filter_by_level, *shared, structlog.stdlib.PositionalArgumentsFormatter(), structlog.stdlib.ProcessorFormatter.wrap_for_formatter], logger_factory=structlog.stdlib.LoggerFactory(), wrapper_class=structlog.stdlib.BoundLogger)`.
- A `structlog.stdlib.ProcessorFormatter(foreign_pre_chain=shared, processors=[ProcessorFormatter.remove_processors_meta, *renderers])`, where `renderers` is `[structlog.dev.ConsoleRenderer()]` when `stream.isatty()` and `[structlog.processors.format_exc_info, structlog.processors.JSONRenderer()]` otherwise. Foreign records arrive with `record.getMessage()` as their `event` (E2-16).
- A `logging.StreamHandler(stream)` named `app` with that formatter replaces any root handler named `app`. The root logger's level is `level.upper()`. Uvicorn's loggers are left alone, so they propagate to this handler (E2-04).

- [ ] **Step 5: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/test_logging.py -v`

Expected: all pass.

Run: `task --dir template check`

Expected: all pass.

- [ ] **Step 6: Run the template checks**

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/pyproject.toml template/backend/uv.lock template/backend/app/logging.py template/backend/app/main.py template/backend/tests/conftest.py template/backend/tests/test_logging.py
```

```bash
git commit -m "feat(backend): route application and library logs through one structlog pipeline"
```

---

### Task 3: Settings-aware launcher and reverse-proxy trust

**Decisions:** D2-03 (`python -m app.launcher [--reload]`, the only way to start Uvicorn), D2-13 (the reverse-proxy matrix through the real launcher), D2-14 (the `backend:dev` task), D2-15 (the README's Reverse proxy section), D2-06 (the launcher configures logging before Uvicorn starts), D0-09 (`backend:dev` is what SP3's root `dev` runs).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-14 | Runtime | Application server |  | Serve the FastAPI application with Uvicorn. | [Running FastAPI with Uvicorn](https://fastapi.tiangolo.com/deployment/manually/) |
| BE-39 | Telemetry | Logs | Formatting and integration | Use structlog for backend application events. Integrate Uvicorn and other standard-library loggers so the container emits consistently structured logs. | [structlog standard-library integration](https://www.structlog.org/en/stable/standard-library.html#rendering-using-structlog-based-formatters-within-logging) |
| PC-19 | HTTP | Reverse proxy | Settings-aware launcher | A shared Python launcher loads settings before calling `uvicorn.run` with the application import string, `proxy_headers=True` and `forwarded_allow_ips=settings.forwarded_allow_ips`. Use a guarded launcher entry point for reload compatibility. Both local `task dev` (reload enabled) and production startup after successful migrations (reload disabled) invoke this launcher. Do not duplicate the default in Docker or Taskfile; a bare Uvicorn command bypassing the launcher is not an equivalent startup path. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-20 | HTTP | Reverse proxy | Trust overrides | An explicitly supplied `FORWARDED_ALLOW_IPS` replaces the complete default: comma-separated addresses/CIDRs restrict trust, `*` trusts all sources, and an empty string trusts none. Preserve an explicit empty value. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-21 | HTTP | Reverse proxy | README configuration | In the application README, document optional environment overrides, restarting the launcher or recreating the container to apply changes (application hot reload does not reload server configuration), and that any caller in an allowed network can supply forwarded information. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |
| PC-22 | HTTP | Reverse proxy | Verification | Verify default IPv4/IPv6 handling, ignored headers from untrusted sources, replacement overrides, empty trust, wildcard trust, and HTTPS redirect behaviour. | [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) · [Uvicorn configuration and reload](https://uvicorn.dev/settings/) · [Proxy handling](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers) |

**Files:**

- Create: `template/backend/app/launcher.py`, `template/backend/tests/test_launcher.py`, `template/backend/tests/proxy/test_proxy.py`
- Modify: `template/backend/tests/conftest.py`, `template/backend/Taskfile.yml`, `template/README.md`

**Interfaces:**

- Consumes: `get_settings()` (Task 1), `configure_logging()` (Task 2), and the `app.main:create_app` import string.
- Produces:
  - `app.launcher.main(argv: Sequence[str] | None = None) -> None`, run as `python -m app.launcher [--reload]` and guarded by `if __name__ == "__main__": main()` (E2-01). SP4's `app.serve` calls `main([])` after migrations.
  - The `backend:dev` task: `uv run python -m app.launcher --reload`.
  - The `launcher_env` fixture: `launcher_env(**overrides: str) -> dict[str, str]`, which is `os.environ` (already stripped of core settings by `isolated_environment`) plus `DATABASE_PATH=<tmp_path>/app.db` and `PYTHON_DOTENV_DISABLED=1`, plus `overrides`. `PYTHON_DOTENV_DISABLED=1` keeps every process a test starts with it, the launcher included, from loading a developer's `backend/.env` (E2-29).
  - The `launcher` fixture: `start(*args: str, host: str = "127.0.0.1", **env: str) -> Launched`, where `Launched` is a dataclass in `conftest.py` with `url: str`, `process: subprocess.Popen[bytes]`, `log: Path` and `stop() -> list[dict[str, Any]]`. SP3 and SP5 reuse it for checks through the real launcher.

- [ ] **Step 1: Write the fixtures and the failing tests**

Add `launcher_env`, `Launched` and `launcher` to `tests/conftest.py`. `start`:

- picks a free port by binding a socket of the right family to `(host, 0)` and closing it;
- runs `[sys.executable, "-m", "app.launcher", *args]` with `cwd=tmp_path` and `env=launcher_env(HOST=host, PORT=str(port), **env)`, whose `PYTHON_DOTENV_DISABLED=1` keeps a developer's `backend/.env` out, writing stdout and stderr to a fresh file under `tmp_path`;
- builds `url` as `http://127.0.0.1:<port>` or `http://[::1]:<port>`;
- polls `GET {url}/healthz` with `httpx2` until it answers 200, for up to 20 seconds, failing with the log's contents if the process exits first.

`Launched.stop()` sends `SIGINT`, asserts the process exits with status 0 within 30 seconds, and returns the log's lines parsed as JSON. Fixture teardown kills any process still running.

`tests/test_launcher.py`:

```python
import subprocess
import sys

import httpx2

LOG_KEYS = {"event", "level", "logger", "timestamp"}


def test_reload_mode_serves_requests(launcher):
    launched = launcher("--reload")
    response = httpx2.get(f"{launched.url}/healthz")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})
    assert any(record["logger"] == "uvicorn.access" for record in launched.stop())


def test_server_log_lines_share_the_application_shape(launcher):
    launched = launcher()
    httpx2.get(f"{launched.url}/healthz")
    records = launched.stop()
    assert {"uvicorn.access", "uvicorn.error"} <= {record["logger"] for record in records}
    assert all(LOG_KEYS <= record.keys() for record in records)


def test_invalid_setting_stops_the_launcher_before_serving(launcher_env, tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "app.launcher"],
        cwd=tmp_path, env=launcher_env(PORT="eighty"), capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode != 0
    assert "port" in result.stderr
```

`tests/proxy/test_proxy.py` (D2-13; `/healthz/` redirects to `/healthz`, and the `Location` scheme shows whether the forwarded proto was trusted):

```python
import httpx2
import pytest

FORWARDED = {"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https"}


@pytest.mark.parametrize(("host", "env", "trusted"), [
    ("127.0.0.1", {}, True),
    ("::1", {}, True),
    ("127.0.0.1", {"FORWARDED_ALLOW_IPS": "192.0.2.1"}, False),
    ("127.0.0.1", {"FORWARDED_ALLOW_IPS": ""}, False),
    ("127.0.0.1", {"FORWARDED_ALLOW_IPS": "*"}, True),
], ids=["default-ipv4", "default-ipv6", "replacement", "empty", "wildcard"])
def test_forwarded_headers_follow_the_trust_setting(launcher, host, env, trusted):
    launched = launcher(host=host, **env)
    response = httpx2.get(f"{launched.url}/healthz/", headers=FORWARDED)
    (access,) = [
        record for record in launched.stop()
        if record["logger"] == "uvicorn.access" and "/healthz/" in record["event"]
    ]
    netloc = launched.url.removeprefix("http://")
    assert response.status_code == 307
    assert response.headers["location"] == f"{'https' if trusted else 'http'}://{netloc}/healthz"
    assert access["event"].startswith("203.0.113.7:" if trusted else f"{host}:")
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/test_launcher.py tests/proxy -v`

Expected: every launcher test fails or errors: the subprocess exits with `No module named app.launcher`, which the fixture reports with the log's contents.

- [ ] **Step 3: Implement `main` in `app/launcher.py`**

`argparse` with `prog="python -m app.launcher"` and one flag, `--reload`. Then, in this order (D2-03):

1. `settings = get_settings()`, so an invalid setting stops the process before Uvicorn starts.
2. `configure_logging(settings.log_level)`.
3. `uvicorn.run("app.main:create_app", factory=True, host=settings.host, port=settings.port, proxy_headers=True, forwarded_allow_ips=settings.forwarded_allow_ips, timeout_graceful_shutdown=settings.shutdown_drain_timeout, log_config=None, reload=args.reload, reload_dirs=[str(Path(__file__).parent)] if args.reload else None)`.

`reload_dirs` is the package's own directory, so reloading never depends on the working directory. `log_config=None` keeps Uvicorn's records on the root pipeline (E2-04). The drain timeout reaches Uvicorn unchanged: `shutdown_drain_timeout` is an `int` of seconds, the type Uvicorn declares for `timeout_graceful_shutdown` (`int | None`, E2-03), which `ty` enforces (E2-22).

Add to `template/backend/Taskfile.yml`, before `lint`:

```yaml
  dev:
    desc: Run the backend with Uvicorn through the launcher, reloading on changes under app/
    cmds:
      - uv run python -m app.launcher --reload
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/test_launcher.py tests/proxy -v`

Expected: all pass. The IPv6 case needs `::1` on the loopback interface, as the macOS probe had (E2-26); a Linux host without it fails this case rather than skipping it, and SP8's Linux runs are the first to exercise that.

- [ ] **Step 5: Write the README's Reverse proxy section**

Insert after the Configuration section of `template/README.md` (PC-21, D2-15):

- How it works: behind a reverse proxy, Uvicorn takes the client address and scheme from `X-Forwarded-For` and `X-Forwarded-Proto`, but only from sources listed in `FORWARDED_ALLOW_IPS`. The default trusts loopback (`127.0.0.0/8`, `::1`), the RFC 1918 networks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and IPv6 unique-local addresses (`fc00::/7`), which covers a proxy on the same host or Docker network.
- The warning: any caller in an allowed network can supply forwarded information and so claim any client address or scheme. Narrow the list to the proxy's own addresses when other hosts share those networks.
- Optional overrides, set in the environment or `backend/.env`, replace the whole default: a comma-separated list of addresses and CIDR ranges trusts only those, `*` trusts every source, and an empty value (`FORWARDED_ALLOW_IPS=`) trusts none.
- Applying changes: they take effect only when the server starts, so restart the launcher (`task dev`, or `python -m app.launcher`) or recreate the container (`docker compose up -d`). Hot reload restarts application code, not server configuration.

- [ ] **Step 6: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/launcher.py template/backend/Taskfile.yml template/backend/tests/conftest.py template/backend/tests/test_launcher.py template/backend/tests/proxy/test_proxy.py template/README.md
```

```bash
git commit -m "feat(backend): start Uvicorn only through the settings-aware launcher with proxy trust"
```

---

### Task 4: Problem Details and the OpenAPI error contract

**Decisions:** D2-04 (one handler per error type, the `errors` extension, discriminator stripping, the `Allow` union, one traceback record), D2-05 (operation IDs from function names, documented problem responses, no `HTTPValidationError`, a schema independent of settings), D2-15 (the README's Error responses section), D2-01 (step 5 of `create_app`), D0-07 (`/api` operations answer with `application/problem+json` errors).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-02 | API | Errors | Response format | Return RFC 9457 Problem Details using `application/problem+json`. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) |
| BE-03 | API | Errors | Field validation | Define and document a Problem Details extension member that identifies each invalid input field and its validation message. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/) |
| BE-04 | API | Errors | OpenAPI contract | Describe the actual error status, media type and body in the operation’s OpenAPI responses. | [Additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/) · [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) |
| BE-05 | API | Errors | Response verification | Verify that request validation errors, framework-generated 404 and 405 errors, and unexpected application exceptions return the specified Problem Details format with matching HTTP status and `application/problem+json`. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-06 | API | Errors | Response headers | Preserve required response headers, including `Allow` for 405 responses. | [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-07 | API | Errors | Unexpected failures | Unexpected failures return safe public details and retain exception diagnostics in backend logs. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [Starlette exceptions](https://starlette.dev/exceptions/) |
| BE-11 | API | Framework |  | Implement the HTTP API with FastAPI. | [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/) |
| BE-12 | API | Models | Requests and responses | Define structured JSON request and response bodies with Pydantic v2 `BaseModel` classes. | [Request bodies](https://fastapi.tiangolo.com/tutorial/body/) · [Response models](https://fastapi.tiangolo.com/tutorial/response-model/) |

**Files:**

- Create: `template/backend/app/problems.py`, `template/backend/tests/test_problems.py`, `template/backend/tests/test_openapi.py`
- Modify: `template/backend/app/main.py`, `template/README.md`, `template/AGENTS.md.tmpl`

**Interfaces:**

- Consumes: `create_app`, the `app` and `logs` fixtures (Tasks 1 and 2).
- Produces, in `app.problems`:
  - `PROBLEM_MEDIA_TYPE = "application/problem+json"`.
  - `Problem(BaseModel)`: `type: str = "about:blank"`, `title: str`, `status: int`, `detail: str | None = None`.
  - `FieldError(BaseModel)`: `detail: str`, `pointer: str`, `location: Literal["body", "query", "path", "header", "cookie"]`.
  - `ValidationProblem(Problem)`: adds `errors: list[FieldError]`.
  - `problem(status: int, detail: str | None = None, headers: Mapping[str, str] | None = None) -> JSONResponse`: a `Problem` whose `title` is `HTTPStatus(status).phrase`, or for a code with no registered phrase (such as 499) its RFC 9110 §15 class name (`Informational`, `Successful`, `Redirection`, `Client Error`, `Server Error`), dumped with `exclude_none=True`, as `PROBLEM_MEDIA_TYPE`. SP7 and Task 8 build their problems with it.
  - `error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]`: for each status, `{"description": <title>, "content": {PROBLEM_MEDIA_TYPE: {"schema": {"$ref": "#/components/schemas/<name>"}}}}`, where `<title>` is the title `problem()` gives that status (one private helper serves both) and `<name>` is `ValidationProblem` for 422 and `Problem` otherwise. Every route declares its error statuses with it.
  - `add_problem_details(app: FastAPI) -> None`: registers the three handlers with `app.exception_handler(<class>)(<handler>)` (the form `ty` accepts, E2-22), adds the duplicate-traceback filter to the `uvicorn.error` logger, and wraps `app.openapi` so that every call delegates to the wrapped method and idempotently merges the `Problem`, `ValidationProblem` and `FieldError` component schemas into its result. A later extension, such as SP7's 403 responses, wraps the current `app.openapi` again in the same delegating way.
- `create_app` now builds `FastAPI(title=PROJECT_NAME, generate_unique_id_function=lambda route: route.name, responses=error_responses(500))` and calls `add_problem_details(app)` before including routers.

- [ ] **Step 1: Write the failing tests** in `tests/test_problems.py`

```python
import logging
from http import HTTPStatus
from typing import Annotated, Literal

import pytest
from fastapi import APIRouter, HTTPException, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

router = APIRouter(prefix="/test")
raised: list[Exception] = []


class Cat(BaseModel):
    kind: Literal["cat"]
    name: str
    lives: int = Field(ge=1, le=9)


class Dog(BaseModel):
    kind: Literal["dog"]
    name: str


class Shelter(BaseModel):
    pets: list[Annotated[Cat | Dog, Field(discriminator="kind")]] | None = None
    labels: dict[str, int] = Field(default_factory=dict)


@router.post("/shelters")
def accept_shelter(shelter: Shelter) -> None: ...


@router.get("/items/{item_id}")
def read_item(item_id: int, tags: Annotated[list[int] | None, Query()] = None) -> None: ...


@router.get("/pair")
def read_pair() -> None: ...


@router.post("/pair")
def write_pair() -> None: ...


@router.get("/boom")
def boom() -> None:
    error = RuntimeError("secret detail")
    raised.append(error)
    raise error


@router.get("/unauthorized")
def unauthorized() -> None:
    raise HTTPException(401, "Sign in first.", headers={"WWW-Authenticate": "Bearer"})


@router.get("/no-allow")
def no_allow() -> None:
    raise HTTPException(405)


@pytest.fixture
def problems(app):
    app.include_router(router)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def problem_body(response, status):
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert (body["type"], body["title"], body["status"]) == ("about:blank", HTTPStatus(status).phrase, status)
    return body


def test_optional_discriminated_list_points_at_the_field(problems):
    body = problem_body(problems.post("/test/shelters", json={"pets": [{"kind": "cat", "name": "Tom", "lives": 10}]}), 422)
    assert body["detail"] == "Request validation failed."
    assert body["errors"] == [{"detail": "Input should be less than or equal to 9", "pointer": "#/pets/0/lives", "location": "body"}]


def test_pointer_escapes_json_pointer_characters(problems):
    body = problem_body(problems.post("/test/shelters", json={"labels": {"a/b~c": "x"}}), 422)
    assert [error["pointer"] for error in body["errors"]] == ["#/labels/a~1b~0c"]


def test_malformed_json_points_at_the_whole_body(problems):
    response = problems.post("/test/shelters", content=b'{"pets": ', headers={"content-type": "application/json"})
    assert [(e["location"], e["pointer"]) for e in problem_body(response, 422)["errors"]] == [("body", "#")]


def test_path_and_query_errors_carry_their_location(problems):
    body = problem_body(problems.get("/test/items/x", params=[("tags", "1"), ("tags", "y")]), 422)
    assert {(e["location"], e["pointer"]) for e in body["errors"]} == {("path", "#/item_id"), ("query", "#/tags/1")}


def test_unknown_path_is_a_404_problem(problems):
    assert problem_body(problems.get("/no/such/path"), 404)["detail"] == "Not Found"


def test_405_allows_every_method_on_the_path(problems):
    response = problems.delete("/test/pair")
    problem_body(response, 405)
    assert response.headers["allow"] == "GET, POST"


def test_405_without_allow_gets_get_and_head(problems):
    assert problems.get("/test/no-allow").headers["allow"] == "GET, HEAD"


def test_http_exception_keeps_its_detail_and_headers(problems):
    response = problems.get("/test/unauthorized")
    assert problem_body(response, 401)["detail"] == "Sign in first."
    assert response.headers["www-authenticate"] == "Bearer"


def test_unexpected_exception_is_a_safe_500_with_its_traceback_logged_once(problems, logs):
    body = problem_body(problems.get("/test/boom"), 500)
    assert body == {"type": "about:blank", "title": "Internal Server Error", "status": 500}
    traced = [record for record in logs() if "exception" in record]
    assert len(traced) == 1
    assert "RuntimeError: secret detail" in traced[0]["exception"]


def test_uvicorn_does_not_log_a_handled_exception_again(problems):
    problems.get("/test/boom")
    uvicorn_error = logging.getLogger("uvicorn.error")

    def reraised(error):
        return uvicorn_error.makeRecord("uvicorn.error", logging.ERROR, __file__, 0, "Exception in ASGI application\n", (), (type(error), error, error.__traceback__))

    assert not uvicorn_error.filter(reraised(raised[-1]))
    assert uvicorn_error.filter(reraised(RuntimeError("never handled")))
```

`tests/test_openapi.py` (D2-05):

```python
from app.main import create_app
from app.settings import Settings


def operations(schema):
    return [(path, method, operation) for path, item in schema["paths"].items() for method, operation in item.items()]


def test_every_documented_error_is_problem_details(app):
    schema = app.openapi()
    for _, _, operation in operations(schema):
        responses = operation["responses"]
        assert "500" in responses
        if "parameters" in operation or "requestBody" in operation:
            assert "422" in responses
        for status, response in responses.items():
            if int(status) >= 400:
                name = "ValidationProblem" if status == "422" else "Problem"
                assert response["content"] == {"application/problem+json": {"schema": {"$ref": f"#/components/schemas/{name}"}}}
    components = schema["components"]["schemas"]
    assert {"Problem", "ValidationProblem", "FieldError"} <= components.keys()
    assert "HTTPValidationError" not in components


def test_operation_ids_are_unique_function_names_and_every_operation_is_tagged(app):
    ids = [operation["operationId"] for _, _, operation in operations(app.openapi())]
    assert len(ids) == len(set(ids))
    assert "healthz" in ids
    assert all(operation.get("tags") for _, _, operation in operations(app.openapi()))


def test_schema_does_not_depend_on_settings(app, tmp_path):
    other = Settings(database_path=tmp_path / "other.db", port=9999, log_level="DEBUG")
    assert create_app(other).openapi() == app.openapi()
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/test_problems.py tests/test_openapi.py -v`

Expected: FAIL. Errors come back as FastAPI's `application/json` bodies, the 405 lists one method, and the schema carries `HTTPValidationError`.

- [ ] **Step 3: Implement `app/problems.py` and wire it into `create_app`**

The handlers, all `async def`:

- **`RequestValidationError` → 422:** a `ValidationProblem` with `detail="Request validation failed."` and one `FieldError` per `exc.errors()` entry: `location` is `loc[0]`, `detail` is the entry's `msg`, and `pointer` is computed from the rest of `loc` (below). For a `body` error, the schema walked is `TypeAdapter(Annotated[info.annotation, info]).json_schema()`, where `info` is `route.body_field.field_info` and `route` is `request.scope["route"]`, which FastAPI's `APIRoute.matches` sets (E2-14). The full `FieldInfo` keeps a discriminator declared on the body parameter itself (`Field(discriminator=…)` or `Body(discriminator=…)`), which `TypeAdapter(info.annotation)` drops; FastAPI builds its own validator from the full `FieldInfo` as well (`fastapi/_compat/v2.py:155-166`). When `route.body_field` is `None`, because only include-time dependencies declare body parameters, the body is walked with an empty schema: the 422 is still correct, but those parameters' discriminator tags are not stripped, since FastAPI exposes the effective body field only through private scope state. Other locations walk an empty schema.
- **Starlette's `HTTPException` (FastAPI's subclass included) → `exc.status_code`:** when FastAPI's `is_body_allowed_for_status_code(exc.status_code)` is false (1xx, 204, 205, 304), a bare `Response(status_code=exc.status_code, headers=exc.headers)`, as the default handler it replaces does (`fastapi/exception_handlers.py:13-14`). Otherwise `problem(exc.status_code, detail, headers)`, which keeps an unregistered status such as 499 and titles it with its class name. `detail` is `exc.detail` when it is a non-empty `str` and the status is below 500; an empty detail, which Starlette sets for an unregistered code raised without one, is omitted. `headers` is `starlette.datastructures.MutableHeaders(headers=exc.headers)`, so `Allow` is matched in any case and set exactly once. On a 405 whose headers carry `Allow`, `Allow` becomes `", ".join(sorted(methods))`, where `methods` is the union of `route.methods` over every `route` in `fastapi.routing.iter_route_contexts(request.app.routes)` whose `route.matches(dict(request.scope))` is not `Match.NONE`. On a 405 without `Allow`, it becomes `GET, HEAD` (D2-04). FastAPI 0.137 and later no longer flatten included routers into `router.routes`, and documents `iter_route_contexts()` as its replacement (E2-14).
- **`Exception` → 500:** logs `structlog.get_logger(__name__).error("unhandled exception", exc_info=exc)`, sets the attribute `problem_logged = True` on `exc`, and returns `problem(500)`. Starlette re-raises the exception after this handler so the server can log it, and Uvicorn then logs `Exception in ASGI application` with the same traceback (E2-15). The filter that `add_problem_details` adds to `uvicorn.error` is one module-level function, so the many applications a test run builds add it once (`Logger.addFilter` skips a filter already present); it drops a record whose `exc_info[1]` carries `problem_logged`. Exactly one record therefore carries the traceback, and an exception the handler never saw is still logged by Uvicorn. Exceptions cannot be weakly referenced, so the mark is an attribute (E2-15).

The pointer (D2-04), for the `loc` elements after the location:

1. If the error's `type` is `json_invalid`, the pointer is `#`.
2. Start at the root schema. "Resolve" means following a `$ref` of the form `#/$defs/<Name>` into the root's `$defs`.
3. For each element: if the current node is an `anyOf` of exactly one schema plus `{"type": "null"}`, replace it with that schema, resolved. Then, if the node has a `discriminator` whose `mapping` contains the element, move to the resolved mapping target and emit nothing. Otherwise emit the element, escaped with `~` → `~0` and `/` → `~1`. Then move to the resolved `items` for an `int`; for a `str`, to the resolved `properties[element]` when the element is a property, and otherwise to the resolved `additionalProperties` when that is a schema, which is where `TypeAdapter` puts a dict's value schema. Anything else leaves an empty node.
4. The pointer is `#` followed by `/<token>` for each emitted token.

Step 3's `anyOf` rule is what keeps `#/pets/0/lives` correct for an optional list, and its `additionalProperties` rule keeps `#/pets/tom/lives` correct for a `dict[str, <discriminated union>]`. Other unions are left alone, as D2-04 says.

`add_problem_details` wraps `app.openapi` as FastAPI's extending-OpenAPI guide shows (E2-13), but without the guide's `if app.openapi_schema: return app.openapi_schema` short-circuit: FastAPI 0.165's own `openapi()` rebuilds its cached schema when routes change (`fastapi/applications.py:1129-1131`), and the short-circuit would keep serving the stale one. On every call the wrapper delegates to the original method, which keeps FastAPI's `app.openapi_schema` cache and its route-change invalidation, then merges `models_json_schema([(Problem, "serialization"), (ValidationProblem, "serialization")], ref_template="#/components/schemas/{model}")[1]["$defs"]`, computed once, into the result's `components.schemas`; the merge is idempotent. Responses declare problem content explicitly instead of through `model`, because FastAPI renders a `model` under the route's own media type, `application/json` (E2-13).

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/test_problems.py tests/test_openapi.py -v`

Expected: all pass.

- [ ] **Step 5: Document the contract**

In `template/README.md`, insert an "Error responses" section after Reverse proxy (BE-03, D2-15):

- Every API error is an RFC 9457 Problem Details object served as `application/problem+json`: `type` (always `about:blank`), `title` (the HTTP status phrase, or for a code with no registered phrase its RFC 9110 class name), `status`, and `detail` when there is something safe to say. An unexpected failure returns 500 with no detail, and its traceback goes to the backend log.
- Request validation failures return 422 with the detail `Request validation failed.` and an `errors` extension member, which the OpenAPI schema documents as `ValidationProblem`. Each entry names one invalid input: `location` (`body`, `query`, `path`, `header` or `cookie`), `pointer` (an RFC 6901 JSON Pointer within that location, such as `#/pets/0/lives`; `#` for a body that is not valid JSON) and `detail` (the validation message).
- A fenced JSON example of the 422 body for `lives: 10` on a cat, matching `test_optional_discriminated_list_points_at_the_field`.
- Clients must ignore extension members they do not recognize (E2-05).

In `template/AGENTS.md.tmpl`, append a `## Backend` heading and its first rule: request bodies that accept one of several shapes use a discriminated union (`Annotated[A | B, Field(discriminator="kind")]`), so validation errors point at the field and not at a union branch (D2-04). Every route declares its error statuses with `error_responses(...)`.

- [ ] **Step 6: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/problems.py template/backend/app/main.py template/backend/tests/test_problems.py template/backend/tests/test_openapi.py template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "feat(backend): return Problem Details for every error and document them in OpenAPI"
```

---

### Task 5: Database layer, Alembic environment and the `owners` schema

**Decisions:** D2-07 (the engine with `autocommit=False` and the foreign-key listener, the session factory, `owned_session`), D2-10 (the Alembic environment, `render_as_batch`, the first revision), D2-11 (the `Owner` and `Pet` ORM models), D2-14 (`backend:setup` migrates, `backend:migrations:check` joins `backend:check`), D2-01 (step 3 of `create_app`), D0-14 (the example's storage), D0-06 (`owners` is a feature package).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-15 | Database | SQLite | Engine | Use SQLite as the template’s default database engine. | [When to use SQLite](https://sqlite.org/whentouse.html) |
| BE-16 | Database | SQLite | Driver | Access SQLite through Python’s `sqlite3` driver. | [Python sqlite3](https://docs.python.org/3/library/sqlite3.html) · [SQLAlchemy SQLite dialect](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#pysqlite) |
| BE-17 | Database | SQLite | Foreign-key enforcement | Enable SQLite foreign-key enforcement on every application connection and by default on Alembic connections. | [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) |
| BE-19 | Database | SQLite | Foreign-key verification | Verify that invalid references are rejected through the generated application’s database configuration. | [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) · [SQLite foreign-key integrity check](https://sqlite.org/pragma.html#pragma_foreign_key_check) |
| BE-20 | Database | SQLAlchemy | Queries and persistence | Use SQLAlchemy 2.x ORM for mapped records and SQLAlchemy Core for queries and bulk operations that do not need ORM objects. | [SQLAlchemy unified tutorial](https://docs.sqlalchemy.org/en/21/tutorial/) |
| BE-24 | Database | Alembic | Schema migrations | Manage versioned SQLite schema changes with Alembic. | [Autogeneration from SQLAlchemy models](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) · [SQLite batch migrations](https://alembic.sqlalchemy.org/en/latest/batch.html) |
| BT-09 | Testing | Database | Isolated migration-built fixtures | Provide isolated SQLite test fixtures using the application’s production connection configuration with a temporary database location. Apply Alembic migrations to prepare the test schema. | [pytest temporary paths](https://docs.pytest.org/en/stable/how-to/tmp_path.html) · [FastAPI testing dependencies](https://fastapi.tiangolo.com/advanced/testing-dependencies/) · [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html#running-our-first-migration) |
| BT-11 | Testing | Database | Schema drift | Include `alembic check` in project checks to detect supported model/schema differences. | [Alembic check and detection limits](https://alembic.sqlalchemy.org/en/latest/autogenerate.html#running-alembic-check-to-test-for-new-upgrade-operations) |

**Files:**

- Create: `template/backend/app/db.py`, `template/backend/app/owners/__init__.py`, `template/backend/app/owners/models.py`, `template/backend/migrations/env.py`, `template/backend/migrations/script.py.mako`, `template/backend/migrations/README`, `template/backend/migrations/versions/<rev>_create_owners.py`, `template/backend/tests/test_db.py`
- Modify: `template/backend/app/main.py`, `template/backend/pyproject.toml`, `template/backend/uv.lock`, `template/backend/Taskfile.yml`, `template/backend/tests/conftest.py`, `template/.gitignore`

**Interfaces:**

- Consumes: `Settings`, `get_settings`, `create_app`, `configure_logging`, and the `settings` fixture.
- Produces:
  - `app.db.Base(DeclarativeBase)`: the one metadata every feature's models use.
  - `app.db.create_engine_for(settings: Settings) -> Engine`: creates `settings.database_path.parent` if missing, then `create_engine(f"sqlite:///{settings.database_path}", connect_args={"autocommit": False})`, with SQLAlchemy 2.1's documented `connect` listener registered on that engine. The listener saves the `sqlite3` connection's `autocommit`, sets it to `True`, executes `PRAGMA foreign_keys=ON`, and restores the saved value. Inside the driver's implicit transaction the pragma is a silent no-op, which is why the switch exists (E2-08, E2-20).
  - `app.db.owned_session(factory: sessionmaker[Session]) -> AbstractContextManager[Session]`: returns `factory.begin()`, which opens a session, begins its transaction, commits on success, rolls back on error and always closes (E2-20). Background tasks (Task 6) and SP6's jobs use it.
  - `app.owners.models.Owner` (table `owner`: `id` primary key, `name` unique, `pets` relationship with `cascade="all, delete-orphan"`) and `app.owners.models.Pet` (table `pet`: `id`, `owner_id` with `ForeignKey("owner.id", ondelete="CASCADE")`, `kind`, `name`, nullable `lives`, `owner` relationship).
  - `create_app` stores `app.state.engine = create_engine_for(settings)` and `app.state.session_factory = sessionmaker(app.state.engine, expire_on_commit=False)`.
  - `migrations/env.py`: a caller that passes a connection in `config.attributes["connection"]` (Alembic's documented connection sharing, E2-18) has it used as is; that connection must not be inside a transaction. Without one, `env.py` takes `get_settings()`, calls `configure_logging(settings.log_level)` and connects through `create_engine_for(settings)`. Either way enforcement is on by default (BE-17). SP4's `app.serve` runs `command.upgrade(Config(toml_file=<the pyproject.toml beside migrations/>), "head")` without a connection.
  - Fixtures: `alembic_config`, which yields `Config(toml_file=BACKEND / "pyproject.toml")` with `attributes["connection"]` set to a connection from `create_engine_for(settings)` and disposes the engine afterwards (`BACKEND = Path(__file__).resolve().parents[1]`). `app` becomes `command.upgrade(alembic_config, "head")`, then `create_app(settings)`, yielded, with `app.state.engine.dispose()` afterwards (BT-09).
  - Tasks: `backend:setup` runs `uv sync --locked` then `uv run alembic upgrade head`. `backend:migrations:check` is added to `backend:check`.

- [ ] **Step 1: Add the dependencies and the Alembic environment**

Run: `uv add --directory template/backend sqlalchemy alembic`

Run: `uv run --directory template/backend alembic init --template pyproject migrations`

Expected: `migrations/` with `env.py`, `script.py.mako`, `README` and `versions/`; a `[tool.alembic]` table appended to `pyproject.toml` with `script_location = "%(here)s/migrations"`; and an `alembic.ini` (E2-18).

Run: `rm template/backend/alembic.ini`

`env.py` takes its connection and logging from the application, so Alembic's tutorial lets the file go, and every configuration value then lives in `pyproject.toml` (E2-18). In the `[tool.alembic]` table, enable two post-write hooks so generated revisions pass `backend:lint` and `backend:format:check` (E2-18):

```toml
[[tool.alembic.post_write_hooks]]
name = "ruff_check"
type = "module"
module = "ruff"
options = "check --fix REVISION_SCRIPT_FILENAME"

[[tool.alembic.post_write_hooks]]
name = "ruff_format"
type = "module"
module = "ruff"
options = "format REVISION_SCRIPT_FILENAME"
```

- [ ] **Step 2: Write the fixtures and the failing tests**

Add `alembic_config` and the migrating `app` fixture to `tests/conftest.py` as the Interfaces block gives them. `tests/test_db.py`:

```python
import pytest
from sqlalchemy.exc import IntegrityError

from app.db import create_engine_for, owned_session
from app.owners.models import Pet
from app.settings import Settings


def test_engine_creates_a_missing_database_directory(tmp_path):
    settings = Settings(database_path=tmp_path / "fresh" / "data" / "app.db")
    engine = create_engine_for(settings)
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
    finally:
        engine.dispose()
    assert settings.database_path.is_file()


def test_migrations_build_the_owners_schema(app):
    with app.state.engine.connect() as connection:
        tables = {row[0] for row in connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"alembic_version", "owner", "pet"} <= tables


def test_invalid_reference_is_rejected(app):
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"), owned_session(app.state.session_factory) as session:
        session.add(Pet(owner_id=999, kind="dog", name="Rex"))
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/test_db.py -v`

Expected: conftest fails to import with `ModuleNotFoundError: No module named 'app.db'`.

- [ ] **Step 4: Implement `app/db.py`, `app/owners/models.py` and `migrations/env.py`, and extend `create_app`**

Write `env.py` in place of the generated one, as the Interfaces block describes. Its `run(connection: Connection) -> None` calls `context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)`, then runs `context.run_migrations()` inside `context.begin_transaction()`. It imports `app.owners.models` so the owners tables register on `Base.metadata`. That import is otherwise unused, so it carries `# noqa: F401` (E2-21). There is no offline (`--sql`) mode. `app/owners/__init__.py` is empty.

- [ ] **Step 5: Generate the first revision**

Append `backend/data/` to `template/.gitignore` first: the next command creates `backend/data/app.db`, the default database it compares the models against.

Run: `uv run --directory template/backend alembic revision --autogenerate -m "create owners"`

Expected: `Generating …/migrations/versions/<rev>_create_owners.py ... done`, then both post-write hooks run. The revision creates `owner` with its unique `name` and `pet` with its `ON DELETE CASCADE` foreign key (BE-24).

- [ ] **Step 6: Add the migration tasks**

In `template/backend/Taskfile.yml`, give `setup` the description `Install the locked backend dependencies and migrate the local database (fails if uv.lock is stale)` and a second command, `uv run alembic upgrade head`. Add:

```yaml
  migrations:check:
    desc: Migrate a temporary database to head and fail if the models have changes no revision covers
    vars:
      DB_DIR:
        sh: mktemp -d
    cmds:
      - defer: rm -rf '{{.DB_DIR}}'
      # A command prefix, unlike env:, wins over an exported DATABASE_PATH.
      - DATABASE_PATH='{{.DB_DIR}}/check.db' uv run alembic upgrade head
      - DATABASE_PATH='{{.DB_DIR}}/check.db' uv run alembic check
```

Add `- task: migrations:check` as the last command of `check`. The `defer` runs even when a command fails (E2-24). Each command sets `DATABASE_PATH` as a prefix rather than through the task's `env:`, because Task 3.54.0 ranks the OS environment above a Taskfile's `env:` (`task --experiments` shows `ENV_PRECEDENCE: off`): with `DATABASE_PATH` exported, an `env:` entry would be ignored and the check would migrate the developer's database instead of its temporary one.

- [ ] **Step 7: Run the tests and checks to see them pass**

Run: `uv run --directory template/backend pytest tests/test_db.py -v`

Expected: all pass.

Run: `task --dir template setup`

Expected: `uv sync --locked`, then Alembic's `Running upgrade  -> <rev>, create owners` as a structured log line.

Run: `git status --porcelain template/backend/data`

Expected: no output; the database is ignored.

Run: `task --dir template check`

Expected: all pass, ending with `alembic check`'s `No new upgrade operations detected.` (BT-11).

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`; the initialized application's `task setup` now migrates its own database.

- [ ] **Step 8: Commit**

```bash
git add template/.gitignore template/backend/pyproject.toml template/backend/uv.lock template/backend/Taskfile.yml template/backend/app/db.py template/backend/app/main.py template/backend/app/owners template/backend/migrations template/backend/tests/conftest.py template/backend/tests/test_db.py
```

```bash
git commit -m "feat(backend): add SQLite with enforced foreign keys, Alembic migrations and the owners tables"
```

- [ ] **Step 9: Verify that the drift check fails on a model-only change**

Add `nickname: Mapped[str | None]` to `Pet` in `template/backend/app/owners/models.py`, without a revision.

Run: `task --dir template backend:migrations:check`

Expected: FAIL with `FAILED: New upgrade operations detected: [('add_column', None, 'pet', Column('nickname', …))]` and a non-zero exit (E2-18).

Run: `git restore template/backend/app/owners/models.py`

Run: `task --dir template backend:migrations:check`

Expected: PASS. Record both outcomes for the handoff.

---

### Task 6: The `owners` API, session ownership and background tasks

**Decisions:** D2-11 (the Pydantic schemas and the two synchronous handlers), D2-07 (`SessionDep`, handler-owned transactions, ORM for records and Core for the list), D2-09 (no `BackgroundTasks` call in application code; the rule and its test), D2-04 (the required nested-location example through the real endpoint), D2-05 (`create_owner` and `list_owners` with their documented errors), D2-01 (step 6 of `create_app`), D0-14 (the example API), D0-06 (tests under `tests/owners/`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-03 | API | Errors | Field validation | Define and document a Problem Details extension member that identifies each invalid input field and its validation message. | [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) · [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/) |
| BE-12 | API | Models | Requests and responses | Define structured JSON request and response bodies with Pydantic v2 `BaseModel` classes. | [Request bodies](https://fastapi.tiangolo.com/tutorial/body/) · [Response models](https://fastapi.tiangolo.com/tutorial/response-model/) |
| BE-20 | Database | SQLAlchemy | Queries and persistence | Use SQLAlchemy 2.x ORM for mapped records and SQLAlchemy Core for queries and bulk operations that do not need ORM objects. | [SQLAlchemy unified tutorial](https://docs.sqlalchemy.org/en/21/tutorial/) |
| BE-21 | Database | SQLAlchemy | Synchronous execution | Keep synchronous SQLAlchemy and `sqlite3` operations off the event loop. Supply a working database-backed example using synchronous FastAPI handlers or explicit thread offloading. | [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-22 | Database | SQLAlchemy | Session ownership | Define session ownership and transaction boundaries; close sessions reliably and roll back failed transactions. Background tasks own their sessions. | [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-23 | Database | SQLAlchemy | Session verification | Verify commit, rollback and session cleanup. | [FastAPI concurrency](https://fastapi.tiangolo.com/async/) · [SQLAlchemy session basics](https://docs.sqlalchemy.org/en/21/orm/session_basics.html) |
| BE-60 | Background tasks | FastAPI | In-process tasks | Use FastAPI BackgroundTasks for short, best-effort work after an HTTP response. | [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| BT-08 | Testing | HTTP | In-process tests | Use `fastapi.testclient.TestClient` with `httpx2` by default. Use the client as a context manager when testing application startup and shutdown. | [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Starlette TestClient and lifespan](https://starlette.dev/testclient/) |
| BT-10 | Testing | Database | Persistence and rollback | Test the generated database-backed example through TestClient, covering persistence and rollback. | [FastAPI testing dependencies](https://fastapi.tiangolo.com/advanced/testing-dependencies/) |

**Files:**

- Create: `template/backend/app/owners/schemas.py`, `template/backend/app/owners/routes.py`, `template/backend/tests/owners/test_owners.py`, `template/backend/tests/test_background_tasks.py`
- Modify: `template/backend/app/db.py`, `template/backend/app/main.py`, `template/backend/tests/conftest.py`, `template/backend/tests/test_openapi.py`, `template/AGENTS.md.tmpl`

**Interfaces:**

- Consumes: `Owner`, `Pet`, `owned_session`, `app.state.session_factory` (Task 5); `error_responses` and the `errors` extension (Task 4); the `app` and `client` fixtures.
- Produces:
  - `app.db.get_session(request: Request) -> Iterator[Session]`: a synchronous generator that opens `request.app.state.session_factory()` with `with` and yields it, so the session always closes. `SessionDep = Annotated[Session, Depends(get_session)]`. It begins no transaction; the code that writes owns `with session.begin():` (BE-22).
  - In `app.owners.schemas`: `Cat` (`kind: Literal["cat"]`, `name: str`, `lives: int = Field(ge=1, le=9)`), `Dog` (`kind: Literal["dog"]`, `name: str`), `AnyPet = Annotated[Cat | Dog, Field(discriminator="kind")]`, `OwnerCreate` (`name: str`, `pets: list[AnyPet]`) and `Owner` (`id: int`, `name: str`, `pets: list[AnyPet]`). `kind` has no default, so requests and responses share one `Cat` and one `Dog` schema (E2-13).
  - `app.owners.routes.router = APIRouter(prefix="/api/owners", tags=["owners"])` with `create_owner(body: OwnerCreate, session: SessionDep) -> schemas.Owner` (`POST ""`, `status_code=201`, `responses=error_responses(422, 409)`) and `list_owners(session: SessionDep) -> list[schemas.Owner]` (`GET ""`). Both are plain `def`, so FastAPI runs them in its threadpool (BE-21, E2-27).
  - The `sessions` fixture in `conftest.py`, returning a `types.SimpleNamespace` with `begun: list[Session]`, `closed: list[Session]`, `outcomes: list[str]` and `on_event_loop: int`. Session events on `app.state.session_factory` record `after_begin` (the session, plus a count when `asyncio.get_running_loop()` succeeds in that thread, checked under `contextlib.suppress(RuntimeError)`), `after_commit` (`"commit"`) and `after_rollback` (`"rollback"`). SQLAlchemy has no session close event, so `monkeypatch` wraps `Session.close` to append the session before calling the original (E2-20).

- [ ] **Step 1: Write the failing tests**

`tests/owners/test_owners.py`:

```python
from sqlalchemy import func, select

from app.db import owned_session
from app.owners.models import Pet

TOM = {"kind": "cat", "name": "Tom", "lives": 9}
REX = {"kind": "dog", "name": "Rex"}


def test_created_owner_is_listed(client):
    created = client.post("/api/owners", json={"name": "Ada", "pets": [TOM, REX]})
    assert created.status_code == 201
    owner = created.json()
    assert (owner["name"], owner["pets"]) == ("Ada", [TOM, REX])
    assert client.get("/api/owners").json() == [owner]


def test_duplicate_name_is_a_409_and_keeps_nothing_from_that_request(app, client):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    response = client.post("/api/owners", json={"name": "Ada", "pets": [REX]})
    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    assert client.get("/api/owners").json()[0]["pets"] == [TOM]
    with owned_session(app.state.session_factory) as session:
        assert session.scalar(select(func.count()).select_from(Pet)) == 1


def test_invalid_cat_points_at_the_field_not_the_union_branch(client):
    response = client.post("/api/owners", json={"name": "Ada", "pets": [{"kind": "cat", "name": "Tom", "lives": 10}]})
    assert response.status_code == 422
    assert response.json()["errors"] == [{"detail": "Input should be less than or equal to 9", "pointer": "#/pets/0/lives", "location": "body"}]


def test_requests_commit_or_roll_back_and_always_close_their_session(client, sessions):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    client.post("/api/owners", json={"name": "Ada", "pets": [REX]})
    assert sessions.outcomes == ["commit", "rollback"]
    assert len(sessions.begun) == 2
    assert all(any(session is closed for closed in sessions.closed) for session in sessions.begun)


def test_database_work_runs_off_the_event_loop(client, sessions):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    client.get("/api/owners")
    assert len(sessions.begun) == 2
    assert sessions.on_event_loop == 0
```

`tests/test_background_tasks.py` (D2-09):

```python
from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.owners.models import Owner

router = APIRouter()


def add_owner(factory: sessionmaker[Session], name: str) -> None:
    with owned_session(factory) as session:
        session.add(Owner(name=name))


@router.post("/test/background-owner", status_code=202)
def schedule_owner(request: Request, background: BackgroundTasks) -> None:
    background.add_task(add_owner, request.app.state.session_factory, "Grace")


def test_background_task_writes_through_its_own_session(app, sessions):
    app.include_router(router)
    with TestClient(app) as client:
        assert client.post("/test/background-owner").status_code == 202
    assert sessions.outcomes == ["commit"]
    assert any(session is sessions.begun[0] for session in sessions.closed)
    with owned_session(app.state.session_factory) as session:
        assert session.scalars(select(Owner.name)).all() == ["Grace"]
```

Add to `tests/test_openapi.py`:

```python
def test_owners_operations_are_named_after_their_functions(app):
    by_id = {operation["operationId"]: operation for _, _, operation in operations(app.openapi())}
    assert {"create_owner", "list_owners"} <= by_id.keys()
    assert {"201", "409", "422", "500"} == by_id["create_owner"]["responses"].keys()
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/owners tests/test_background_tasks.py tests/test_openapi.py -v`

Expected: the owners tests fail with 404 problems, and the `sessions` fixture errors because `get_session` does not exist.

- [ ] **Step 3: Implement `get_session` and `SessionDep` in `app/db.py`, `app/owners/schemas.py` and `app/owners/routes.py`, and include `owners.routes.router` in `create_app` after `health.router`**

- **`create_owner`:** inside `with session.begin():`, add an ORM `Owner` whose `pets` are ORM `Pet`s built from each `AnyPet` (`lives` stays `None` for a dog), so the insert and its rollback stay in one transaction. On `IntegrityError` whose `orig` is a `sqlite3.IntegrityError` with `sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE"`, raise `HTTPException(409, "An owner with this name already exists.")` from it. Re-raise any other `IntegrityError` (E2-20). Return the saved owner as `schemas.Owner`. `expire_on_commit=False` keeps its attributes readable after the commit.
- **`list_owners`:** one Core `select(Owner.id, Owner.name, Pet.kind, Pet.name.label("pet_name"), Pet.lives).outerjoin(Pet).order_by(Owner.id, Pet.id)`, grouped by owner in Python into `schemas.Owner` values. It returns rows, never ORM objects (BE-20).

Add the `sessions` fixture to `tests/conftest.py` as the Interfaces block gives it.

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/owners tests/test_background_tasks.py tests/test_openapi.py -v`

Expected: all pass.

- [ ] **Step 5: Add the rules to `template/AGENTS.md.tmpl`**, under `## Backend` (D2-09, D2-07)

- Database-backed endpoints are plain `def` handlers that take `SessionDep`. The handler or service that writes owns the transaction with `with session.begin():`.
- Use FastAPI `BackgroundTasks` only for short, best-effort work after a response. Each task opens its own session and transaction with `owned_session(request.app.state.session_factory)`; never hand the request's session to a task.

- [ ] **Step 6: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/db.py template/backend/app/main.py template/backend/app/owners template/backend/tests/conftest.py template/backend/tests/owners/test_owners.py template/backend/tests/test_background_tasks.py template/backend/tests/test_openapi.py template/AGENTS.md.tmpl
```

```bash
git commit -m "feat(backend): add the owners example API with handler-owned transactions"
```

---

### Task 7: The SQLite foreign-key migration procedure

**Decisions:** D2-10 (a revision declares `foreign_keys_off = True`; `env.py` lists the revisions to run in either direction and then disables enforcement outside any transaction, runs one transaction, checks and restores), D2-07 (the `autocommit` switch from SQLAlchemy's recipe, on the connection the engine built).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-17 | Database | SQLite | Foreign-key enforcement | Enable SQLite foreign-key enforcement on every application connection and by default on Alembic connections. | [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) |
| BE-18 | Database | SQLite | Migration exception | Where a SQLite batch migration, in its upgrade or its downgrade, recreates a table that foreign keys reference (including its own), follow SQLite’s documented procedure for other kinds of table schema changes. `PRAGMA foreign_keys` is a no-op inside a transaction, so never change it inside a migration; the revision instead declares that it needs enforcement disabled. Before an upgrade or downgrade that runs such a revision, Alembic’s `env.py` disables enforcement on its connection outside any transaction, using the temporary `autocommit` switch from SQLAlchemy’s foreign-key recipe; runs the migrations in one transaction (`transactional_ddl=True`); runs `PRAGMA foreign_key_check` before committing, rolling back and exiting non-zero if it reports any violation; and in every outcome restores enforcement and confirms it reads 1. | [Alembic batch migrations and referencing foreign keys](https://alembic.sqlalchemy.org/en/latest/batch.html#dealing-with-referencing-foreign-keys) · [SQLite procedure for other schema changes](https://sqlite.org/lang_altertable.html#otheralter) · [SQLite foreign_keys pragma](https://sqlite.org/pragma.html#pragma_foreign_keys) · [SQLite foreign-key integrity check](https://sqlite.org/pragma.html#pragma_foreign_key_check) · [Alembic transactional DDL](https://alembic.sqlalchemy.org/en/latest/api/runtime.html#alembic.runtime.environment.EnvironmentContext.configure.params.transactional_ddl) · [SQLAlchemy SQLite foreign-key support](https://docs.sqlalchemy.org/en/21/dialects/sqlite.html#foreign-key-support) |
| BE-24 | Database | Alembic | Schema migrations | Manage versioned SQLite schema changes with Alembic. | [Autogeneration from SQLAlchemy models](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) · [SQLite batch migrations](https://alembic.sqlalchemy.org/en/latest/batch.html) |

**Files:**

- Create: `template/backend/tests/migrations/test_foreign_keys_off.py`, `template/backend/tests/migrations/base/a1_parent_child.py`, `template/backend/tests/migrations/clean/b2_recreate_parent.py`, `template/backend/tests/migrations/orphan/b2_orphan_child.py`, `template/backend/tests/migrations/undeclared/b2_recreate_without_declaration.py`
- Modify: `template/backend/migrations/env.py`, `template/AGENTS.md.tmpl`

**Interfaces:**

- Consumes: `env.py`'s `run(connection)` and the `alembic_config` fixture (Task 5).
- Produces:
  - The revision contract: a module-level `foreign_keys_off = True` in any revision whose upgrade or downgrade recreates a table that foreign keys reference. Revisions never execute `PRAGMA foreign_keys`.
  - In `env.py`: `needs_foreign_keys_off(migration_context: MigrationContext) -> bool` and `set_foreign_keys(connection: Connection, enabled: bool) -> int`.
  - The failure: `alembic.util.CommandError` whose message contains `foreign_key_check`. Raised programmatically, it reaches the caller; through the `alembic` command line it becomes a non-zero exit (E2-18).

- [ ] **Step 1: Write the test chains and the failing tests**

The chains are test-only revisions under `tests/migrations/`:

- `base/a1_parent_child.py` (`revision = "a1"`, `down_revision = None`) creates `parent (id, name)` and `child (id, parent_id NOT NULL REFERENCES parent(id))`, and inserts parent 1 and a child referencing it. Its downgrade drops both.
- `clean/b2_recreate_parent.py` (`revision = "b2"`, `down_revision = "a1"`, `foreign_keys_off = True`): the upgrade runs `op.batch_alter_table("parent", recreate="always")` adding a nullable `note`, and the downgrade recreates it again, dropping `note`.
- `orphan/b2_orphan_child.py`: the same declaration and upgrade, then `op.execute("DELETE FROM parent WHERE id = 1")`, which orphans the child.
- `undeclared/b2_recreate_without_declaration.py`: `clean`'s upgrade and downgrade without the declaration.

`tests/migrations/test_foreign_keys_off.py`:

```python
from pathlib import Path

import pytest
from alembic import command
from alembic.util import CommandError
from sqlalchemy.exc import IntegrityError

CHAINS = Path(__file__).parent
TABLES = ["alembic_version", "child", "parent"]


def use_chain(config, chain):
    config.set_main_option("path_separator", "newline")
    config.set_main_option("version_locations", f"{CHAINS / 'base'}\n{CHAINS / chain}")
    return config


def database(config):
    connection = config.attributes["connection"]
    try:
        return {
            "version": connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar(),
            "tables": sorted(row[0] for row in connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table'")),
            "parent_columns": [row[1] for row in connection.exec_driver_sql("PRAGMA table_info(parent)")],
            "parents": connection.exec_driver_sql("SELECT count(*) FROM parent").scalar(),
            "foreign_keys": connection.exec_driver_sql("PRAGMA foreign_keys").scalar(),
        }
    finally:
        connection.rollback()


def test_declared_recreate_commits_with_enforcement_restored(alembic_config):
    config = use_chain(alembic_config, "clean")
    command.upgrade(config, "head")
    assert database(config) == {"version": "b2", "tables": TABLES, "parent_columns": ["id", "name", "note"], "parents": 1, "foreign_keys": 1}


def test_declared_recreate_runs_in_the_downgrade_direction(alembic_config):
    config = use_chain(alembic_config, "clean")
    command.upgrade(config, "head")
    command.downgrade(config, "-1")
    assert database(config) == {"version": "a1", "tables": TABLES, "parent_columns": ["id", "name"], "parents": 1, "foreign_keys": 1}


def test_violation_rolls_back_and_fails(alembic_config):
    config = use_chain(alembic_config, "orphan")
    command.upgrade(config, "a1")
    with pytest.raises(CommandError, match="foreign_key_check"):
        command.upgrade(config, "head")
    assert database(config) == {"version": "a1", "tables": TABLES, "parent_columns": ["id", "name"], "parents": 1, "foreign_keys": 1}


def test_undeclared_recreate_is_stopped_by_enforcement(alembic_config):
    config = use_chain(alembic_config, "undeclared")
    command.upgrade(config, "a1")
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        command.upgrade(config, "head")
    assert database(config)["version"] == "a1"
```

`TABLES` doubles as the check that no `_alembic_tmp_*` table survives. The undeclared case is the control: it proves enforcement is on during Alembic runs (BE-17) and that the clean case passes only because of the procedure. `path_separator` is set explicitly because, without it, Alembic warns and splits `version_locations` on spaces, which breaks a checkout path that contains a space (E2-18).

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/migrations -v`

Expected: `test_declared_recreate_commits_with_enforcement_restored` and `test_declared_recreate_runs_in_the_downgrade_direction` fail with `FOREIGN KEY constraint failed` on `DROP TABLE parent`, and `test_violation_rolls_back_and_fails` fails the same way instead of raising `CommandError`. `test_undeclared_recreate_is_stopped_by_enforcement` already passes.

- [ ] **Step 3: Implement the procedure in `env.py`**

- **`needs_foreign_keys_off(migration_context)`:** only `upgrade`, `downgrade` and `stamp` pass `destination_rev`, so without that key in `migration_context.opts` it returns `False`. Otherwise it calls the command's own work function, `migration_context.opts["fn"](migration_context.get_current_heads(), migration_context)`. That function is pure for those commands and returns exactly the steps about to run, in their direction. It is true when any `RevisionStep` among them has a `revision.module` whose `foreign_keys_off` is true (E2-19).
- **`set_foreign_keys(connection, enabled)`:** takes `dbapi = connection.connection.driver_connection`, narrows it with `assert isinstance(dbapi, sqlite3.Connection)`, saves `dbapi.autocommit`, sets it to `True`, executes `PRAGMA foreign_keys=ON` or `OFF`, reads `PRAGMA foreign_keys` back, restores the saved value in a `finally`, and returns the value read. Working on the raw connection keeps SQLAlchemy from opening a transaction around it (E2-20).
- **`migrate(connection)`** (the former body of `run`), in this order:
  1. `context.configure(...)` as before; `off = needs_foreign_keys_off(context.get_context())`; then `connection.rollback()`. Reading the current heads opened a transaction (E2-19), and enforcement can only change outside one.
  2. If not `off`: run as before and return.
  3. Otherwise configure again with `transactional_ddl=True`.
  4. In a `try`: if `set_foreign_keys(connection, False) != 0`, raise `CommandError("foreign key enforcement could not be disabled for the migration")`, so a run never proceeds with enforcement on: the recreate's `DROP TABLE` would then delete the rows of any referencing table declared `ON DELETE CASCADE`, and `foreign_key_check` would find nothing to report. Then, inside `context.begin_transaction()`, call `context.run_migrations()`, then fetch `PRAGMA foreign_key_check` through `connection.exec_driver_sql`. On any row, raise `CommandError(f"PRAGMA foreign_key_check reported violations; the migration was rolled back: {rows}")`. Raising inside the block rolls the whole run back.
  5. In the `finally`: if `set_foreign_keys(connection, True) != 1`, raise `CommandError("foreign key enforcement was not restored after the migration")`.
- **`run(connection)`** ends `env.py`'s own transaction in every outcome: it calls `migrate(connection)`; if that raises, it calls `connection.rollback()` and re-raises, and otherwise it calls `connection.commit()`. `MigrationContext.run_migrations` reads the heads, and creates the version table when there are none, in a transaction that only a migration step ends. A command that runs no step (a no-op `upgrade`, `current`, `ensure_version`), or whose work function raises, would otherwise leave that transaction open. Committing on success also makes the version table that `ensure_version` creates take effect. Both calls are no-ops when Alembic already ended the transaction.
- **Offline (`--sql`) mode:** before anything else, `env.py` raises `CommandError` saying offline (`--sql`) mode is not supported when `context.is_offline_mode()` is true. Alembic would still run `env.py` and only print the DDL, while the procedure above reads and sets PRAGMAs on a live connection, which a SQL script cannot do. Pinned by `test_offline_mode_is_refused`, which calls `command.upgrade(config, "head", sql=True)`.
- **A caller-supplied `config.attributes["connection"]`:** before anything touches it, `env.py` raises `CommandError("config.attributes['connection'] must not be inside a transaction: SQLite's PRAGMA foreign_keys cannot change inside one, and env.py rolls back the transaction it opens to read the current heads")` when `connection.in_transaction()` is true. Alembic does not touch the passed connection before `env.py` runs, so this reflects the caller's state. Refusing is deliberate: Alembic's own `Config` docstring shares a connection inside `engine.begin()`, and rolling that transaction back would silently discard the caller's work.

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/migrations -v`

Expected: all pass.

- [ ] **Step 5: Add the migration rule to `template/AGENTS.md.tmpl`**, under `## Backend` (D2-10)

After changing ORM models, run `uv run alembic revision --autogenerate -m "<change>"` in `backend/`, review the revision, and run `task check`; its `backend:migrations:check` fails on any model change no revision covers. A revision whose upgrade or downgrade recreates a table that foreign keys reference declares `foreign_keys_off = True` at module level, and no revision ever executes `PRAGMA foreign_keys`.

- [ ] **Step 6: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/migrations/env.py template/backend/tests/migrations template/AGENTS.md.tmpl
```

```bash
git commit -m "feat(backend): disable SQLite foreign keys only around declared table-recreating migrations"
```

---

### Task 8: Shared outbound HTTP client and the lifespan shutdown deadlines

**Decisions:** D2-08 (one shared `httpx2.AsyncClient` with default timeouts, closed by the lifespan, `HttpClientDep`, 502 and 504 problems), D2-01 (step 4 of `create_app`: the lifespan composition point on an `AsyncExitStack`), D0-10 (`shutdown_deadline` and `work_deadline` recorded when shutdown begins), D0-06 (features enter the lifespan at this one point).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-08 | HTTP | Outbound client | Client lifecycle | Use `httpx2` as the default client for outbound HTTP calls from backend application code. Follow its documented client reuse and cleanup patterns. | [HTTPX2 clients](https://httpx2.pydantic.dev/advanced/clients/) · [Async support and cleanup](https://httpx2.pydantic.dev/async/) |
| BE-09 | HTTP | Outbound client | Timeouts | Retain httpx2’s default timeouts unless the application needs different values. | [Timeouts](https://httpx2.pydantic.dev/advanced/timeouts/) |
| BE-10 | HTTP | Outbound client | Failure testing | Use httpx2’s documented transport-testing facilities to test application handling of outbound HTTP failures. | [Mock transports](https://httpx2.pydantic.dev/advanced/transports/#mock-transports) |
| BT-08 | Testing | HTTP | In-process tests | Use `fastapi.testclient.TestClient` with `httpx2` by default. Use the client as a context manager when testing application startup and shutdown. | [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) · [Starlette TestClient and lifespan](https://starlette.dev/testclient/) |

**Files:**

- Create: `template/backend/app/http_client.py`, `template/backend/tests/test_http_client.py`
- Modify: `template/backend/app/main.py`, `template/README.md`, `template/AGENTS.md.tmpl`

**Interfaces:**

- Consumes: `problem()` (Task 4), `Settings.shutdown_cleanup_timeout`, and the `app` and `logs` fixtures.
- Produces:
  - `app.http_client.get_http_client(request: Request) -> httpx2.AsyncClient`, which returns `request.app.state.http_client`, and `HttpClientDep = Annotated[httpx2.AsyncClient, Depends(get_http_client)]`.
  - `app.http_client.add_outbound_error_handlers(app: FastAPI) -> None`: registers `httpx2.TimeoutException` → `problem(504)` and `httpx2.HTTPError` → `problem(502)`, using the decorator form. Each handler logs `structlog.get_logger(__name__).error("outbound request failed", exc_info=exc)` first. Starlette picks the most specific class along the exception's MRO, so a timeout is never a 502 (E2-25). Neither body carries upstream details.
  - `create_app` sets `app.state.http_client = httpx2.AsyncClient()` before the routers, with no timeout argument (BE-09), and calls `add_outbound_error_handlers(app)` after `add_problem_details(app)`. SP5 instruments that client inside `create_app`.
  - `app.main.lifespan(app: FastAPI) -> AsyncGenerator[None]`, an `@asynccontextmanager` passed as `FastAPI(lifespan=lifespan)`. `AsyncGenerator`, not `AsyncIterator`: ty reports the `AsyncIterator` form under `@asynccontextmanager` as deprecated, and `ty check` fails on that warning (E2-28, E2-22). Inside `async with AsyncExitStack() as stack`, it opens a `try` before the first entry, enters `app.state.http_client` itself (`await stack.enter_async_context(app.state.http_client)`, the client's documented context-managed form, E2-25), then yields. The `try`'s `finally`, before the stack unwinds, records `app.state.shutdown_deadline = time.monotonic() + settings.shutdown_cleanup_timeout` and `app.state.work_deadline = app.state.shutdown_deadline - TELEMETRY_RESERVE`, with `TELEMETRY_RESERVE = 5.0` (D0-10), so the deadlines are set however the lifespan ends, a failed entry at startup included.
  - The composition rule: SP5 enters its telemetry lifespan before the client and SP6 enters its scheduler lifespan after it, so the scheduler exits first, then the client, then telemetry (D0-10). Deadlines are `time.monotonic()` values.
  - A test seam: a test may replace `app.state.http_client` before entering `TestClient`, because the lifespan enters whatever client is there. An application runs one lifespan; a second raises `RuntimeError: Cannot reopen a client instance, once it has been closed.` (E2-25).

- [ ] **Step 1: Write the failing tests** in `tests/test_http_client.py`

```python
import time
from http import HTTPStatus

import httpx2
import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.http_client import HttpClientDep

router = APIRouter()


@router.get("/test/upstream")
async def call_upstream(client: HttpClientDep) -> dict[str, str]:
    response = await client.get("https://upstream.test/resource")
    response.raise_for_status()
    return {"status": "ok"}


def refuse(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("connection refused", request=request)


def stall(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ReadTimeout("upstream too slow", request=request)


def unavailable(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(503)


@pytest.mark.parametrize(("handler", "status"), [(refuse, 502), (stall, 504), (unavailable, 502)], ids=["connection-failure", "timeout", "upstream-status"])
def test_outbound_failures_become_logged_problems(app, logs, handler, status):
    app.include_router(router)
    app.state.http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/test/upstream")
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {"type": "about:blank", "title": HTTPStatus(status).phrase, "status": status}
    (failure,) = [record for record in logs() if record["event"] == "outbound request failed"]
    assert "exception" in failure


def test_shared_client_keeps_default_timeouts_and_closes_with_the_lifespan(app):
    shared = app.state.http_client
    assert shared.timeout == httpx2.AsyncClient().timeout
    with TestClient(app):
        assert not shared.is_closed
    assert shared.is_closed


def test_shutdown_records_the_cleanup_deadlines(app):
    with TestClient(app):
        before = time.monotonic()
    after = time.monotonic()
    cleanup = app.state.settings.shutdown_cleanup_timeout
    assert before + cleanup <= app.state.shutdown_deadline <= after + cleanup
    assert app.state.shutdown_deadline - app.state.work_deadline == pytest.approx(5)
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/test_http_client.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.http_client'`.

- [ ] **Step 3: Implement `app/http_client.py` and the lifespan in `app/main.py`**

Exactly as the Interfaces block gives them. After this task, `create_app` follows D2-01's order: settings, `configure_logging`, the engine and session factory, the outbound client, `FastAPI(..., lifespan=lifespan)`, the handlers, then the routers.

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory template/backend pytest tests/test_http_client.py -v`

Expected: all pass.

- [ ] **Step 5: Document it**

In `template/README.md`'s Error responses section, add one sentence: an outbound call that fails, and that the application lets propagate, returns 504 (Gateway Timeout) when it timed out and 502 (Bad Gateway) otherwise, with no upstream details in the body.

In `template/AGENTS.md.tmpl` under `## Backend`, add: make outbound HTTP calls with the shared client from `HttpClientDep`, keeping httpx2's default timeouts unless a call needs others, and never create a client per request (BE-08, BE-09).

- [ ] **Step 6: Run the checks**

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/backend/app/http_client.py template/backend/app/main.py template/backend/tests/test_http_client.py template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "feat(backend): share one outbound httpx2 client and record shutdown deadlines in the lifespan"
```

---

### Task 9: SP2 acceptance and handoff

**Decisions:** D0-11 (acceptance through the application's own tasks in `task verify` output, and the handoff), D1-08 (step 3 now runs `setup` and `check`).

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `1 deselected`.

- [ ] **Step 2: Run the acceptance gate**

Run: `task verify`

Expected: `1 passed`. The streamed output shows, in the application initialized with the maximum-length, non-ASCII identifiers: `uv sync --locked`, `alembic upgrade head`, `ruff check`, `ruff format --check`, `ty check`, the backend tests with their coverage table, `alembic upgrade head` on a temporary database, and `No new upgrade operations detected.`

- [ ] **Step 3: Check discovery and the final shape of `create_app`**

Run: `task --dir template --list`

Expected: `check`, `format`, `setup`, `backend:check`, `backend:dev`, `backend:format`, `backend:format:check`, `backend:lint`, `backend:migrations:check`, `backend:setup`, `backend:test` and `backend:types`, each with its description (CI-14).

Read `template/backend/app/main.py` once against D2-01: settings, logging, engine and session factory, the outbound client, the lifespan, the handlers, the routers. Read `template/backend/pyproject.toml` and `.python-version` against BE-01, and `app/db.py` against BE-15 and BE-16 (`sqlite:///` through the `sqlite3` driver), as design §7's review rows ask.

- [ ] **Step 4: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–3, Task 1 Step 12 and Task 5 Step 9, with its observed result line and the operating system it ran on.
  - **Outstanding verification, each with its consequence:**
    - **BT-02:** `backend:setup` fails on a stale lock now. That the image build fails (SP4, `uv sync --locked`) and that CI cannot relock (SP8, `UV_LOCKED=1`) is not verified until those sub-projects exist.
    - **BT-03:** the `dev` group is excluded from `--no-dev` installs (`uv tree --no-dev`), but the production image's runtime-only installation is verified only by SP4.
    - **BE-01:** CPython 3.15 is pinned for local development; CI (SP8) and the production image (SP4) are not yet verified.
    - **PC-19:** `backend:dev` and SP4's startup are the only callers. The root `task dev` (SP3) and production startup after migrations (SP4) invoke the launcher only once those sub-projects land; until then neither path exists to verify.
    - **PC-21:** the README documents recreating the container, which can be exercised only once SP4 ships `compose.yaml`.
    - **D0-10:** the defaults (10 s drain plus 15 s cleanup) are tested, but the test against `stop_grace_period` belongs to SP4. Telemetry (SP5) and the scheduler (SP6) have not yet entered the lifespan, so the deadlines have no consumer yet.
    - **IC-01:** only the contributor's own operating system was exercised. The other runs in CI from SP8 onwards.

## Interfaces for later sub-projects

These names are fixed; SP3–SP8 plans reuse them exactly.

- **Package `app`** (`template/backend/app/`, D0-04): `project.PROJECT_NAME`; `settings.Settings` and `settings.get_settings()`; `main.create_app(settings: Settings | None = None) -> FastAPI` and `main.lifespan`; `logging.configure_logging(level, stream=None)`; `launcher.main(argv=None)`; `problems.{PROBLEM_MEDIA_TYPE, Problem, FieldError, ValidationProblem, problem, error_responses, add_problem_details}`; `db.{Base, create_engine_for, get_session, SessionDep, owned_session}`; `http_client.{get_http_client, HttpClientDep, add_outbound_error_handlers}`; `health.{Health, router}`; `owners.models.{Owner, Pet}`, `owners.schemas.{Cat, Dog, AnyPet, OwnerCreate, Owner}`, `owners.routes.router`.
- **Core settings** (read from the process environment only: no settings class sets `env_file`, and `get_settings()` first loads `backend/.env`, its `ENV_FILE`, into the environment without overriding a variable already set; tests never read a developer's `backend/.env`, because in-process tests build settings explicitly and never call `get_settings()`, except `get_settings()`'s own tests, which point `ENV_FILE` at a `.env` they write under `tmp_path`, and a test that starts the application as a separate process from inside `template/` sets `PYTHON_DOTENV_DISABLED=1`): `DATABASE_PATH`, `HOST`, `PORT`, `LOG_LEVEL`, `SHUTDOWN_DRAIN_TIMEOUT` and `SHUTDOWN_CLEANUP_TIMEOUT` (whole seconds, `int`), `FORWARDED_ALLOW_IPS`. SP4 adds `STATIC_DIR` to the same class.
- **`create_app` integration point** (D0-06): settings, `configure_logging`, `app.state.engine` and `app.state.session_factory`, `app.state.http_client`, `FastAPI(title=PROJECT_NAME, lifespan=lifespan, generate_unique_id_function=lambda route: route.name, responses=error_responses(500))`, `add_problem_details`, `add_outbound_error_handlers`, then the routers (`health.router`, `owners.routes.router`). `app.state.settings` holds the loaded settings.
- **Lifespan:** one `AsyncExitStack`. SP5 enters telemetry before the outbound client, and SP6 enters the scheduler after it. At shutdown `app.state.shutdown_deadline` and `app.state.work_deadline` (`time.monotonic()` values, 5 s apart) are set before anything unwinds.
- **OpenAPI:** operation IDs are function names (`healthz`, `create_owner`, `list_owners`). Error statuses are declared with `error_responses(...)`. `app.openapi` is already wrapped by `add_problem_details`, so an extension such as SP7's 403s wraps the current `app.openapi`, calls it on every call and amends its result idempotently, which keeps FastAPI's `app.openapi_schema` cache and its route-change invalidation. Every route is registered whatever the settings.
- **Errors:** `application/problem+json` with `type`, `title`, `status`, optional `detail`, and on 422 the `errors` extension of `{detail, pointer, location}`; 502 and 504 for outbound failures; one traceback record per unexpected exception.
- **Logging:** one root handler named `app`; JSON lines with `event`, `level`, `logger`, `timestamp` (and `exception`) off a terminal. SP5 adds processors to `configure_logging`'s shared chain and its filter on `uvicorn.access`.
- **Database:** `create_engine_for(settings)` is the only engine constructor. `owned_session(factory)` serves any work outside a request. A revision recreating a referenced table declares `foreign_keys_off = True`. `migrations/env.py` uses `config.attributes["connection"]` when given, and otherwise `get_settings()`. A caller-supplied connection must be outside a transaction: `env.py` refuses one inside a transaction with `CommandError`, and leaves the connection outside a transaction after every command, whether it succeeds or fails. Alembic configuration lives in `backend/pyproject.toml` `[tool.alembic]`; there is no `alembic.ini`.
- **Launcher:** `python -m app.launcher [--reload]` is the only way to start Uvicorn; SP4's `app.serve` calls `main([])`.
- **Tasks:** `backend:setup`, `backend:dev`, `backend:lint`, `backend:format`, `backend:format:check`, `backend:types`, `backend:test`, `backend:migrations:check`, `backend:check`; root `setup`, `check`, `format`. SP3 appends its frontend tasks to the root `setup`, `check` and `format`, and adds `dev`.
- **pytest:** `[tool.pytest]` with `strict = true`, `--import-mode=importlib` and `--cov=app`; markers `workflow` (SP3, `backend/tests/workflow/`) and `packaged` (SP4, `backend/tests/packaged/`), both deselected by `backend:test`. Fixtures: `isolated_environment` (autouse), `settings`, `alembic_config`, `app`, `client`, `logs`, `launcher_env`, `launcher`, `sessions`.

## Evidence

The designs' evidence entries E2-01, E2-02, E2-03, E2-04, E2-05, E2-06, E2-07, E2-08 and E2-09, and SP1's E1-10, E1-11 and E1-15, are cited above without re-verification. The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS with CPython 3.15.0, uv 0.13.1, Task 3.54.0, FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, Pydantic 2.14.4, pydantic-settings 2.16.3, SQLAlchemy 2.1.9, Alembic 1.20.1, httpx2 2.16.2, structlog 26.1.0, pytest 9.2.0, pytest-cov 7.1.0, Ruff 0.17.6 and ty 0.0.112, in a probe project. The versions are observations, not pins (D0-12).

**E2-10** `TestClient` uses httpx2.

- **Source:** `starlette/testclient.py` lines 28–29: `try: import httpx2 as httpx`, with the fallback error "The starlette.testclient module requires the httpx2 package to be installed." `class TestClient(httpx.Client)` takes `raise_server_exceptions: bool = True`.

**E2-11** Creating the uv project.

- **Probe without `--author-from none`:** `uv init --bare --package --build-backend uv --name spa-template-app --python 3.15 <dir>` wrote `authors = [{ name = …, email = … }]`, taken from the machine's git identity.
- **Probe with it:** the file held only `[project]` (`name = "spa-template-app"`, `version = "0.1.0"`, `requires-python = ">=3.15"`, `dependencies = []`) and `[build-system]` (`requires = ["uv_build>=0.13.1,<0.14.0"]`, `build-backend = "uv_build"`). It created no `src/` and no `.python-version`. `uv python pin --directory <dir> 3.15` printed ``Pinned `.python-version` to `3.15` ``.
- **Docs** (https://docs.astral.sh/uv/concepts/build-backend/): "By default, a single root module is expected at `src/<package_name>/__init__.py`." and "These defaults can be changed with the `module-name` and `module-root` settings", with the example `module-name = "FOO"`, `module-root = ""`.
- **Probe, installation:** with `module-name = "app"` and `module-root = ""`, `uv sync --locked --no-editable --no-dev` installed `site-packages/app/*.py` and removed pytest, pytest-cov, ruff and ty. `uv tree --no-dev --depth 1` listed only the runtime dependencies.

**E2-12** The lock under slug substitution, and a stale lock.

- **Probe, substitution:** `uv.lock` contains the sentinel once (`name = "spa-template-app"`). After replacing it with the 64-character `verify-max-length-repository-xxx…` in both `pyproject.toml` and `uv.lock`, `uv sync --locked` succeeded and built the renamed project.
- **Probe, stale lock:** after `uv add --frozen idna`, `uv sync --locked` exited 1 with ``error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.``
- **Help:** `uv add --help` says "--frozen  Add dependencies without re-locking the project".

**E2-13** Documenting problem responses in OpenAPI.

- **Source,** `fastapi/openapi/utils.py`:
  - Lines 482–497: for a response with a `model`, `media_type = route_response_media_type or "application/json"`, so the model's schema always lands under the route's own media type.
  - Lines 509–528: the default `HTTPValidationError` 422 is added only `if (all_route_params or route.body_field) and not any(status in operation["responses"] for status in [http422, "4XX", "default"])`.
- **Docs** (https://fastapi.tiangolo.com/how-to/extending-openapi/): "Now you can replace the `.openapi()` method with your new function." It caches the schema in `app.openapi_schema`.
- **Pydantic:** `pydantic.json_schema.models_json_schema(models, *, …, ref_template='#/$defs/{model}', …)`, "Utility function to generate a JSON Schema for multiple models."
- **Probe, the schema:** with responses declared as `content: {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}` and the override merging `models_json_schema(…, ref_template="#/components/schemas/{model}")[1]["$defs"]`:
  - `GET /healthz` gave `{'200': ['application/json'], '500': ['application/problem+json']}`.
  - `POST /api/owners` gave `{'201': ['application/json'], '500': ['application/problem+json'], '422': ['application/problem+json'], '409': ['application/problem+json']}`.
  - The components were `['Cat', 'Dog', 'FieldError', 'Owner', 'OwnerCreate', 'Problem', 'ValidationProblem']`, with no `HTTPValidationError`, and `Cat` and `Dog` appeared once each with `kind` required. `ty check` raised nothing for the `app.openapi = …` assignment.
- **Probe, an optional discriminated list:** for `pets: list[Annotated[Cat | Dog, Field(discriminator="kind")]] | None`, Pydantic reported `('pets', 0, 'cat', 'lives')`, and the field's schema was `{"anyOf": [{"items": {"discriminator": …, "oneOf": …}, "type": "array"}, {"type": "null"}]}`. A dict value error reported `('labels', 'a/b~c')`.
- **Probe, the handlers end to end:** `lives: 10` gave `#/pets/0/lives`, malformed JSON gave `#`, and path and query errors gave `#/item_id` (`path`) and `#/tags/1` (`query`).

**E2-14** Routes and `Allow` in FastAPI 0.165.

- **PR:** "✨ Add `iter_route_contexts()` for advanced use cases that used to use `router.routes` (e.g. Jupyverse)" (https://github.com/fastapi/fastapi/pull/15785, released in 0.137.2).
- **Release notes,** as reported for 0.137.0: `router.routes` "is no longer a plain list of `APIRoute` objects" and "should be considered an internal implementation detail".
- **Source,** `fastapi/routing.py`:
  - Line 1364: `headers = {"Allow": ", ".join(methods)}`, built from the one matched route.
  - Line 1356: `APIRoute.matches` sets `child_scope["route"] = self`.
  - `iter_route_contexts(routes)` yields `RouteContext` objects whose `methods` and `matches` delegate to the effective route.
- **Probe:** `app.router.routes` held `_IncludedRouter` objects with `methods` `None`, while `iter_route_contexts(app.routes)` gave `/api/owners {'POST'} Match.PARTIAL` and `/api/owners {'GET'} Match.PARTIAL`. `DELETE /api/owners` arrived with `Allow: POST`; the handler's union made it `GET, POST`.

**E2-15** One traceback record for an unexpected exception.

- **Source,** Starlette `middleware/errors.py` lines 183–186: "We always continue to raise the exception. This allows servers to log the error…", then `raise exc`. FastAPI `applications.py` lines 1068–1072 send `500` and `Exception` handlers to `ServerErrorMiddleware`.
- **Source,** Uvicorn `protocols/http/h11_impl.py` lines 414–416 and `httptools_impl.py` line 426: `msg = "Exception in ASGI application\n"`, then `self.logger.error(msg, exc_info=exc)`, on `logging.getLogger("uvicorn.error")`.
- **Probe, through the real launcher:** without the filter, two records carried the traceback (`app.problems` "unhandled exception" and `uvicorn.error` "Exception in ASGI application\n"); with it, only the first.
- **Source,** CPython 3.15 `logging.Filterer.addFilter`: `if not (filter in self.filters): self.filters.append(filter)`.
- **Probe, marking the exception:** `weakref.WeakSet().add(ValueError())` raised "TypeError: cannot create weak reference to 'ValueError' object". Setting an attribute succeeded on `ValueError`, `KeyError`, `sqlite3.IntegrityError`, SQLAlchemy's `IntegrityError`, `httpx2.ConnectError` and `pydantic_core.ValidationError`.

**E2-16** structlog's formatter and foreign records.

- **Source,** `structlog/stdlib.py` lines 1164–1183: for a record not from structlog, `"event": (record.getMessage() if self.use_get_message else str(record.msg))`, then `record.args = ()`, then `if record.exc_info: ed["exc_info"] = record.exc_info`, before `foreign_pre_chain` runs.
- **Probe output, pipeline of Task 2:**
  - `{"owner_id": 3, "event": "owner created", "level": "info", "logger": "app.probe", "timestamp": "2026-11-27T01:40:19.817402Z"}`
  - `{"event": "203.0.113.7:0 - \"GET /healthz HTTP/1.1\" 200", "level": "info", "logger": "uvicorn.access", "timestamp": "…Z"}`
  - an `exception` key holding the full traceback for both a structlog and a standard-library error record.

**E2-17** pydantic-settings and `.env`.

- **Probe, unknown keys:** with `env_file=".env"` and default `extra`, a `.env` holding `AUTH_ENABLED=true` failed: "auth_enabled  Extra inputs are not permitted [type=extra_forbidden, …]". With `extra="ignore"` it loaded `PORT=9001` and the empty `FORWARDED_ALLOW_IPS=` as `''`.
- **Probe, precedence and validation:** `PORT=9002` in the environment beat `PORT=9001` in `.env`, and `PORT=` (empty) raised `ValidationError`. Passing the aliased field by its name made ty warn `pydantic-discarded-extra-argument`, so tests use `FORWARDED_ALLOW_IPS` through the environment.
- **Source,** pydantic-settings 2.16.3 (read during plan review on 2026-11-27): `PydanticBaseEnvSettingsSource.__call__` (`sources/base.py` line 723) iterates only `self.settings_cls.model_fields`, so the environment source never reads a variable that is not one of the class's fields. Of the environment and dotenv sources, only `DotEnvSettingsSource.__call__` (`sources/providers/dotenv.py`, from line 129) adds unknown keys, those of the dotenv file, which `extra="forbid"`, the default, then rejects. Without an `env_file`, `extra` governs nothing read from configuration.

**E2-18** Alembic configuration, commands and hooks.

- **Templates:** `alembic list_templates` lists "pyproject - pyproject configuration, based on the generic configuration."
- **Docs** (https://alembic.sqlalchemy.org/en/latest/tutorial.html): with the pyproject template, `alembic.ini` "contains only database configuration and logging configuration", and when `env.py` gets those elsewhere, "the file can be omitted altogether".
- **Probe, without `alembic.ini`:** `alembic revision --autogenerate`, `alembic upgrade head` and `alembic check` ("No new upgrade operations detected.") all worked. After adding a model column, `alembic check` exited 255 with "FAILED: New upgrade operations detected: [('add_column', None, 'pet', Column('nickname', String(length=100), table=<pet>))]".
- **Source,** `Config.attributes`: "Use this to pass objects into an env.py script, such as passing a `sqlalchemy.engine.base.Connection` when calling commands from `alembic.command` programmatically." `Config.__init__(self, file_=None, toml_file=None, …)`.
- **Source,** `alembic/config.py` lines 569–580: without `path_separator`, Alembic warns "No path_separator found in configuration; falling back to legacy splitting on spaces/commas for version_locations." `newline` maps to `"\n"`. Probe: two locations joined by `"\n"` with `path_separator = newline` loaded both.
- **Probe, post-write hooks:** a revision generated without hooks failed `ruff check` (I001, UP035, UP007). With the two hooks of Task 5, `alembic revision` printed "Running post write hook 'ruff_check' ... Found 10 errors (10 fixed, 0 remaining)", and the file passed `ruff check` and `ruff format --check`.

**E2-19** Knowing in `env.py` which revisions will run.

- **Source,** `alembic/command.py` lines 475–531: `upgrade` and `downgrade` construct `EnvironmentContext(…, fn=upgrade|downgrade, …, destination_rev=revision)`. `stamp` passes `destination_rev` too (line 789). `check` passes `fn=retrieve_migrations` and no `destination_rev` (line 355).
- **Source,** `ScriptDirectory`: `_upgrade_revs` returns steps from `self.iterate_revisions(destination, current_rev, implicit_base=True)`, and `_downgrade_revs` from `self.iterate_revisions(current_rev, destination, select_for_downgrade=True)`.
- **Source, how `fn` reaches the migration context:** `EnvironmentContext.configure` ends with `opts.update(kw)` and passes `opts` on, `MigrationContext.__init__` keeps `self.opts = opts`, and `run_migrations` iterates `self._migrations_fn(heads, self)`. The `EnvironmentContext` docstring describes `fn` as a function "called by the MigrationContext, given the context itself as well as the current revision in the database."
- **Probe, the procedure of Task 7:**
  - `clean`: upgraded with `foreign_keys` reading `0` during the run, to `b2` with enforcement `1` afterwards, and downgraded with `-1` back to `a1`.
  - `orphan`: raised `CommandError: … [('child', 1, 'parent', 0)]`, left version `a1`, the tables `alembic_version`, `child` and `parent`, and enforcement `1`.
  - `undeclared`: raised `IntegrityError: (sqlite3.IntegrityError) FOREIGN KEY constraint failed` on `DROP TABLE parent` and left version `a1`.
  - Reading the current heads left the SQLAlchemy connection with `in_transaction()` true.
  - With the shared connection still open after `upgrade head`, as the `alembic_config` fixture keeps it, it reported `in_transaction()` false, and a write through a second engine to the same file took 0.001 s.

**E2-20** SQLAlchemy and `sqlite3`.

- **Docs** (https://docs.sqlalchemy.org/en/21/dialects/sqlite.html): the foreign-key listener comments "the sqlite3 driver will not set PRAGMA foreign_keys if autocommit=False; set to True temporarily" and runs `ac = dbapi_connection.autocommit`, `dbapi_connection.autocommit = True`, `cursor.execute("PRAGMA foreign_keys=ON")`, then restores `ac`. The pysqlite section recommends `connect_args={"autocommit": False}` ("its recommended value of `False`").
- **Docs** (https://docs.sqlalchemy.org/en/21/orm/session_basics.html): `with Session(engine) as session, session.begin():` with the comments "inner context calls session.commit(), if there were no exceptions" and "outer context calls session.close()". `sessionmaker.begin()` "commits the transaction, closes the session".
- **Probe, the pragma:** on `sqlite3.connect(…, autocommit=False)`, `PRAGMA foreign_keys=ON` executed without the switch left enforcement off (an orphan insert succeeded). With the switch it read `(1,)`, and the orphan insert failed with `sqlite_errorname` `SQLITE_CONSTRAINT_FOREIGNKEY`. A duplicate unique value failed with `SQLITE_CONSTRAINT_UNIQUE` ("UNIQUE constraint failed: o.name").
- **Probe, session events:** `sqlalchemy/orm/events.py` defines no session close event. Listeners on a `sessionmaker` for `after_begin`, `after_commit` and `after_rollback` recorded `['begin', 'commit', 'begin', 'rollback']` for a committed and a duplicate insert, and ignored a `Session` not made by that factory.

**E2-21** Ruff.

- **Probe, the default rule set:** `ruff check --show-settings` lists, among the enabled rules, `B008`, `BLE001`, `S110`, `SIM117`, `PLW1510`, `RUF100`, `UP007`, `UP035`, `I001` and `I002`, and not `E501`. `import app.models  # noqa: F401` in `env.py` raised no `RUF100`, so `F401` does fire on such an import.
- **Docs** (https://docs.astral.sh/ruff/linter/): "The first five categories compose the default rule set" (`correctness`, `suspicious`, `complexity`, `performance`, `style`).
- **Docs** (https://docs.astral.sh/ruff/formatter/): "Currently, the Ruff formatter does not sort imports." and "To sort imports and format, call the Ruff linter and then the formatter: `ruff check --select I --fix` `ruff format`".
- **Probe, the longest name:** `ruff format --check` on `PROJECT_NAME = "Ærøskøbing Café 漢字…"` (the 64-character `VERIFY_NAME`) printed "1 file already formatted".

**E2-22** ty.

- **Probe, exit status:** with only a warning, `ty check` exited 1. Its help offers `--exit-zero-on-warning` ("Use exit code 0 if there are no error-level diagnostics").
- **Probe, handler registration:** `app.add_exception_handler(RequestValidationError, handler)`, with the handler annotated for the subclass, gave `invalid-argument-type`, and so did `FastAPI(exception_handlers=<module-level dict>)`. `app.exception_handler(RequestValidationError)(handler)` passed.
- **Probe, the drain timeout:** `uvicorn.run(…, timeout_graceful_shutdown=<float>)` gave "Expected `int | None`, found `float`", because Uvicorn declares `timeout_graceful_shutdown: int | None = None` (`uvicorn/main.py` line 541).
- **Probe, narrowing:** `assert isinstance(dbapi, sqlite3.Connection)` on `connection.connection.driver_connection` let `dbapi.autocommit` type-check.

**E2-23** pytest and pytest-cov.

- **Docs** (https://docs.pytest.org/en/stable/explanation/goodpractices.html): "For new projects, we recommend to use importlib import mode." Under the default mode, "your test files must have unique names".
- **Probe:** with Task 1's `[tool.pytest]`, `pytest -m "not workflow and not packaged"` reported "collected 3 items / 1 deselected / 2 selected", followed by a "coverage: platform darwin, python 3.15.0-final-0" table of `app/` modules.

**E2-24** Task.

- **Probe, includes:** with `includes: backend: {taskfile: backend/Taskfile.yml, dir: backend}`, `task backend:setup` ran in `…/backend`, and `task --list` printed `* backend:migrations:check:` and the other namespaced tasks with their descriptions.
- **Probe, a temporary database:** a task with `vars: DB_DIR: {sh: mktemp -d}` and `env: DATABASE_PATH: '{{.DB_DIR}}/check.db'` passed the path to its commands. Its `defer: rm -rf '{{.DB_DIR}}'` ran even after a later command failed; the task then exited 201.

**E2-25** httpx2.

- **Probe, the client:**
  - `TimeoutException.__mro__` runs through `TransportError`, `RequestError` and `HTTPError`; `HTTPStatusError.__mro__` runs through `HTTPError`.
  - `AsyncClient().timeout` is `Timeout(timeout=5.0)`.
  - `AsyncClient.__aenter__` raises "Cannot open a client instance more than once." or "Cannot reopen a client instance, once it has been closed."
- **Source,** Starlette's handler lookup walks `type(exc).__mro__` (`_exception_handler.py` lines 16–20).
- **Docs** (https://pydantic.dev/docs/httpx2/guides/async/): "Use `async with httpx2.AsyncClient()` if you want a context-managed client", and "In order to get the most benefit from connection pooling, make sure you're not instantiating multiple client instances".
- **Docs** (https://pydantic.dev/docs/httpx2/advanced/transports/): "The `httpx2.MockTransport` class accepts a handler function".
- **Probe, the handlers end to end:** with Task 8's handlers and a lifespan entering the client, mock transports that raised `ConnectError`, raised `ReadTimeout`, or returned 503 (after `raise_for_status()`) gave 502, 504 and 502 problems. The client was closed after `TestClient` exited, the deadlines were 5.0 apart, and a second `TestClient` on the same application raised the reopen error.

**E2-26** The launcher end to end.

- **Docs** (https://fastapi.tiangolo.com/deployment/manually/): `uv add "uvicorn[standard]"`, and "By adding the `standard`, Uvicorn will install and use some recommended extra dependencies."
- **Probe:** with `uvicorn[standard]` (uvloop 0.23.0, httptools 0.9.0, watchfiles 1.3.0), a launcher equivalent to Task 3's, started as `python -m app.launcher` with the environment of each case, gave:

| Case | `GET /healthz/` with forwarded headers | `uvicorn.access` client | Exit on SIGINT |
|---|---|---|---|
| `127.0.0.1`, default | 307 to `https://127.0.0.1:<port>/healthz` | `203.0.113.7:0` | 0 |
| `::1`, default | 307 to `https://[::1]:<port>/healthz` | `203.0.113.7:0` | 0 |
| `FORWARDED_ALLOW_IPS=192.0.2.1` | 307 to `http://…` | `127.0.0.1:<port>` | 0 |
| `FORWARDED_ALLOW_IPS=` | 307 to `http://…` | `127.0.0.1:<port>` | 0 |
| `FORWARDED_ALLOW_IPS=*` | 307 to `https://…` | `203.0.113.7:0` | 0 |
| `--reload`, default | 307 to `https://…` | `203.0.113.7:0` | 0 |

  Every stdout line was JSON, from the loggers `app.problems`, `uvicorn.access` and `uvicorn.error`.

**E2-27** Synchronous handlers and background tasks under `TestClient`.

- **Probe, the threadpool:** the traceback of an exception raised in a `def` endpoint passes through `fastapi/routing.py` `run_in_threadpool(_run_sync_endpoint, …)` and `anyio.to_thread.run_sync`, so synchronous handlers run off the event loop.
- **Probe, background tasks:** a `BackgroundTasks` task that sleeps 0.3 s had already finished when `client.post` returned ("done right after response: ['Grace']").

**E2-28** The lifespan's return annotation (checked during plan review on 2026-11-27 with `uvx --isolated ty@0.0.112 check --python-version 3.15`). For an `@asynccontextmanager` function annotated `-> AsyncIterator[None]`, ty printed `warning[deprecated]: The overload of 'asynccontextmanager' is deprecated` with "Annotating the return type as `-> AsyncIterator[Foo]` with `@asynccontextmanager` is deprecated. Use `-> AsyncGenerator[Foo]` instead." and exited 1. The same function annotated `-> AsyncGenerator[None]` raised nothing. The SP6 plan's author reported the same result independently (E6-16).

**E2-29** python-dotenv's `load_dotenv` (sources read during plan review on 2026-11-27).

- **Source,** python-dotenv 1.2.4 `dotenv/main.py`: `load_dotenv(dotenv_path=None, stream=None, verbose=False, override=False, interpolate=True, encoding="utf-8")` (lines 388–395) looks for a file with `find_dotenv()` only when both `dotenv_path` and `stream` are `None` (lines 424–425). A given `dotenv_path` is opened as is when it names a file; otherwise `_get_stream` yields an empty stream (lines 61–73) and `set_as_environment_variables` returns before setting anything (lines 101–102), so a missing file loads nothing. `set_as_environment_variables` skips a key already in `os.environ` unless `override` is true (line 105), and writes every other key whose value is not `None` into `os.environ` itself (lines 104–108); a `KEY=` line's value is the empty string (`dotenv/parser.py` lines 138–139). **Docs,** the README (the package's `METADATA`): python-dotenv is added to an application "to make it load the configuration from a `.env` file when it is present (e.g. in development) while remaining configurable via the environment", and `load_dotenv` does "**Not override** existing environment variables (`override=False`)" by default.
- **Source,** the same file, `PYTHON_DOTENV_DISABLED`: `load_dotenv`'s docstring says "If the environment variable `PYTHON_DOTENV_DISABLED` is set to a truthy value, .env loading is disabled", and its first statement returns `False` before finding or reading any file or stream when `_load_dotenv_disabled()` holds (lines 415–422), which is when the variable's value, casefolded, is `1`, `true`, `t`, `yes` or `y` (lines 22–29). **Docs,** the README (the package's `METADATA`, "Disable load_dotenv"): "Set `PYTHON_DOTENV_DISABLED=1` to disable `load_dotenv()` from loading .env files or streams."
- **Metadata:** pydantic-settings 2.16.3 declares `Requires-Dist: python-dotenv>=1.2.2`, so python-dotenv is installed wherever pydantic-settings is.
