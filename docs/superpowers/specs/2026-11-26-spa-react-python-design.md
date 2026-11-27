# spa-react-python — overall design (umbrella)

- **Requirements:** this design and the sub-project designs hold the project's requirements (D0-13). The plans in `../plans/` are the source of truth.
- **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Author's calls:** every decision labelled `D<n>-<nn>` in these documents is Claude's call, made under the user's delegation.
  - **The one exception:** the token that enables Dependabot auto-merge (D8-06) is the user's decision, made on 2026-11-27 after requirements CI-17 and PC-27 were found to conflict when `GITHUB_TOKEN` is used.
  - **The approved changes of 2026-11-27** are the user's decisions too. These designs carry them where they apply, including D0-06's rule that removability is not a design input.
- **Sub-project designs.** Read this document first, then each sub-project in order:

| Order | Design |
|---|---|
| SP1 | [Template repository and initializer](2026-11-26-sp1-template-and-initializer-design.md) |
| SP2 | [Backend foundation](2026-11-26-sp2-backend-foundation-design.md) |
| SP3 | [Frontend and local development](2026-11-26-sp3-frontend-and-local-development-design.md) |
| SP4 | [Production image and deployment](2026-11-26-sp4-production-image-and-deployment-design.md) |
| SP5 | [Observability](2026-11-26-sp5-observability-design.md) |
| SP6 | [Scheduled jobs](2026-11-26-sp6-scheduled-jobs-design.md) |
| SP7 | [Authentication](2026-11-26-sp7-authentication-design.md) |
| SP8 | [CI, release and dependency automation](2026-11-26-sp8-ci-release-and-dependency-automation-design.md) |

## 1. What this is and why

The requirements (IN-01) define a reusable template repository and the React SPA + FastAPI application it generates. My reading of why, drawn only from the requirements:
- **The aim:** give a new project a production-shaped starting point that begins on a current, supported stack. It serves the SPA and API from one container, with observability, OpenID Connect login, scheduled jobs and CI/release automation already working and verified.
- **Removability:** every feature a project does not need can be deleted cleanly. That follows from cohesive feature modules; it is not a design input (D0-06).
- **Who uses it:**
  - developers and their coding agents, guided by the `AGENTS.md` files;
  - operators, who run the published image with `docker compose` on one Docker host.

## 2. Goals, non-goals, anti-goals

- **Goals:** every requirement unit implemented and verified as specified, through eight sub-projects whose seams are defined here.
- **Non-goals:** these are settled by the requirements and must not creep back in:
  - frontend metrics (FE-49);
  - a bundled telemetry collector (BE-31);
  - more than one application container or one host (PC-01, PC-16);
  - multi-process serving (BE-38);
  - durable job queues or persisted dynamic schedules (BE-57, BE-58);
  - version tags or GitHub Releases (PC-27);
  - built-in backup scheduling (PC-40).
- **Anti-goals:** each would be a failure even if everything else worked:
  - a feature that cannot be deleted without rewriting unrelated code;
  - a check that passes without exercising the behaviour it names;
  - a superseded or unmaintained version;
  - credentials, cookies, tokens or authorization codes in logs, traces, container output or browser configuration;
  - a partially written initialization.

## 3. Constraints

IN-01, IC-01–IC-07 and CI-14 (§9) bind every sub-project. Each sub-project's plan carries them verbatim in its Global Constraints (D0-13).

## 4. Approaches

**4.1 Template mechanism**

| Approach | Trade-off | Verdict |
|---|---|---|
| **A. `template/` is a complete, runnable application written with sentinel identifiers (D0-04). One stdlib initializer copies it and substitutes the identifiers.** | Lockfiles resolve and every check runs inside `template/`, and PJ-05's `template/AGENTS.md.tmpl` and CI-21's "created from `template/`" fit it directly. The sentinels must be unique strings, and the initializer must prove none survive. | **Picked.** |
| B. Jinja placeholders rendered by Copier or cookiecutter. | Placeholders make `pyproject.toml`, `package.json` and the lockfiles invalid until rendered. It adds a dependency, which PJ-01's "one Python initialization script" excludes. | Rejected. |
| C. The application at the repository root, with the initializer deleting template-only files. | Template-only and application files mix. GitHub would run the application's workflows inside the template repository. It contradicts the `template/` paths in PJ-05 and CI-21. | Rejected. |

**4.2 Decomposition**

| Approach | Trade-off | Verdict |
|---|---|---|
| **A. Eight sequential sub-projects, each a cohesive module that produces working, testable software (D0-01, D0-02).** | One design and one plan each. Later sub-projects extend the earlier ones' seams. | **Picked.** |
| B. One sub-project per requirement category (backend, frontend, container, CI). | Authentication and telemetry each span three categories. The plans would be huge and not independently testable. | Rejected. |
| C. A single project. | About 216 units would make one unplannable plan. | Rejected. |

## 5. How the parts connect

**D0-01 Sub-projects and ownership.** Each requirement unit has exactly one owning design (D0-13).

| SP | Owns | Delivers |
|---|---|---|
| Umbrella | IN-01, IC-01–IC-07, CI-14 | Cross-cutting conventions (this document) |
| SP1 | PJ-01–PJ-06, LI-01, RI-01, RI-02 | `template/` root, `task init`, `task verify`, licensing, template docs |
| SP2 | BE-01–BE-24, BE-39, BE-60, BT-01–BT-12, PC-18–PC-23 | FastAPI app, Problem Details errors, settings, structured logging, launcher and proxy trust, SQLite/SQLAlchemy/Alembic, example feature, outbound HTTP client, `/healthz`, backend tooling |
| SP3 | FE-01–FE-18, FE-20–FE-38, FE-40, FE-61–FE-64, CI-09–CI-13, RI-03, RI-04 | React SPA, generated API client, routing, forms, frontend tooling, contract tests, `task setup`/`task dev`, application README and AGENTS |
| SP4 | PC-01–PC-17, PC-24, PC-31–PC-33, PC-35, PC-38–PC-40, FE-19 | Dockerfile, SPA delivery, `compose.yaml`, startup migrations, health check, backup/restore, packaged-app checks |
| SP5 | BE-25–BE-38, BE-40–BE-47, FE-39, FE-41–FE-56 | Backend and browser OpenTelemetry, log export, metrics, redaction, runtime frontend config |
| SP6 | BE-56–BE-59 | APScheduler integration |
| SP7 | BE-48–BE-55, FE-57–FE-60 | OpenID Connect login with Authlib, session and CSRF, access policy, React authenticated routes, identity-provider fixture |
| SP8 | CI-01–CI-08, CI-15–CI-21, PC-25–PC-30, PC-34, PC-36, PC-37 | Template and application workflows, image release, Dependabot, merge requirements, end-to-end proof |

**D0-02 Order and why.** The sub-projects run SP1 → SP8. Each sub-project's plan starts from the previous one's finished state and must keep every earlier check green.
- **SP1 first:** RI-02 requires scaffold changes to be verified against initialized output, so the initializer exists before any application code (D0-11).
- **SP2 before SP3:** the frontend's generated client is built from the backend's OpenAPI schema.
- **SP4 next:** the packaged-application checks become available to everything after it.
- **SP5 before SP6 and SP7:**
  - SP6's job-failure logging rides SP2's structured logging, and SP6 shares the shutdown budget with SP5's bounded telemetry flushing (D0-10).
  - SP7 extends SP5's capture defaults with authentication sentinels and checks them in traces and container output (BE-55).
- **SP8 last:** its workflows invoke tasks from every earlier sub-project, and its end-to-end proof (CI-21) needs the final workflows.

Until SP8 lands, each sub-project is verified on the contributor's own operating system (IC-01). SP8 then runs everything on both operating systems and both architectures.

**D0-03 Repository layout.** The template repository's root holds only template-only material. `template/` holds the application, exactly as it lands in a generated repository after re-rooting:

```
README.md  AGENTS.md  LICENSE  Taskfile.yml      template-only (SP1)
initializer/                                     template-only: init script, tests, verify (SP1)
.github/                                         template-only: template CI, Dependabot and the setup action (SP8)
docs/superpowers/                                template-only: designs and plans
template/                                        the application root (D0-05)
```

The initializer removes everything outside `template/` (PJ-05) by construction (D1-04).

**D0-04 Sentinel identifiers.** Wherever an application file needs a project identifier, it uses one of three sentinel values. They were chosen so they never occur by accident.

| Identifier | Sentinel | Replaced by (D1-02) |
|---|---|---|
| Image reference | `ghcr.io/spa-template-owner/spa-template-app` | `ghcr.io/<owner lowercased>/<repo lowercased>` |
| Display name | `SPA Template App` | the project name |
| Slug | `spa-template-app` | the slug derived from the repository name |

- **Order:** substitution runs in the order above.
- **Absence check:** the initializer rejects output that still contains `spa-template` or `SPA Template` (case-insensitive) (D1-04). Application files therefore must not use either string except as a sentinel, so README prose never says "SPA template". SP1's tests check this against the rendered output on every run.
- **Formatter stability:** every line that carries a sentinel must survive the project's formatters unchanged at the longest identifiers the initializer accepts (D1-02), so `task check` passes in any generated project. Where a formatter would reflow a long value, the value sits in a file that formatter ignores (D3-06). `task verify` uses maximum-length, non-ASCII identifiers to catch regressions (D1-08).
- **Fixed names:** the Python import package (`app`), the Compose service name (`app`) and the SQLite file name are fixed. They are never substituted, so no code imports depend on the project name.
- **Workflows:** they derive the image name from `github.repository` at run time, so they contain no sentinel (SP8).

**D0-05 Application layout.** The tree below is what every sub-project builds into:

```
template/
  README.md  AGENTS.md.tmpl  THIRD-PARTY-NOTICES  Taskfile.yml  .gitignore  .dockerignore
  Dockerfile  compose.yaml                                    (SP4)
  .github/workflows/  .github/actions/setup/  .github/dependabot.yml  (SP8)
  backend/                                                    (SP2) uv project
    pyproject.toml  uv.lock  .python-version  Taskfile.yml
    app/            import package; one subpackage per feature
    migrations/     Alembic environment and revisions
    tests/
  frontend/                                                   (SP3) pnpm project
    package.json  pnpm-lock.yaml  Taskfile.yml  index.html  openapi.json  openapi-ts.config.ts
    vite.config.ts  vitest.config.ts  playwright.config.ts  eslint.config.js  tsconfig*.json  components.json
    src/            application; src/client/ is Hey API output; src/routes/ is file-based routes
    e2e/            Playwright tests
```

**D0-06 Feature modules and wiring.** Each feature is a cohesive unit (IC-07):
- **Backend:** one package `backend/app/<feature>/` holding its routes, models, settings class, lifespan context manager and services, with tests under `backend/tests/<feature>/`.
- **Frontend:** one directory `frontend/src/<feature>/`, plus its files under `frontend/src/routes/`.
- **Feature-specific tasks:** namespaced `<feature>:<task>`.

Integration happens only at explicit points, using each tool's own mechanism: `create_app()` in `backend/app/main.py` (settings, router inclusion, middleware, exception handlers, lifespan composition with `contextlib.AsyncExitStack`), the reserved prefixes in `backend/app/frontend.py`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/router.tsx`, `frontend/src/routes/__root.tsx`, `vite.config.ts` proxy entries, the Taskfiles, `compose.yaml`, `pyproject.toml` and `package.json` dependencies and the README.

- **Dependencies point from features to core, never back:** core code never imports feature code except at these integration points. Where core behaviour takes a feature's contribution, the integration point passes it in: `create_app` hands the telemetry package's trace-context processor to `configure_logging`'s `processors` parameter, so core logging imports nothing from telemetry (D2-06, D5-04).
- **Easy to identify (IC-07):** a feature's settings, routes, UI, tasks and deployment entries are found by its package or directory, its settings prefix and its task namespace, without any framework.
- **Tests:** a feature's own tests live in its test directories. Assertions about a feature in shared suites (`check:dev`, the packaged suites) and its settings prefix in the `isolated_environment` fixture are wiring like any other.
- **Features:** `auth` (SP7), `scheduler` (SP6) and `telemetry` (SP5), besides the `owners` example (D0-14).
- **Quality first (the user's decision, 2026-11-27):** every part is built the way a careful engineer builds it for its own sake, with each tool's standard approach. Removability is not a design input: it follows from cohesive feature modules, dependencies that point from features to core, settings owned by their feature, and each library's standard usage. No comment marks a feature's wiring, and no check deletes a feature: this decision withdraws CI-03, which is not implemented (D8-08).

**D0-07 HTTP surface.** All paths are served from one origin (PC-08).

| Path | Owner | Notes |
|---|---|---|
| `GET /healthz` | SP2 | PC-23. Included in OpenAPI, so it has a generated client function. |
| `/api/…` | SP2 (example), SP7 (session, current user, protected example) | JSON API with `application/problem+json` errors. Included in OpenAPI. |
| `/auth/login`, `/auth/callback`, `/auth/logout`, `/auth/logged-out` | SP7 | Browser navigations. Excluded from OpenAPI; logout is a form POST (BE-51). |
| `GET /runtime-config.js` | SP5 | A classic script carrying only public frontend telemetry settings. Excluded from OpenAPI. |
| `GET /metrics/` | SP5 | Exists only when Prometheus scraping is enabled. Excluded from OpenAPI. `/metrics` redirects to it with a 307, because the documented `app.mount("/metrics", …)` serves `/metrics/`, until a `prometheus-client` release supports `add_route` (E5-14). |
| anything else | SP4 | In production, `app.frontend()` serves the SPA. In development, Vite does. |

In development, Vite proxies `/api`, `/auth`, `/healthz` and `/runtime-config.js` to Uvicorn (FE-64). Each owning sub-project adds its own proxy entry.

**D0-08 Configuration.** One core `Settings` class (pydantic-settings) in `backend/app/settings.py` holds application-wide fields such as the database path, host, port, `FORWARDED_ALLOW_IPS` (PC-18), the log level and the shutdown settings (D0-10). Each feature's settings live in its own `BaseSettings` subclass inside its package, read with an environment prefix (`AUTH_`, for example), so each feature owns its settings.
- **Validation:** `create_app()` loads and validates every settings class at startup (BE-13), and the launcher loads the core class before starting Uvicorn (PC-19).
- **One source, the process environment:** every reader reads only the environment, and no settings class sets `env_file`. pydantic-settings reads environment variables by default (D2-02), and the OpenTelemetry SDK reads its `OTEL_*` variables from the environment (E5-01, E5-07), so both always see the same values.
- **OpenTelemetry:** exporter settings use the standard `OTEL_*` environment variables (SP5).
- **Browser:** receives only public values, through `/runtime-config.js` (FE-44, FE-52).
- **Local development:** `get_settings()` (SP2) loads `backend/.env` into the process environment with python-dotenv's `load_dotenv(ENV_FILE)`, where `ENV_FILE = Path(__file__).resolve().parents[1] / ".env"` in `app/settings.py`, so the working directory never matters, as python-dotenv's README documents for development (E2-29). By default it does not override a variable already set, so the environment wins over the file. That call is the only place a dotenv file is read, and `get_settings()` is the one place every entry point passes through (the launcher, `task dev`, Alembic's `env.py`, `create_app()` and the OpenAPI export), so it covers commands run with or without Task.
- **Deployments:** settings come from the operator's environment, which Compose's `env_file` supplies (SP4, D4-04).
- **Tests never read a developer's `backend/.env`:**
  - In-process tests build settings explicitly and never call `get_settings()`, except `get_settings()`'s own tests, which point `ENV_FILE` at a `.env` they write under `tmp_path` and call `get_settings.cache_clear()`. The autouse `isolated_environment` fixture strips the settings' prefixes.
  - Tests that start the application as a separate process from inside `template/` set `PYTHON_DOTENV_DISABLED=1` in that process's environment, which stops `load_dotenv()` loading anything (E2-29). That covers SP3's dev-workflow test, SP3's Vitest contract backend and any other such test.

**D0-09 Task surface.** The application's root `Taskfile.yml` includes `backend/Taskfile.yml` and `frontend/Taskfile.yml` as the `backend` and `frontend` namespaces, each with its own `dir`. Every public task has a `desc`, so it appears in `task --list` (CI-14). Helpers are `internal: true`.

| Task | Introduced by | Purpose |
|---|---|---|
| `setup` | SP2, completed by SP3 | Install dependencies and browsers, and migrate the local database, without starting servers (CI-09) |
| `dev` | SP3 | Run Vite and the launcher with reload (CI-10, CI-11) |
| `check` | SP2, extended by every SP | Every baseline project check that needs no Docker (CI-02) |
| `format` | SP2 and SP3 | Apply Ruff and Prettier formatting |
| `api:generate` | SP3 | Export OpenAPI and regenerate the client (FE-11) |
| `image:build`, `image:check` | SP4, extended by SP7 | Build the production image; run the packaged-application checks against it |

Granular tasks such as `backend:lint` and `frontend:types` stay public, so a developer, an agent or CI can run any single check. Workflows call these same tasks (CI-15, SP8). The template repository's own root Taskfile is separate (D1-08).

**D0-10 Shutdown budget.** Uvicorn shuts down in two phases (E2-03). First it drains: it stops accepting requests and waits for in-flight ones, bounded by `timeout_graceful_shutdown` (unbounded by default). Then it runs the ASGI lifespan shutdown, which has no timeout at all. The application's shutdown budget therefore has two parts, both core settings in whole seconds (SP2):

| Setting | Default | Bounds |
|---|---|---|
| `SHUTDOWN_DRAIN_TIMEOUT` | 10 s | Passed by the launcher as `timeout_graceful_shutdown`; bounds the request drain |
| `SHUTDOWN_CLEANUP_TIMEOUT` | 15 s | Bounds the lifespan shutdown |

- **The cleanup deadlines:**
  - When lifespan shutdown begins, the application lifespan records two deadlines on `app.state`:
    - `shutdown_deadline = now + SHUTDOWN_CLEANUP_TIMEOUT`;
    - `work_deadline = shutdown_deadline − 5 s`. The final 5 s are reserved for telemetry.
  - It then unwinds the feature lifespans in reverse order of entry. The scheduler waits for in-flight jobs only until `work_deadline` (SP6), then the outbound client closes.
  - Telemetry shuts down its providers last, each shutdown flushing what the provider holds, and waits for them only until the telemetry reserve ends, never past `shutdown_deadline` (D5-01). Shutdown logs, including an over-budget warning, are therefore still exported.
- **The documented budget:** drain plus cleanup, 25 s by default. `compose.yaml` sets `stop_grace_period: 30s`, which exceeds it (PC-03, SP4). A test fails if the configured defaults ever reach or exceed the grace period.
- **Work over budget:** work still running when the budget is spent may be interrupted. The README states this, as PC-03 permits.

**D0-11 Verification model.**
- **Each sub-project's acceptance:**
  - Every verification unit it owns passes through the application's own tasks, in an application materialized by `task verify` (D1-08). From SP4 on, `task image:check` is included.
  - All earlier sub-projects' checks still pass.
  - Its handoff lists the checks run, their results, and any verification not yet possible together with its consequence (IC-05). Linux and both CPU architectures are not verified until SP8.
- **Units finished by a later sub-project:** some owned units name behaviour that only a later sub-project brings. The owning sub-project verifies what exists and marks the rest outstanding in its handoff. The completing sub-project's plan carries the unit again and finishes its verification.

| Owner | Unit | Completed by |
|---|---|---|
| SP1 | LI-01 | SP4 (`THIRD-PARTY-NOTICES` inside the image) |
| SP3 | CI-10, CI-11 | SP6 (the scheduler started and stopped by the lifespan) |
| SP3 | CI-12, FE-35 | SP7 (no identity-provider configuration; authenticated navigation) |
| SP1 | `task verify` step 3 (D1-08) | SP2 (the application gains `setup` and `check`) |
- **Test placement:**
  - Backend tests: pytest in `backend/tests/`.
  - Frontend unit, component and contract tests: Vitest projects.
  - Browser end-to-end tests: Playwright.
  - Tests against the packaged application (pytest marker `packaged` and Playwright project `packaged`) run only in `image:check`. The backend and frontend suites are never repeated per architecture (IC-01).

**D0-12 Versions.**
- **Selection:** every dependency is selected when its plan task adds it, as the then-current stable release. It is verified against that version's documentation and recorded in `pyproject.toml` plus `uv.lock`, or `package.json` plus `pnpm-lock.yaml` (IC-02, IC-04).
- **pnpm's age gate:** for pnpm dependencies, "then-current stable release" means the newest stable release that pnpm's default age gate (`minimumReleaseAge`, 1440 minutes, E3-21) admits, because the gate is the tool's documented default and protects against a compromised fresh release.
- **Fixed by the requirements:** CPython 3.15 (BE-01), Node.js 26 LTS (FE-01), TypeScript 7 with TypeScript 6 side by side (FE-03), `python:3.15-slim-trixie` (PC-06) and SQLAlchemy 2.1-era instrumentation constraints (BE-45).
- **Not fixed here:** these documents name no other versions. Versions quoted in the evidence are what the sources said on 2026-11-26. They are not pins.
- **CI runners:** runner labels are pinned to explicit current images rather than `-latest` (SP8).

**D0-13 Traceability.** The designs hold the requirement units. Each unit is a row in exactly one design's Requirements table: this document's §9 or its owning sub-project's §8 (D0-01). Unit IDs are:
- `IN-01` for the project's scope;
- `IC-nn` for the implementation conventions;
- `<section code>-nn` for every other unit, with codes BE, BT, FE, PC, CI, PJ, LI and RI.

Decisions are `**D<n>-<nn>**` and evidence is `**E<n>-<nn>**`. Every ID a design or plan cites resolves to its definition.

Each plan carries its sub-project's units in the tasks that implement them, and this document's units in its Global Constraints. CI-03 is the exception: the user's feature-removal decision withdraws it, so no plan implements it, and the SP8 design keeps its row only as a record (D0-06, D8-08).

**D0-14 Example feature (`owners`).** The baseline ships one small database-backed example. It serves the example-driven requirements listed under **Users** and is a feature package like any other (D0-06).
- **API:**
  - `POST /api/owners` takes `{name, pets: [Cat | Dog]}`. `pets` is a discriminated union on `kind`: Cat is `{kind: "cat", name, lives: 1–9}` and Dog is `{kind: "dog", name}`. Success returns 201 with the owner and their pets.
  - `GET /api/owners` lists owners.
- **Storage:** an owner's name is unique. Tables `owner` and `pet` have a foreign key from `pet.owner_id` to `owner.id`.
- **Validation:** an invalid Cat's `lives` produces FE-08's Pydantic location `["body", "pets", 0, "cat", "lives"]`.
- **Users:**
  - SP2 (BE-21 to BE-23, BT-10): persistence, rollback on a duplicate name (409), foreign-key rejection and the nested request body.
  - SP3 (FE-07, FE-08, FE-10): typed success, the nested-form fixture, and mutation with cache invalidation.
  - SP4 and SP8 (PC-37, PC-39, CI-07): application writes on the named volume, restored data, and packaged contract verification.

## 6. Interfaces between sub-projects

| Producer → consumer | Interface |
|---|---|
| SP1 → all | `template/` root; sentinels (D0-04); `task verify`; `template/THIRD-PARTY-NOTICES` |
| SP2 → SP3 | OpenAPI from `create_app()` with clean operation IDs; Problem Details with the `errors` extension (D2-04); `GET /healthz`; the `owners` example |
| SP2 → SP4–SP7 | `create_app(settings)`; core `Settings`; `python -m app.launcher`; the `configure_logging()` pipeline; the session factory and session helpers; the lifespan composition point; the shared outbound client |
| SP3 → SP4–SP8 | `pnpm run build` (type check first); Vitest projects; the Playwright suite with a configurable `baseURL`; `task setup`, `task dev` and `task check` |
| SP4 → SP5–SP8 | Image and Compose service; `task image:build` and `task image:check`; the packaged pytest and Playwright suites; the template task `verify:image` |
| SP5 → SP6, SP7 | Telemetry lifespan; redaction filter; the in-test OTLP receivers; frontend error reporting |
| SP7 → SP8 | The authentication-enabled packaged run inside `task image:check` (D7-06) |
| SP1–SP7 → SP8 | Every public task named in D0-09 and in each sub-project's Interfaces section |

## 7. Calls worth checking first

These are the decisions most likely to differ from what you would have chosen:
- D0-02, the order;
- D0-04, the sentinel values;
- D0-06, the integration points through which features join the core;
- D0-14, the example domain;
- D1-02, which identifiers are collected and how they are derived;
- D2-04, the shape of the `errors` extension;
- D2-09, no baseline BackgroundTasks call;
- D2-08, the outbound-failure handling;
- D5-03, `/runtime-config.js`;
- D7-03, the CSRF mechanism;
- D8-03, the release flow;
- D2-07, every SQLite connection running with `autocommit=False`;
- D4-03, reserving `/api` and `/auth` with a dependency on the frontend router.

## 8. Evidence

Claims this document adds are verified in the owning sub-project's Evidence section, where each decision that depends on them is made.

## 9. Requirements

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

## 10. Left to the builder

- Internal module and function names beyond those fixed here or in the sub-project designs, so long as the feature boundaries (D0-06) hold.
- Comment wording, and the exact phrasing of README sections, as long as each covers what its unit lists.
