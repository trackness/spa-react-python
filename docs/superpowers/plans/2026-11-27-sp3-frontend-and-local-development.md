# SP3 — Frontend and local development Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `template/frontend/` becomes a React SPA that talks to FastAPI only through a client generated from the backend's own OpenAPI schema, with its type, lint, format, unit, browser and contract checks, and the application gains `task dev`, the completed `task setup` and `task check`, `task api:generate` and its README and `AGENTS.md`.

**Architecture:** `frontend/package.json` scripts are the one definition of every frontend command; the frontend Taskfile, the root Taskfile and (from SP4) the Dockerfile call them (D3-02). `src/main.tsx` builds one `QueryClient` and the TanStack router from `src/router.tsx`; routes are files under `src/routes/`, and every backend call goes through Hey API's generated SDK, query options and Zod schemas in `src/client/` (D3-04, D3-06). Vitest runs a Node `unit` project and a Chromium `browser` project whose `globalSetup` starts the real backend through SP2's launcher, so contract tests exercise FastAPI through the generated client (D3-10). `task dev` runs Vite and the launcher as concurrent Task dependencies, and a pytest workflow check drives it end to end, Ctrl-C included (D3-13, D3-14).

**Tech Stack:** Node.js 26 LTS through pnpm's `devEngines.runtime`, pnpm, TypeScript 7 (with TypeScript 6 beside it as `typescript`), React, Vite with `@vitejs/plugin-react`, TanStack Router (Vite plugin and `tsr` CLI), TanStack Query, TanStack Form, Zod, Hey API `@hey-api/openapi-ts`, shadcn/ui on Tailwind CSS, Vitest with `@vitest/browser-playwright`, `vitest-browser-react` and `@vitest/coverage-v8`, Playwright Test, ESLint with typescript-eslint, `eslint-plugin-react-hooks` and `@tanstack/eslint-plugin-query`, Prettier, Task, and SP2's backend (uv, FastAPI, Uvicorn, pytest).

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp3-frontend-and-local-development-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs, and the "Interfaces for later sub-projects" sections of the SP1 and SP2 plans, before starting; this plan implements what the designs decide and cites their decisions and evidence by ID.

**Prerequisite:** SP2 (Backend foundation) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → … → SP8). This plan starts from SP2's finished state: `template/backend/` with `create_app`, the launcher, the `owners` example and the `backend:*` tasks; the root `template/Taskfile.yml` with `setup`, `check` and `format`; and SP1's `task test` and `task verify`, both passing.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP3 owns FE-01, FE-02, FE-03, FE-04, FE-05, FE-06, FE-07, FE-08, FE-09, FE-10, FE-11, FE-12, FE-13, FE-14, FE-15, FE-16, FE-17, FE-18, FE-20, FE-21, FE-22, FE-23, FE-24, FE-25, FE-26, FE-27, FE-28, FE-29, FE-30, FE-31, FE-32, FE-33, FE-34, FE-35, FE-36, FE-37, FE-38, FE-40, FE-61, FE-62, FE-63, FE-64, CI-09, CI-10, CI-11, CI-12, CI-13, RI-03 and RI-04.
- D0-02: SP3 starts from SP2's finished state and keeps every earlier check green: `task test` and `task verify` pass at the end of every task.
- D0-11: acceptance runs through the application's own tasks in output that `task verify` materializes (D1-08). The handoff lists the checks run, their results, and every verification not yet possible with its consequence (IC-05). CI-10 and CI-11 are completed by SP6 (the scheduler started and stopped by the lifespan); CI-12 and FE-35 by SP7 (no identity-provider configuration; authenticated navigation). SP3 verifies what exists and marks those parts outstanding.
- D0-12: each dependency is added with `pnpm add` (or `uv add` for the backend) when its task needs it, as the then-current stable release, verified against that release's documentation, and recorded in `package.json` plus `pnpm-lock.yaml`. For pnpm dependencies, "then-current stable release" means the newest stable release that pnpm's default age gate (`minimumReleaseAge`, 1440 minutes, E3-21) admits, because the gate is the tool's documented default and protects against a compromised fresh release. This plan names no version beyond Node.js 26 LTS, TypeScript 7 with TypeScript 6 beside it, and CPython 3.15; the versions in its Evidence are observations, not pins.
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

- **Prerequisites for the implementer:** git, Task, uv and pnpm. pnpm 12 is a native executable that needs no Node.js, and the project's Node.js arrives through pnpm (E3-19, E3-36).
- **Commands:** every command in this plan is one command, run from the repository root. Frontend commands use `pnpm --dir template/frontend …`, backend commands `uv run --directory template/backend …`, and application tasks `task --dir template …`. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** frontend files express the project's identity only through the slug `spa-template-app` (the `name` in `package.json`) and the display name `SPA Template App` in `src/project.ts` and `index.html`'s `<title>`. Both of those files are in `.prettierignore`, because Prettier would reflow a long name (D3-06). `openapi.json` carries the backend's `PROJECT_NAME` as its title and is generated. Tests import `projectName` instead of repeating it. SP1's `task test` rejects any other `spa-template` or `SPA Template` text.
- **Generated files:** `openapi.json`, `src/client/**` and `src/routeTree.gen.ts` are committed, never edited by hand, and excluded from ESLint, Prettier and coverage (D3-03, D3-04).
- **Test placement (D0-11):** `src/**/*.test.ts` runs in the Node `unit` project; `src/**/*.test.tsx` runs in the Chromium `browser` project; `*.contract.test.tsx` are the browser tests that exercise the real backend; `src/test/` holds test-only support; Playwright tests live in `e2e/`. Nothing under `src/routes/` is a test, because the router generator treats every file there as a route.
- **Ignored output first:** `template/.gitignore` gains each new output directory in the same task that first creates it, before `task test` runs. SP1's initializer copies every untracked file that git does not ignore (D1-04), so an unignored `node_modules/` would be copied into every application.
- **Formatting:** the code blocks in this plan fix content, not layout. Every task runs `task --dir template format` (Ruff and Prettier) before `task --dir template check`, so the committed files carry the formatters' layout.
- **Commits:** each task ends green: `task --dir template check`, `task test` and `task verify` all pass before its commit.

## Review Focus

Inputs the designs imply that no unit's own check exercises and that are most likely to bite a person using the frontend. Each line names the test that pins it.

- **A form submit that fails without a validation problem** (the network drops, a proxy answers 502 with an HTML page, or the backend returns a 500 problem with no detail): the form must say so rather than do nothing. `formErrorsFromProblem` returns a generic form-level message. Pinned by `anything else is a generic form error` (Task 3).
- **A 422 whose errors name no form field** (`pointer: "#"` for a body that is not valid JSON, or a `query` or `path` location, D2-04): the message must still reach the user, as the form-level error. Pinned by `errors that name no form field become the form error` (Task 3).
- **A problem with a safe detail that is not a validation failure**, such as the 409 for a duplicate owner name: the form shows that detail. Pinned by `another problem shows its detail` (Task 3).
- **A field name containing `/` or `~`:** SP2 escapes them as RFC 6901 requires (`~1`, `~0`), so the client must decode them before naming the field. Pinned by the `pointerToFieldName` table (Task 3).
- **A `task setup` that fails part-way (a dropped download), or a lockfile or migration that changes after `git pull`:** the next `task dev` must run setup again. Task's `timestamp` method records its own stamp even when the task fails (E3-33), so the marker is a `generates` file written only after `setup` succeeds. Pinned by `test_dev_runs_setup_only_when_it_is_missing_or_stale` (Task 6).

## File structure

Paths are relative to `template/` unless they start with `template/` or `docs/`.

| Path | Responsibility | Task |
|---|---|---|
| `.gitignore` | Adds the frontend's output directories and `.task/` | 1, 3, 6 |
| `Taskfile.yml` | Includes `frontend/Taskfile.yml` as `frontend`; extends `setup`, `check`, `format`; adds `dev`, `check:api`, `check:dev`, `api:generate` and their internal helpers | 1, 2, 3, 6 |
| `README.md`, `AGENTS.md.tmpl` | Getting started, checks, API client and toolchain-update sections; agent rules (D3-15) | 7 |
| `THIRD-PARTY-NOTICES` | Adds shadcn/ui's MIT notice (D3-16) | 5 |
| `backend/app/openapi.py`, `backend/tests/test_openapi_export.py` | Writes `create_app().openapi()` to a file without a server (D3-05) | 2 |
| `backend/tests/workflow/test_dev.py` | `check:dev`: `task dev` end to end, and the setup marker (D3-14) | 6 |
| `frontend/package.json`, `frontend/pnpm-lock.yaml` | Toolchain declarations, dependencies, the scripts that define every frontend command (D3-01, D3-02) | 1–6 |
| `frontend/Taskfile.yml` | The `frontend` namespace: `setup`, `dev`, `lint`, `format`, `format:check`, `types`, `test`, `e2e` | 1, 3, 6 |
| `frontend/tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json`, `tsconfig.test.json` | Project references, all `strict` (D3-12) | 1 |
| `frontend/vite.config.ts` | Router and React plugins, the `@` alias, the dev server and `backendProxy` (D3-13) | 1, 5 |
| `frontend/eslint.config.js`, `frontend/.prettierignore` | Lint and format configuration (D3-12) | 1 |
| `frontend/index.html`, `src/main.tsx`, `src/router.tsx`, `src/project.ts`, `src/routes/__root.tsx`, `src/routes/index.tsx`, `src/routeTree.gen.ts` | Bootstrap, router, home page (D3-06, D3-08) | 1, 3, 4, 5 |
| `frontend/openapi-ts.config.ts`, `frontend/openapi.json`, `src/client/` | Hey API configuration and its generated output (D3-04) | 2 |
| `frontend/vitest.config.ts`, `src/test/backend.ts`, `src/test/render.tsx` | The `unit` and `browser` projects, the contract backend, render helpers (D3-10) | 3 |
| `src/lib/problem-errors.ts`, `src/lib/problem-errors.test.ts` | The server-error-to-field helper (D3-09) | 3 |
| `src/home.test.tsx` | Home page states (FE-31, FE-32, FE-33) | 3 |
| `src/components/route-feedback.tsx`, `src/router.test.tsx` | Shared pending, error and not-found components and their tests (D3-07) | 4 |
| `frontend/components.json`, `src/index.css`, `src/lib/utils.ts`, `src/components/ui/` | shadcn/ui setup and components (D3-09) | 5 |
| `src/test/pets-form.tsx`, `src/owners.contract.test.tsx` | Test-only fixtures and the contract tests (D3-10) | 5 |
| `frontend/playwright.config.ts`, `frontend/e2e/first-run.spec.ts` | Playwright suite with a configurable `baseURL` (D3-11) | 6 |

---

### Task 1: Frontend project, toolchain declarations, route tree and the static checks

**Decisions:** D3-01 (`devEngines` and the TypeScript aliases), D3-02 (`package.json` scripts as the one definition; this task adds `typecheck`, `build`, `lint`, `format` and `format:check`), D3-03 (plugin order, the committed route tree, `tsr generate` before `tsc -b`), D3-06 (`main.tsx`, `router.tsx`, `project.ts`, `index.html`), D3-12 (ESLint, Prettier, TypeScript project references), D3-13 (the dev server's port and proxy settings in `vite.config.ts`), D3-14 (`setup` and `check` gain the frontend), D0-04 (sentinels), D0-05 (the `frontend/` layout), D0-06 (`main.tsx`, `router.tsx` and `__root.tsx` are integration points), D0-09 (the `frontend` namespace), D0-12 (dependency selection), D2-14 (the root tasks call the `backend` ones).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-01 | Toolchain | Node.js | Runtime | Use Node.js 26 LTS for local frontend development, CI and the frontend image build stage. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-02 | Toolchain | Node.js | Version pin | Declare one exact Node.js version in `devEngines.runtime` in `frontend/package.json`, pnpm's documented runtime declaration, which pnpm records in its lockfile. Local development and the frontend image build stage get Node from it through pnpm (a full, non-production install), and CI gets it through `actions/setup-node`, which reads `devEngines.runtime`. Change the version everywhere by updating that one declaration. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-03 | Toolchain | TypeScript | Version | Use TypeScript 7 for type checking and builds. Where a required tool needs the TypeScript compiler API that TypeScript 7.0 does not provide (typescript-eslint, Hey API), install TypeScript 6 beside it using the TypeScript team's documented side-by-side setup, with TypeScript 7 aliased as `typescript7`, because `@typescript/native` collides with typescript-eslint's optional peer. Remove TypeScript 6 once stable releases of those tools support TypeScript 7. | [TypeScript 7.0 announcement](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) |
| FE-04 | Dependencies | pnpm |  | Use pnpm and commit `pnpm-lock.yaml`. Use `pnpm install --frozen-lockfile` in CI and the production image build. Declare one exact pnpm version in `devEngines.packageManager` in `frontend/package.json` with `"onFail": "ignore"`, so `pnpm-lock.yaml` stays a single YAML document: with any other `onFail` value pnpm writes a leading boot document, GitHub's dependency graph then does not detect the dependencies in `pnpm-lock.yaml`, and Dependabot alerts and security updates are not created for them. | [pnpm install](https://pnpm.io/cli/install) · [pnpm version declaration](https://pnpm.io/package_json#devenginespackagemanager) · [pnpm lockfile documents](https://pnpm.io/lockfile#when-a-lockfile-has-two-documents) · [Dependabot pnpm support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories#pnpm) |
| FE-20 | Quality | Formatting |  | Use Prettier to format frontend source files. | [Prettier installation and usage](https://prettier.io/docs/install) |
| FE-21 | Quality | Type checking | Configuration and scope | Use TypeScript with `strict` enabled and Vite-compatible project configuration. Provide a type-check command using `tsc -b`, covering application code, generated API consumers, tests and tooling configuration. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-22 | Quality | Type checking | Route generation order | Ensure route-tree generation completes before checking code that imports it. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-23 | Quality | Type checking | Build and check integration | Include type checking in local project checks and CI, and require it to pass before accepting the production frontend build. Verify the workflow from a clean checkout. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-24 | Quality | Linting |  | Run ESLint with typescript-eslint, React’s `eslint-plugin-react-hooks` and `@tanstack/eslint-plugin-query` to check TypeScript with type-aware rules, React Hooks usage and TanStack Query usage. | [Type-aware linting](https://typescript-eslint.io/getting-started/typed-linting/) · [React Hooks rules](https://react.dev/reference/eslint-plugin-react-hooks) · [TanStack Query rules](https://tanstack.com/query/latest/docs/eslint/eslint-plugin-query) |
| FE-34 | Routing | TanStack Router | File-based route generation | Use TanStack Router with its Vite plugin and file-based routes. Generate the route tree as part of the Vite development and build workflow. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |
| FE-62 | Build | Vite | Development and build | Use Vite with `@vitejs/plugin-react` to serve the React SPA during development and build its static assets for production. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| FE-63 | Build | Vite | Type-check prerequisite | Accept the production frontend build only after the Frontend type checking workflow passes with the generated route tree available. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| FE-64 | Build | Vite | API proxy | Proxy development API requests, including `GET /healthz`, to FastAPI so the SPA uses origin-relative API URLs in both environments. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| CI-09 | Development | Contributor startup | Setup | From the generated repo root with the README’s toolchain prerequisites installed, `task setup` prepares project dependencies and the local application SQLite schema without starting servers. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-13 | Development | Taskfile | Public command surface | Ship a root `Taskfile.yml` in each generated project. Expose the contributor commands (`task setup` and `task dev`) and project checks through the Taskfile. | [Task guide](https://taskfile.dev/docs/guide/) |

**Files:**

- Create: `template/frontend/package.json`, `template/frontend/pnpm-lock.yaml`, `template/frontend/Taskfile.yml`, `template/frontend/index.html`, `template/frontend/tsconfig.json`, `template/frontend/tsconfig.app.json`, `template/frontend/tsconfig.node.json`, `template/frontend/tsconfig.test.json`, `template/frontend/vite.config.ts`, `template/frontend/eslint.config.js`, `template/frontend/.prettierignore`, `template/frontend/src/main.tsx`, `template/frontend/src/router.tsx`, `template/frontend/src/project.ts`, `template/frontend/src/routes/__root.tsx`, `template/frontend/src/routes/index.tsx`, `template/frontend/src/routeTree.gen.ts`
- Modify: `template/Taskfile.yml`, `template/.gitignore`

**Interfaces:**

- Consumes: SP2's root `template/Taskfile.yml` (`includes: backend`, tasks `setup`, `check`, `format`), the `backend:*` tasks, the core setting `PORT` (D2-02) and SP1's `task test` and `task verify`.
- Produces:
  - `frontend/package.json` with `"name": "spa-template-app"`, `"private": true`, `"type": "module"`, `devEngines.runtime` `{ "name": "node", "version": "<exact Node.js 26 LTS release>", "onFail": "download" }` and `devEngines.packageManager` `{ "name": "pnpm", "version": "<exact pnpm release>", "onFail": "ignore" }`.
  - Scripts: `typecheck` = `tsr generate && tsc -b`; `build` = `pnpm run typecheck && vite build`; `lint` = `tsr generate && eslint .`; `format` = `prettier --write .`; `format:check` = `prettier --check .`. `tsc` is TypeScript 7's compiler from the `typescript7` alias (E3-20).
  - `src/project.ts`: `export const projectName = 'SPA Template App'`.
  - `src/routes/__root.tsx`: `export interface RouterContext { queryClient: QueryClient }` and `export const Route = createRootRouteWithContext<RouterContext>()({ component })`, whose component renders `<main><Outlet /></main>`.
  - `src/router.tsx`: `createAppRouter(queryClient: QueryClient, history?: RouterHistory)`, which returns `createRouter({ routeTree, context: { queryClient }, history })`, plus the `Register` declaration for `ReturnType<typeof createAppRouter>`. `history` is left undefined in the application, which gives browser history (E3-25); tests pass a memory history.
  - `vite.config.ts`: `export function backendProxy(target: string)` returning `{ '/api/': { target, changeOrigin: false }, '/healthz': { target, changeOrigin: false } }`, and a default export `defineConfig(() => …)` (the full file is in Step 6). Every entry, including those SP5 and SP7 add, is an object with `changeOrigin: false` (E3-37).
  - Frontend tasks `setup` (install only, until Task 3), `lint`, `format`, `format:check` and `types`; root `setup`, `check` and `format` extended with them.

- [ ] **Step 1: Ignore the frontend's output before anything creates it**

Append four lines to `template/.gitignore`: `node_modules/`, `frontend/dist/`, `frontend/coverage/` and `frontend/.tanstack/`. The router generator writes temporary files under `frontend/.tanstack/` (E3-25), and Vitest writes `frontend/coverage/` from Task 3.

- [ ] **Step 2: Write `frontend/package.json` with the toolchain declarations**

Create `template/frontend/package.json` with exactly the keys in the Interfaces block and no dependencies yet. The Node.js version is the newest release of the 26 line that `https://nodejs.org/dist/index.json` marks with an `lts` name; the pnpm version is the current pnpm release, which the implementer installs first and reads back with `pnpm --version`. Both are exact versions, never ranges (FE-02, FE-04). `"onFail": "download"` is what makes pnpm install that Node.js for the project (E3-19).

- [ ] **Step 3: Add the runtime dependencies**

Run: `pnpm --dir template/frontend add react react-dom @tanstack/react-router @tanstack/react-query`

Expected: pnpm writes `template/frontend/pnpm-lock.yaml` and reports `+ node <the declared version>` under `devDependencies`, the runtime it resolved from `devEngines.runtime` (E3-19).

- [ ] **Step 4: Add the development dependencies, with TypeScript side by side**

Run: `pnpm --dir template/frontend add -D typescript@npm:@typescript/typescript6 typescript7@npm:typescript vite @vitejs/plugin-react @tanstack/router-plugin @tanstack/router-cli @types/react @types/react-dom @types/node eslint @eslint/js typescript-eslint eslint-plugin-react-hooks @tanstack/eslint-plugin-query prettier`

Expected: `devDependencies` holds `"typescript": "npm:@typescript/typescript6@^6…"` and `"typescript7": "npm:typescript@^7…"`. TypeScript 6's compatibility package installs only a `tsc6` executable, so `tsc` is TypeScript 7's (E3-20). That is the TypeScript team's side-by-side setup with the TypeScript 7 alias named `typescript7`, as FE-03 requires.

- [ ] **Step 5: Confirm the toolchain**

Run: `pnpm --dir template/frontend exec tsc --version`

Expected: `Version 7.…`.

Run: `pnpm --dir template/frontend exec node --version`

Expected: the version declared in `devEngines.runtime`.

Run: `grep -c "^---" template/frontend/pnpm-lock.yaml`

Expected: `0`. The lockfile is a single YAML document (FE-04, E3-19).

- [ ] **Step 6: Write the TypeScript and Vite configuration**

`tsconfig.json` (project references; `paths` repeated here because shadcn's CLI reads the root file in Task 5):

```json
{
  "files": [],
  "references": [{ "path": "./tsconfig.app.json" }, { "path": "./tsconfig.node.json" }, { "path": "./tsconfig.test.json" }],
  "compilerOptions": { "paths": { "@/*": ["./src/*"] } }
}
```

`tsconfig.app.json` follows create-vite's React template (E3-22), with `strict` and the `@` alias added:

```json
{
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.app.tsbuildinfo",
    "target": "es2023",
    "lib": ["ES2023", "DOM"],
    "module": "esnext",
    "types": ["vite/client"],
    "allowArbitraryExtensions": true,
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "erasableSyntaxOnly": true,
    "noFallthroughCasesInSwitch": true,
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["src"],
  "exclude": ["src/**/*.test.ts", "src/**/*.test.tsx", "src/test"]
}
```

There is no `baseUrl`. FE-15's documented setup is shadcn/ui's Vite guide minus the options that TypeScript 7 (FE-03) and the selected Vite reject (D3-09, E3-20, E3-27): `paths` without `baseUrl`, which TypeScript 7 rejects with TS5102, and `import.meta.dirname` in place of `__dirname` in `vite.config.ts`, which Vite's native config loader does not support (E3-23).

`tsconfig.node.json` is create-vite's node configuration (`module: "nodenext"`, `types: ["node"]`, `lib: ["ES2023"]`, its own `tsBuildInfoFile`) with `"strict": true`, `"allowJs": true` and `"checkJs": true` added, and `"include": ["vite.config.ts", "vitest.config.ts", "playwright.config.ts", "openapi-ts.config.ts", "eslint.config.js"]`. `checkJs` brings `eslint.config.js` under the type check, so `tsc -b` covers all the tooling configuration (FE-21, E3-22). A listed file that does not exist yet is simply not matched.

`tsconfig.test.json`:

```json
{
  "extends": "./tsconfig.app.json",
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.test.tsbuildinfo",
    "types": ["vite/client", "node"]
  },
  "include": ["src", "e2e"],
  "exclude": []
}
```

`vite.config.ts`:

```ts
import path from 'node:path'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The paths FastAPI serves; a feature adds its own path here (D0-06, D0-07).
// changeOrigin: false keeps the browser's Host, which FastAPI uses for redirects and URLs.
export function backendProxy(target: string) {
  return {
    '/api/': { target, changeOrigin: false },
    '/healthz': { target, changeOrigin: false },
  }
}

export default defineConfig(() => {
  // The backend's PORT, from the environment only: the backend alone loads backend/.env, into its own process (D0-08).
  const PORT = process.env.PORT || '8000'
  return {
    plugins: [tanstackRouter({ target: 'react', autoCodeSplitting: true }), react()],
    resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
    server: {
      port: Number(process.env.FRONTEND_PORT || 5173),
      strictPort: true,
      proxy: backendProxy(`http://127.0.0.1:${PORT}`),
    },
  }
})
```

- **Plugin order:** the router plugin comes before React's, as TanStack documents (E3-05).
- **`PORT`:** read from the environment only, like every other reader of the application's configuration. The backend's `get_settings()` is the one place `backend/.env` is read, and it loads that file into the backend's own process (D0-08), so a `PORT` set only in `backend/.env` moves the backend but not this proxy. To run the backend on another port under `task dev`, set `PORT` in the environment, which both processes inherit (E3-34); Task 7's README says so. `||`, as for `FRONTEND_PORT`, treats an empty `PORT` as unset.
- **`import.meta.dirname`:** used instead of shadcn's `__dirname`, which Vite 8 flags as unsupported by its native config loader (E3-23).
- **`strictPort`:** Vite exits instead of moving to another port, so the URL `frontend:dev` prints is always the real one (E3-13).
- **The proxy entries:** Vite turns a string target into `{ target, changeOrigin: true }`, which rewrites `Host` to the backend's address, so a FastAPI redirect such as `/api/owners/` → `/api/owners` would send the browser to the backend's own port instead of Vite's origin. Each entry is therefore an object with `changeOrigin: false`. Vite proxies every path that starts with the key, so the key is `/api/`, the prefix production reserves (D4-03), and an SPA route such as `/apis` stays with Vite (E3-37).
- **`||`:** an empty `FRONTEND_PORT` falls back to 5173 instead of becoming port 0.

- [ ] **Step 7: Write the bootstrap, the root route and the minimal home page**

- `index.html`: create-vite's file (E3-22) without the favicon link, with `<title>SPA Template App</title>`, `<div id="root"></div>` and `<script type="module" src="/src/main.tsx"></script>`.
- `src/project.ts`: exactly `export const projectName = 'SPA Template App'`.
- `src/routes/__root.tsx` and `src/router.tsx`: as the Interfaces block gives them. `createRootRouteWithContext` and `context: { queryClient }` are TanStack Router's documented Query integration (E3-25).
- `src/main.tsx`: creates `const queryClient = new QueryClient()` with Query's defaults, `const router = createAppRouter(queryClient)`, and calls `createRoot(document.getElementById('root')!).render(…)` with `<StrictMode><QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider></StrictMode>`. SP5 passes its options to this `createRoot` call (D3-06).
- `src/routes/index.tsx`: `export const Route = createFileRoute('/')({ component: HomePage })`, where `HomePage` is a function in the same file, not exported, that renders `<h1>{projectName}</h1>`. A route file that exports anything but `Route` defeats code splitting (E3-25). Task 3 adds the API status.

- [ ] **Step 8: Write the lint and format configuration and the scripts**

`eslint.config.js`, following typescript-eslint's typed-linting setup and each plugin's flat config (E3-26):

```js
import js from '@eslint/js'
import pluginQuery from '@tanstack/eslint-plugin-query'
import reactHooks from 'eslint-plugin-react-hooks'
import { defineConfig, globalIgnores } from 'eslint/config'
import tseslint from 'typescript-eslint'

export default defineConfig([
  globalIgnores(['dist', 'coverage', 'test-results', 'src/client', 'src/routeTree.gen.ts']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommendedTypeChecked,
      reactHooks.configs.flat.recommended,
      pluginQuery.configs['flat/recommended'],
    ],
    languageOptions: { parserOptions: { projectService: true } },
  },
])
```

`.prettierignore`, one entry per line: `dist`, `coverage`, `test-results`, `src/client`, `src/routeTree.gen.ts`, `openapi.json`, `pnpm-lock.yaml`, `src/project.ts`, `index.html`. Prettier run from `frontend/` reads only `frontend/.gitignore` and `frontend/.prettierignore`, not the application root's `.gitignore`, so the output directories are listed here too (E3-31). Prettier keeps its default options (D3-12 leaves them to the builder).

Add the five scripts from the Interfaces block to `package.json`.

- [ ] **Step 9: Generate the route tree**

Run: `pnpm --dir template/frontend exec tsr generate`

Expected: `src/routeTree.gen.ts` is written. It begins `/* eslint-disable */` and `// @ts-nocheck`, and registers `/` (E3-25). Node.js may print a warning about `replaceRouteChunk` and a circular dependency; it does not affect the output.

- [ ] **Step 10: Write the frontend Taskfile and wire it into the root**

Create `template/frontend/Taskfile.yml`:

```yaml
version: '3'

tasks:
  setup:
    desc: Install the locked frontend dependencies, including the Node.js that devEngines declares
    cmds:
      - pnpm install --frozen-lockfile

  lint:
    desc: Lint the frontend with ESLint's type-aware, React Hooks and TanStack Query rules
    cmds:
      - pnpm run lint

  format:
    desc: Format the frontend with Prettier
    cmds:
      - pnpm run format

  format:check:
    desc: Verify the frontend's formatting with Prettier
    cmds:
      - pnpm run format:check

  types:
    desc: Generate the route tree, then type-check application, tests and tooling with TypeScript 7
    cmds:
      - pnpm run typecheck
```

In `template/Taskfile.yml`:

- Add `frontend: { taskfile: frontend/Taskfile.yml, dir: frontend }` under `includes`, after `backend`.
- `setup`: append `- task: frontend:setup`, and change its `desc` to `Install backend and frontend dependencies and migrate the local database, without starting servers`.
- `check`: append, in this order, `- task: frontend:lint`, `- task: frontend:format:check` and `- task: frontend:types` (D3-14).
- `format`: append `- task: frontend:format`.

- [ ] **Step 11: Format, then run the checks**

Run: `task --dir template setup`

Expected: SP2's `uv sync --locked` and `alembic upgrade head`, then `pnpm install --frozen-lockfile`; no server starts (CI-09).

Run: `task --dir template format`

Run: `task --dir template check`

Expected: every backend check, then ESLint, `prettier --check` ("All matched files use Prettier code style!") and `tsr generate && tsc -b`, all passing.

Run: `task --dir template --list`

Expected: the SP2 tasks plus `* frontend:format:`, `* frontend:format:check:`, `* frontend:lint:`, `* frontend:setup:` and `* frontend:types:`, each with its description (CI-14).

- [ ] **Step 12: Prove the type check never depends on a stale or missing route tree** (FE-22, FE-63)

Run: `rm template/frontend/src/routeTree.gen.ts`

Run: `pnpm --dir template/frontend run build`

Expected: `tsr generate && tsc -b` runs first and passes, then `vite build` writes `dist/` (FE-62). The tree on disk is now the one the Vite plugin wrote last.

Run: `cp template/frontend/src/routeTree.gen.ts template/frontend/routeTree.plugin.ts`

Run: `pnpm --dir template/frontend exec tsr generate`

Run: `git diff --no-index --exit-code template/frontend/routeTree.plugin.ts template/frontend/src/routeTree.gen.ts`

Expected: no output, exit 0. The Vite plugin and `tsr generate` write the same file (E3-25). Task 8 repeats the deletion against the committed tree.

Run: `rm template/frontend/routeTree.plugin.ts`

- [ ] **Step 13: Prove each static check fails on a seeded violation** (FE-20, FE-21, FE-24)

Create `template/frontend/src/seeded.tsx`:

```tsx
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'

export function Seeded({ flag }: { flag: boolean }) {
  if (flag) useState(0)
  const client = new QueryClient()
  Promise.resolve(1)
  const count: number = 'one'
  return <QueryClientProvider client={client}>{count}</QueryClientProvider>
}
```

Run: `task --dir template frontend:lint`

Expected: FAIL with `react-hooks/rules-of-hooks`, `@tanstack/query/stable-query-client` and `@typescript-eslint/no-floating-promises` errors (E3-26).

Run: `task --dir template frontend:types`

Expected: FAIL with `TS2322` (`Type 'string' is not assignable to type 'number'`).

Run: `pnpm --dir template/frontend run build`

Expected: FAIL at `tsc -b`; `vite build` never runs (FE-63).

Run: `task --dir template frontend:format:check`

Expected: FAIL, listing `src/seeded.tsx` (Prettier's default style has double quotes and semicolons).

Run: `rm template/frontend/src/seeded.tsx`

- [ ] **Step 14: Run the template checks**

Run: `task test`

Expected: all pass, `1 deselected`. The initializer renders the new frontend files and finds no stray sentinel text, and `node_modules/` is not copied.

Run: `task verify`

Expected: `1 passed`. The initialized application, with the 64-character non-ASCII name, runs `pnpm install --frozen-lockfile` and passes ESLint, `prettier --check` (the long name sits only in Prettier-ignored files) and the type check (D0-04, D1-08).

- [ ] **Step 15: Commit**

```bash
git add template/.gitignore template/Taskfile.yml template/frontend
```

```bash
git commit -m "feat(frontend): add the React SPA toolchain, route tree and static checks"
```

---

### Task 2: OpenAPI export, generated client and `check:api`

**Decisions:** D3-04 (Hey API's configuration, plugins, default SDK validation, cleaning, committed output), D3-05 (`app.openapi`, `api:generate`, `check:api`, settings independence), D3-02 (`openapi-ts` runs inside `frontend/`), D0-07 (non-API routes stay out of the schema), D0-09 (root-level tasks), D2-05 (operation IDs are function names; the schema does not depend on settings), D2-12 (`healthz` gives `healthzOptions()`), D0-04 (the generated title carries the substituted display name).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-05 | API | Generated client | Generated artifacts | Generate TypeScript types, SDK functions, TanStack Query keys and query/mutation options, and Zod schemas from FastAPI’s OpenAPI schema using Hey API (`@hey-api/openapi-ts`) and its documented plugins. Commit the exported OpenAPI schema and all generated client artifacts. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-06 | API | Generated client | Application usage | Use the generated client for the React application’s backend API calls. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-09 | API | Generated client | Library composition | Compose the generated SDK, TanStack Query helpers and Zod schemas directly with the documented library APIs. Retain Hey API’s default SDK runtime-validation behaviour. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-11 | API | Generated client | Generation command | Ship `task api:generate`, runnable from the generated repository root. It exports the OpenAPI schema from the current local FastAPI application without requiring a running server, then runs Hey API against that exported file to regenerate all client artifacts, including Query helpers and Zod schemas. Give the task a description visible through `task --list`. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |
| FE-13 | API | Generated client | Freshness verification | The required freshness check regenerates the schema and all client artifacts and fails when committed outputs differ, including added or removed generated files. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |

**Files:**

- Create: `template/backend/app/openapi.py`, `template/backend/tests/test_openapi_export.py`, `template/frontend/openapi-ts.config.ts`, `template/frontend/openapi.json`, `template/frontend/src/client/` (generated)
- Modify: `template/Taskfile.yml`, `template/frontend/package.json`, `template/frontend/pnpm-lock.yaml`

**Interfaces:**

- Consumes: `create_app()` (SP2), the `app` fixture and the autouse `isolated_environment` fixture.
- Produces:
  - `app.openapi.main(argv: Sequence[str] | None = None) -> None`, run as `python -m app.openapi <path>`. The module imports `create_app` from `app.main` and calls it when `main` runs, writing `json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n"` to `<path>` as UTF-8 (E3-18).
  - `openapi-ts.config.ts`: `defineConfig({ input: './openapi.json', output: process.env.API_CLIENT_DIR || 'src/client', plugins: ['@hey-api/client-fetch', '@hey-api/typescript', '@hey-api/sdk', '@tanstack/react-query', 'zod'] })`. `||`, not `??`: Task passes an unset variable as an empty string (E3-33), and an empty `output` must never be the folder that `output.clean` empties (E3-04).
  - The generated modules and their names (E3-24): `@/client` exports the SDK (`healthz`, `createOwner`, `listOwners`) and the types (`OwnerCreate`, `Owner`, `Cat`, `Dog`, `Problem`, `ValidationProblem`, `FieldError`, …); `@/client/@tanstack/react-query.gen` exports `healthzOptions`, `healthzQueryKey`, `listOwnersOptions`, `listOwnersQueryKey` and `createOwnerMutation`; `@/client/zod.gen` exports `zOwnerCreate`, `zProblem`, `zValidationProblem` and the other `z*` schemas; `@/client/client.gen` exports `client`. The client has no `baseUrl`, so every request is origin-relative (FE-64).
  - Root tasks `api:generate` and `check:api`, and the internal `api:schema` (var `SCHEMA`) and `api:client` (var `CLIENT_DIR`).

- [ ] **Step 1: Write the failing backend tests** in `template/backend/tests/test_openapi_export.py`

```python
import json

from fastapi import FastAPI

from app import openapi


def test_export_writes_the_application_schema(app, tmp_path, monkeypatch):
    monkeypatch.setattr(openapi, "create_app", lambda: app)  # the app fixture's explicit settings, so this test never reaches get_settings()
    target = tmp_path / "openapi.json"
    openapi.main([str(target)])
    text = target.read_text(encoding="utf-8")
    assert json.loads(text) == app.openapi()
    assert text.startswith('{\n  "openapi": ') and text.endswith("}\n")


def test_export_keeps_non_ascii_characters(tmp_path, monkeypatch):
    monkeypatch.setattr(openapi, "create_app", lambda: FastAPI(title="Ærøskøbing Café 漢字"))
    target = tmp_path / "openapi.json"
    openapi.main([str(target)])
    assert '"title": "Ærøskøbing Café 漢字"' in target.read_text(encoding="utf-8")
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/test_openapi_export.py -v`

Expected: FAIL with `ImportError: cannot import name 'openapi' from 'app'`.

- [ ] **Step 3: Implement `main` in `template/backend/app/openapi.py`**

`(path,) = sys.argv[1:] if argv is None else argv`, then write the file as the Interfaces block says, guarded by `if __name__ == "__main__": main()`. Look `create_app` up as a module global at call time (`from app.main import create_app` at the top), which is what lets both tests substitute it. `ensure_ascii=False` keeps a non-ASCII project name byte-identical to the substituted committed file, which `check:api` compares in every initialized application (E3-18).

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/test_openapi_export.py -v`

Expected: both pass.

- [ ] **Step 5: Add Hey API and Zod, and write the configuration**

Run: `pnpm --dir template/frontend add zod`

Run: `pnpm --dir template/frontend add -D @hey-api/openapi-ts`

Create `template/frontend/openapi-ts.config.ts` as the Interfaces block gives it. SDK validation stays at its default, off, so the SDK sends what it is given and FastAPI stays the validator of record (FE-09, FE-17, E3-03).

- [ ] **Step 6: Add the tasks**

In `template/Taskfile.yml`:

```yaml
  api:generate:
    desc: Export the OpenAPI schema from the backend without a server, then regenerate the frontend API client from it
    cmds:
      - task: api:schema
        vars: { SCHEMA: ../frontend/openapi.json }
      - task: api:client

  check:api:
    desc: Fail if the committed OpenAPI schema or generated client differs from a fresh export, including added or removed files
    vars:
      FRESH:
        sh: mktemp -d
    cmds:
      - defer: rm -rf '{{.FRESH}}'
      - task: api:schema
        vars: { SCHEMA: '{{.FRESH}}/openapi.json' }
      - task: api:client
        vars: { CLIENT_DIR: '{{.FRESH}}/client' }
      - git diff --no-index --exit-code frontend/openapi.json '{{.FRESH}}/openapi.json'
      - git diff --no-index --exit-code frontend/src/client '{{.FRESH}}/client'

  api:schema:
    internal: true
    dir: backend
    cmds:
      - uv run python -m app.openapi '{{.SCHEMA}}'

  api:client:
    internal: true
    dir: frontend
    env:
      API_CLIENT_DIR: '{{.CLIENT_DIR}}'
    cmds:
      - pnpm exec openapi-ts
```

- **Why `check:api` generates the fresh client from the committed `openapi.json`:** if that file is fresh it equals the new export, and if it is stale the first `git diff` already fails. Either way the check fails exactly when a committed output differs (FE-13).
- **What `git diff --no-index` catches:** it compares two filesystem paths, reports added, removed and changed files, and exits 1 on any difference (E3-17). Generating outside `frontend/` writes byte-identical files (E3-24), and `output.clean` keeps the fresh directory free of stale files (E3-04).

Append `- task: check:api` to the root `check`, after `- task: frontend:types`.

- [ ] **Step 7: Generate the schema and client**

Run: `task --dir template api:generate`

Expected: `openapi.json` is written, with operations `healthz`, `create_owner` and `list_owners` and the `Problem`, `ValidationProblem` and `FieldError` components (D2-05), then Hey API reports `src/client · 6 files` (E3-24).

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, `check:api` included, with no diff output.

Run: `task --dir template --list`

Expected: `* api:generate:` and `* check:api:` with their descriptions; the internal helpers are not listed (CI-14, FE-11).

- [ ] **Step 8: Prove the freshness check fails on each kind of drift** (FE-13)

Run: `rm template/frontend/src/client/sdk.gen.ts`

Run: `task --dir template check:api`

Expected: FAIL, the diff showing `sdk.gen.ts` as added on the fresh side.

Run: `task --dir template api:generate`

Run: `cp template/frontend/src/client/index.ts template/frontend/src/client/stale.gen.ts`

Run: `task --dir template check:api`

Expected: FAIL, the diff showing `stale.gen.ts` as deleted on the fresh side.

Run: `rm template/frontend/src/client/stale.gen.ts`

In `template/backend/app/health.py`, give `healthz` the docstring `"""Report that the application can answer requests."""`; FastAPI takes a path operation's description from its docstring (E3-24).

Run: `task --dir template check:api`

Expected: FAIL, the diff showing the new `"description"` in `openapi.json`.

Run: `git restore template/backend/app/health.py`

Run: `task --dir template check:api`

Expected: PASS. Record the four outcomes for the handoff.

- [ ] **Step 9: Run the template checks**

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`. In the initialized application `check:api` regenerates the schema with the substituted, non-ASCII title and finds it byte-identical to the substituted committed file (D0-04).

- [ ] **Step 10: Commit**

```bash
git add template/Taskfile.yml template/backend/app/openapi.py template/backend/tests/test_openapi_export.py template/frontend/package.json template/frontend/pnpm-lock.yaml template/frontend/openapi-ts.config.ts template/frontend/openapi.json template/frontend/src/client
```

```bash
git commit -m "feat(frontend): generate the typed API client from the backend's OpenAPI schema"
```

---

### Task 3: Vitest projects, the contract backend, the home page and the server-error helper

**Decisions:** D3-10 (the `unit` and `browser` projects, the browser project's own proxy and `globalSetup`, `API_BASE_URL`, headless Chromium), D3-08 (the home page's status and exact copy), D3-09 (the server-error helper, the first pure module of the `unit` project), D3-12 (coverage), D3-14 (`setup` installs Chromium; `check` runs `frontend:test`), D3-02 (the `test` script), D0-07 (`/healthz` and `/api` reach the backend through a proxy), D0-11 (test placement), D2-03 (the launcher starts the contract backend), D2-04 (the `errors` extension the helper reads), D2-10 (`alembic upgrade head` prepares its database).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-06 | API | Generated client | Application usage | Use the generated client for the React application’s backend API calls. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-10 | API | Generated client | Integration verification | Verify Query integration through the existing health-page call and generated Zod validation through the nested-form contract fixture, while retaining its separate check of FastAPI’s field-validation response. Add a focused test fixture covering a mutation and application-specific cache invalidation using generated query keys. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-25 | Testing | Coverage | Measurement command | Provide informational line and branch coverage for frontend application code using Vitest and `@vitest/coverage-v8`. From the frontend directory, run `pnpm exec vitest run --coverage`. | [Vitest coverage](https://vitest.dev/guide/coverage.html) |
| FE-26 | Testing | Coverage | Generated exclusions | Exclude the generated API client and route tree. | [Vitest coverage](https://vitest.dev/guide/coverage.html) |
| FE-27 | Testing | Vitest | Test projects | Use Vitest test projects for frontend unit tests in the Node environment and React component tests in Browser Mode with `@vitest/browser-playwright` and `vitest-browser-react`. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-28 | Testing | Vitest | Component conventions and example | Follow Vitest’s documented React setup, rendering, browser interactions and retrying DOM assertions. Ship the configuration and a representative component test exercising user-visible behaviour. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-29 | Testing | Vitest | Local and CI execution | Include the required browser installation and headless execution in documented local setup and CI, and run both test projects through the agreed project checks and coverage command. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-31 | UI | Home page | Project identity | At `/`, show the generated project’s name immediately. |  |
| FE-32 | UI | Home page | API request | Call FastAPI’s `GET /healthz` through TanStack Query using the generated query options and TypeScript client. |  |
| FE-33 | UI | Home page | Connectivity feedback | Show “Connecting to API…” while waiting, “API connected” after success and “Couldn’t reach the API” on failure. This status describes browser-to-API connectivity only. |  |

**Files:**

- Create: `template/frontend/vitest.config.ts`, `template/frontend/src/test/backend.ts`, `template/frontend/src/test/render.tsx`, `template/frontend/src/home.test.tsx`, `template/frontend/src/lib/problem-errors.ts`, `template/frontend/src/lib/problem-errors.test.ts`
- Modify: `template/frontend/src/routes/index.tsx`, `template/frontend/package.json`, `template/frontend/pnpm-lock.yaml`, `template/frontend/Taskfile.yml`, `template/Taskfile.yml`, `template/.gitignore`

**Interfaces:**

- Consumes: `backendProxy` and the default export of `vite.config.ts` (Task 1); the generated `healthzOptions`, `client`, `zProblem` and `zValidationProblem` (Task 2); SP2's `python -m app.launcher`, `alembic upgrade head` and the core settings `HOST`, `PORT` and `DATABASE_PATH`.
- Produces:
  - `vitest.config.ts`: projects `unit` (`environment: 'node'`, `include: ['src/**/*.test.ts']`) and `browser` (`include: ['src/**/*.test.tsx']`, Chromium, headless, `server.proxy: backendProxy(apiBaseUrl)`, `provide: { apiBaseUrl }`, `globalSetup: ['src/test/backend.ts']`). `apiBaseUrl` is `process.env.API_BASE_URL`, or `http://127.0.0.1:<free port>` when that is unset. SP4 runs `pnpm exec vitest run --project browser contract` with `API_BASE_URL` set, and SP5 appends its receiver to `globalSetup`.
  - The `ProvidedContext` augmentation `apiBaseUrl: string`, in `src/test/backend.ts`.
  - `src/test/render.tsx`: `testQueryClient(): QueryClient` (retries off, as TanStack Query's testing guide says, E3-29) and `renderWithQuery(ui: ReactNode, queryClient = testQueryClient()): Promise<RenderResult>`.
  - `src/lib/problem-errors.ts`: `GENERIC_ERROR = 'The request could not be completed. Try again.'`, `type FormErrors = { form?: string; fields: Record<string, { message: string }> }`, `pointerToFieldName(pointer: string): string` and `formErrorsFromProblem(error: unknown): FormErrors`. `FormErrors` is the shape TanStack Form accepts from `onSubmitAsync`, with each field error as `{ message }`, the shape shadcn's `FieldError` renders (E3-27, E3-30).
  - The `test` script, `frontend:test`, and `frontend:setup`'s Chromium install.

- [ ] **Step 1: Add the test dependencies and ignore their output**

Run: `pnpm --dir template/frontend add -D vitest @vitest/browser-playwright vitest-browser-react @vitest/coverage-v8 @playwright/test`

`@playwright/test` provides the `playwright` command and package that the Vitest provider drives (E3-32). Append `frontend/.vitest/` to `template/.gitignore`: Vitest writes failure screenshots there (E3-28).

- [ ] **Step 2: Install Chromium in `frontend:setup`**

Append `- pnpm exec playwright install chromium` to `frontend:setup`'s `cmds`, and change its `desc` to `Install the locked frontend dependencies (with the Node.js devEngines declares) and the Chromium build the browser tests use`. The command installs Chromium and the headless shell Browser Mode uses (E3-14, E3-32).

Run: `task --dir template frontend:setup`

- [ ] **Step 3: Write `vitest.config.ts`**

```ts
import { createServer } from 'node:net'
import { playwright } from '@vitest/browser-playwright'
import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig, { backendProxy } from './vite.config.ts'

function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer()
    server.once('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address() as { port: number }
      server.close(() => resolve(port))
    })
  })
}

// API_BASE_URL targets a running instance (SP4's packaged contract run); otherwise src/test/backend.ts starts one here.
const apiBaseUrl = process.env.API_BASE_URL ?? `http://127.0.0.1:${await freePort()}`

export default defineConfig((configEnv) =>
  mergeConfig(
    viteConfig(configEnv),
    defineConfig({
      test: {
        coverage: {
          provider: 'v8',
          include: ['src/**'],
          exclude: ['src/client/**', 'src/routeTree.gen.ts', 'src/test/**', 'src/**/*.test.{ts,tsx}'],
        },
        projects: [
          { test: { name: 'unit', environment: 'node', include: ['src/**/*.test.ts'] } },
          {
            server: { proxy: backendProxy(apiBaseUrl) },
            test: {
              name: 'browser',
              include: ['src/**/*.test.tsx'],
              provide: { apiBaseUrl },
              globalSetup: ['src/test/backend.ts'],
              browser: { enabled: true, headless: true, provider: playwright(), instances: [{ browser: 'chromium' }] },
            },
          },
        ],
      },
    }),
  ),
)
```

- **Merging:** the function form of `mergeConfig` with `viteConfig(configEnv)` is Vitest's documented pattern for a function-shaped Vite configuration (E3-28). The import names the `.ts` extension, which `module: "nodenext"` requires (E3-23).
- **Projects:** inherit the root's plugins and alias (`extends` is the default since Vitest 5); coverage belongs to the root, and `globalSetup` is per project (E3-28).
- **`headless: true`:** set explicitly because Vitest's default follows `process.env.CI` (E3-14).
- **The free port:** binding port 0 and closing it leaves a small race before the backend binds; it is the selection D3-10 leaves to the builder, and the backend's startup fails loudly if the port is taken.

- [ ] **Step 4: Write the contract backend** in `src/test/backend.ts`

`export default async function setup(project: TestProject)` (`TestProject` from `vitest/node`), plus `declare module 'vitest' { export interface ProvidedContext { apiBaseUrl: string } }`.

1. If `process.env.API_BASE_URL` is set, return without starting anything.
2. `const url = project.getProvidedContext().apiBaseUrl` (E3-28).
3. Make a temporary directory with `mkdtempSync`, and build `env = { ...process.env, HOST: '127.0.0.1', PORT: new URL(url).port, DATABASE_PATH: <tmp>/app.db, PYTHON_DOTENV_DISABLED: '1' }`. `PYTHON_DOTENV_DISABLED` keeps `get_settings()` from loading a developer's `backend/.env` (E2-29), and the three explicit values override any the shell exported, so the backend serves `url` from the temporary database.
4. In `path.resolve(import.meta.dirname, '../../../backend')`, run `uv run alembic upgrade head` with `spawnSync`, `env` and `stdio: 'inherit'`, and throw if its status is not 0.
5. `spawn('uv', ['run', 'python', '-m', 'app.launcher'], { cwd: <backend>, env, stdio: 'inherit' })`.
6. Poll `fetch(`${url}/healthz`)` every 200 ms for up to 60 s; throw with the exit code if the process exits first, and throw on the deadline.
7. Return a teardown that sends `SIGINT`, waits for `exit` (at once if `exitCode` is already set), and removes the temporary directory.

- [ ] **Step 5: Write the failing tests**

`src/test/render.tsx` holds the two helpers from the Interfaces block. `src/lib/problem-errors.test.ts`:

```ts
import { describe, expect, test } from 'vitest'
import { formErrorsFromProblem, GENERIC_ERROR, pointerToFieldName } from './problem-errors'

const validation = (errors: unknown[]) => ({ type: 'about:blank', title: 'Unprocessable Content', status: 422, detail: 'Request validation failed.', errors })

describe('pointerToFieldName', () => {
  test.each([
    ['#/pets/0/lives', 'pets[0].lives'],
    ['#/name', 'name'],
    ['#/labels/a~1b~0c', 'labels.a/b~c'],
    ['#', ''],
  ])('%s becomes %s', (pointer, name) => expect(pointerToFieldName(pointer)).toBe(name))
})

describe('formErrorsFromProblem', () => {
  test('body errors land on their fields', () => {
    const problem = validation([{ detail: 'Input should be less than or equal to 9', pointer: '#/pets/0/lives', location: 'body' }])
    expect(formErrorsFromProblem(problem)).toEqual({ fields: { 'pets[0].lives': { message: 'Input should be less than or equal to 9' } } })
  })

  test('errors that name no form field become the form error', () => {
    const problem = validation([
      { detail: 'JSON decode error', pointer: '#', location: 'body' },
      { detail: 'Field required', pointer: '#/q', location: 'query' },
    ])
    expect(formErrorsFromProblem(problem)).toEqual({ form: 'JSON decode error Field required', fields: {} })
  })

  test('another problem shows its detail', () => {
    const problem = { type: 'about:blank', title: 'Conflict', status: 409, detail: 'An owner with this name already exists.' }
    expect(formErrorsFromProblem(problem)).toEqual({ form: 'An owner with this name already exists.', fields: {} })
  })

  test.each([
    [new TypeError('Failed to fetch')],
    [{ type: 'about:blank', title: 'Internal Server Error', status: 500 }],
    ['<html>Bad Gateway</html>'],
  ])('anything else is a generic form error', (error) => {
    expect(formErrorsFromProblem(error)).toEqual({ form: GENERIC_ERROR, fields: {} })
  })
})
```

`src/home.test.tsx` drives the real route tree in a memory history. The generated client's `fetch` option holds the request back or fails it; `setConfig` merges, so the reset passes `fetch: undefined` (E3-24):

```tsx
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { afterEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { client } from '@/client/client.gen'
import { projectName } from '@/project'
import { createAppRouter } from '@/router'
import { renderWithQuery, testQueryClient } from '@/test/render'

afterEach(() => {
  client.setConfig({ fetch: undefined })
})

async function openHome() {
  const queryClient = testQueryClient()
  const router = createAppRouter(queryClient, createMemoryHistory({ initialEntries: ['/'] }))
  await renderWithQuery(<RouterProvider router={router} />, queryClient)
}

test('shows the name and Connecting while /healthz is pending', async () => {
  client.setConfig({ fetch: () => new Promise<Response>(() => {}) })
  await openHome()
  await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent(projectName)
  await expect.element(page.getByRole('status')).toHaveTextContent('Connecting to API…')
})

test('shows API connected once /healthz answers', async () => {
  await openHome()
  await expect.element(page.getByRole('status')).toHaveTextContent('API connected')
})

test('shows the failure when the API cannot be reached', async () => {
  client.setConfig({ fetch: () => Promise.reject(new TypeError('Failed to fetch')) })
  await openHome()
  await expect.element(page.getByRole('status')).toHaveTextContent('Couldn’t reach the API')
})
```

Add `"test": "vitest run --coverage"` to `package.json`'s scripts.

- [ ] **Step 6: Run them to see them fail**

Run: `pnpm --dir template/frontend run test`

Expected: FAIL. The `unit` project cannot resolve `./problem-errors`. In the `browser` project the contract backend starts (Uvicorn's startup lines appear), and each home test fails at its `role="status"` assertion, because the home page has no status yet.

- [ ] **Step 7: Implement the helper and the home page's status**

`src/lib/problem-errors.ts`:

- `pointerToFieldName`: drop the leading `#` and `/`, split on `/`, decode each token (`~1` to `/`, then `~0` to `~`, RFC 6901's order), and join: a token of digits becomes `[n]`, any other token is appended with `.` after the first. `#` gives `''`.
- `formErrorsFromProblem`: if `zValidationProblem.safeParse(error)` succeeds, each entry whose `location` is `body` and whose pointer gives a non-empty name becomes `fields[name] = { message: detail }`; the other entries' details, joined with a space, become `form`, which is omitted when there are none. Otherwise, if `zProblem.safeParse(error)` succeeds and has a `detail`, return `{ form: detail, fields: {} }`; for anything else return `{ form: GENERIC_ERROR, fields: {} }`. Parsing with the generated Zod schemas checks the shape of what the server sent before trusting it.

`src/routes/index.tsx`: `HomePage` reads `const { status } = useQuery(healthzOptions())` with Query's defaults (FE-32, D3-08), and renders `<h1>{projectName}</h1>` and `<p role="status">{STATUS[status]}</p>`, where `STATUS = { pending: 'Connecting to API…', success: 'API connected', error: 'Couldn’t reach the API' } as const`. The `…` is U+2026 and the `’` is U+2019 (FE-33). The route has no loader, so the name renders on first paint without waiting for the request (FE-31).

- [ ] **Step 8: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run --coverage`

Expected: `Test Files  2 passed`, one file in each project, then `Coverage report from v8` with `% Branch` and `% Lines` columns. Neither `src/client` nor `routeTree.gen.ts` appears in it (FE-25, FE-26). This is the exact command FE-25 names, and it is what `pnpm run test` runs.

- [ ] **Step 9: Wire `frontend:test` into the checks**

Add to `template/frontend/Taskfile.yml`:

```yaml
  test:
    desc: Run the unit and browser test projects with coverage (the browser project starts its own backend)
    cmds:
      - pnpm run test
```

Insert `- task: frontend:test` into the root `check`, after `- task: frontend:types` and before `- task: check:api` (D3-14).

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

- [ ] **Step 10: Run the template checks**

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`. The initialized application's `task setup` installs Chromium, and its `task check` runs both Vitest projects against a backend started from that application (FE-29).

- [ ] **Step 11: Commit**

```bash
git add template/.gitignore template/Taskfile.yml template/frontend/Taskfile.yml template/frontend/package.json template/frontend/pnpm-lock.yaml template/frontend/vitest.config.ts template/frontend/src/test template/frontend/src/lib/problem-errors.ts template/frontend/src/lib/problem-errors.test.ts template/frontend/src/home.test.tsx template/frontend/src/routes/index.tsx
```

```bash
git commit -m "feat(frontend): add unit and browser test projects and the home page's API status"
```

---

### Task 4: Router-wide feedback and recovery

**Decisions:** D3-07 (the three defaults, default pending timings, Query's error reset, semantic elements and `role="status"`), D3-06 (`router.tsx` is where the defaults are set), D0-06 (`router.tsx` is an integration point SP5 and SP7 extend).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-14 | Data | Server state |  | Use TanStack Query to manage shared server data in React, consuming Hey API’s generated query keys and query/mutation options. Where navigation benefits from preloading, have TanStack Router loaders preload the same generated query options, with any application-specific options composed alongside them, that components consume. | [Query options](https://tanstack.com/query/latest/docs/framework/react/guides/query-options) · [Router integration](https://tanstack.com/router/latest/docs/guide/external-data-loading) |
| FE-35 | Routing | TanStack Router | Application integration | Integrate the shared navigation feedback, recovery and authenticated-navigation requirements below. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |
| FE-36 | Routing | Navigation | Shared feedback | Configure shared pending, error and not-found components through TanStack Router’s documented APIs. Provide a simple loading indication, a safe error message with recovery, and a not-found message with a home link. Retain the router’s default pending timings. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-37 | Routing | Navigation | Query recovery | Coordinate route recovery with TanStack Query’s documented error-reset behaviour where applicable. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-38 | Routing | Navigation | Accessibility | Use semantic buttons and links and accessible status announcements. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-40 | Routing | Navigation | Verification | Test loading feedback, unknown routes and successful recovery after a transient failure. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |

**Files:**

- Create: `template/frontend/src/components/route-feedback.tsx`, `template/frontend/src/router.test.tsx`
- Modify: `template/frontend/src/router.tsx`

**Interfaces:**

- Consumes: `createAppRouter`, `RouterContext` (Task 1); `testQueryClient`, `renderWithQuery` (Task 3).
- Produces:
  - `src/components/route-feedback.tsx`: `RoutePending()`, which renders `<p role="status">Loading…</p>`; `RouteError()`, which renders `<div><p role="status">Something went wrong.</p><button type="button">Try again</button></div>` with no error details (the status is the message alone, so it announces only the message, E3-28); `RouteNotFound()`, which renders `<h1>Page not found</h1>` and `<Link to="/">Go to the home page</Link>`.
  - `src/router.tsx`: `export const routerDefaults = { defaultPendingComponent: RoutePending, defaultErrorComponent: RouteError, defaultNotFoundComponent: RouteNotFound }`, spread into `createAppRouter`'s `createRouter` call. `defaultPendingMs` and `defaultPendingMinMs` are not set, so 1000 and 500 apply (E3-08). SP5's error reporting hooks into `createRoot` in `main.tsx` and needs nothing here.

- [ ] **Step 1: Write the failing tests** in `src/router.test.tsx`

The tests build a code-based route tree with the application's own defaults, so the components and timings under test are the ones `createAppRouter` uses. The flaky route preloads its query in the loader and reads the same options in the component, the pattern FE-14 asks for:

```tsx
import { useSuspenseQuery } from '@tanstack/react-query'
import { createMemoryHistory, createRootRouteWithContext, createRoute, createRouter, Outlet, RouterProvider } from '@tanstack/react-router'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { routerDefaults } from '@/router'
import type { RouterContext } from '@/routes/__root'
import { renderWithQuery, testQueryClient } from '@/test/render'

let failuresLeft = 0
const flakyQuery = {
  queryKey: ['flaky'],
  queryFn: () => (failuresLeft-- > 0 ? Promise.reject(new Error('transient')) : Promise.resolve('Recovered')),
}

const root = createRootRouteWithContext<RouterContext>()({ component: Outlet })
const home = createRoute({ getParentRoute: () => root, path: '/', component: () => <p>Home</p> })
const slow = createRoute({
  getParentRoute: () => root,
  path: '/slow',
  loader: () => new Promise((resolve) => setTimeout(resolve, 1500)),
  component: () => <p>Slow page</p>,
})
const flaky = createRoute({
  getParentRoute: () => root,
  path: '/flaky',
  loader: ({ context }) => context.queryClient.ensureQueryData(flakyQuery),
  component: function Flaky() {
    return <p>{useSuspenseQuery(flakyQuery).data}</p>
  },
})

async function open(path: string) {
  const queryClient = testQueryClient()
  const history = createMemoryHistory({ initialEntries: [path] })
  const router = createRouter({ routeTree: root.addChildren([home, slow, flaky]), context: { queryClient }, history, ...routerDefaults })
  await renderWithQuery(<RouterProvider router={router} />, queryClient)
}

test('a slow navigation shows the loading status after the default delay', async () => {
  await open('/slow')
  await expect.element(page.getByRole('status'), { timeout: 2000 }).toHaveTextContent('Loading…')
  await expect.element(page.getByText('Slow page'), { timeout: 3000 }).toBeVisible()
})

test('an unknown route shows not found with a link home', async () => {
  await open('/does-not-exist')
  await expect.element(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await page.getByRole('link', { name: 'Go to the home page' }).click()
  await expect.element(page.getByText('Home')).toBeVisible()
})

test('Try again recovers after a transient failure', async () => {
  failuresLeft = 1
  await open('/flaky')
  await expect.element(page.getByRole('status')).toHaveTextContent('Something went wrong.')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect.element(page.getByText('Recovered')).toBeVisible()
})
```

- [ ] **Step 2: Run them to see them fail**

Run: `pnpm --dir template/frontend exec vitest run --project browser src/router.test.tsx`

Expected: FAIL: the file does not load, because `@/router` does not provide an export named `routerDefaults`.

- [ ] **Step 3: Implement the components and `routerDefaults`**

`RouteError` follows TanStack's documented Query recovery (E3-09): it calls `useQueryErrorResetBoundary().reset()` in a `useEffect` when it mounts, and the button's `onClick` is `() => void router.invalidate()`, with `router` from `useRouter()`. The message never includes `error`, so no internal detail reaches the page (FE-36).

- [ ] **Step 4: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run --project browser src/router.test.tsx`

Expected: three passed (FE-40).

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
git add template/frontend/src/components/route-feedback.tsx template/frontend/src/router.tsx template/frontend/src/router.test.tsx
```

```bash
git commit -m "feat(frontend): add shared loading, error recovery and not-found feedback to the router"
```

---

### Task 5: shadcn/ui, forms and the contract tests

**Decisions:** D3-09 (shadcn/ui setup and components, TanStack Form with shadcn's field integration, generated Zod validators, server errors on fields), D3-10 (the three contract tests and their test-only fixtures), D3-04 (SDK validation stays off, so FastAPI validates what the form sends), D3-16 (shadcn/ui's notice), D3-13 (Tailwind CSS's Vite plugin), D2-04 (the `errors` extension and its pointer), D0-14 (the `owners` example's nested body).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-07 | API | Generated client | Success contract test | In a contract test, call FastAPI through the generated client and check a typed success response. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-08 | API | Generated client | Nested validation contract test | In the nested validation contract test, submit invalid nested input and verify that the form displays FastAPI’s validation message on the input that failed. For example, if a Pydantic error location is `["body", "pets", 0, "cat", "lives"]` and `cat` identifies a union branch, the error belongs to `pets[0].lives`. This is a test fixture. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-09 | API | Generated client | Library composition | Compose the generated SDK, TanStack Query helpers and Zod schemas directly with the documented library APIs. Retain Hey API’s default SDK runtime-validation behaviour. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-10 | API | Generated client | Integration verification | Verify Query integration through the existing health-page call and generated Zod validation through the nested-form contract fixture, while retaining its separate check of FastAPI’s field-validation response. Add a focused test fixture covering a mutation and application-specific cache invalidation using generated query keys. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-15 | UI | Components |  | Use shadcn/ui with its documented Tailwind CSS and Vite setup. Add components as needed and follow the documented TanStack Form integration for form controls and validation feedback. | [Vite setup](https://ui.shadcn.com/docs/installation/vite) · [TanStack Form integration](https://ui.shadcn.com/docs/forms/tanstack-form) |
| FE-16 | Validation | Browser input | Schema composition | Use Zod as the default runtime validator for browser input, including form values and URL search parameters. Reuse generated Zod schemas where they match the input contract, composing form-specific rules and transformations locally through the documented TanStack Form integration. | [Zod](https://zod.dev/) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [TanStack Router search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params) |
| FE-17 | Validation | Browser input | Server authority | FastAPI remains authoritative for request validation. | [Zod](https://zod.dev/) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [TanStack Router search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params) |
| FE-30 | UI | Forms |  | Use TanStack Form for nontrivial React forms. | [React form composition](https://tanstack.com/form/latest/docs/framework/react/guides/form-composition) · [Form and field validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) |

**Files:**

- Create: `template/frontend/src/index.css`, `template/frontend/components.json`, `template/frontend/src/lib/utils.ts`, `template/frontend/src/components/ui/{button,field,input,label,separator}.tsx`, `template/frontend/src/test/pets-form.tsx`, `template/frontend/src/owners.contract.test.tsx`
- Modify: `template/frontend/vite.config.ts`, `template/frontend/src/main.tsx`, `template/frontend/package.json`, `template/frontend/pnpm-lock.yaml`, `template/THIRD-PARTY-NOTICES`

**Interfaces:**

- Consumes: `createOwner`, `listOwners`, `OwnerCreate`, `createOwnerMutation`, `listOwnersOptions`, `listOwnersQueryKey` and `zOwnerCreate` (Task 2); `formErrorsFromProblem` and `renderWithQuery` (Task 3); SP2's `POST /api/owners` (201, 409, 422 with `#/pets/0/lives`) and `GET /api/owners` (D0-14).
- Produces:
  - shadcn/ui on Base UI with the Nova preset, configured by `components.json` (aliases `@/components`, `@/components/ui`, `@/lib`, `@/lib/utils`, `@/hooks`), and the components `Button`, `Field`, `FieldLabel`, `FieldError`, `Input`, `Label` and `Separator`.
  - `src/test/pets-form.tsx`: `PetsForm({ clientValidation, name }: { clientValidation: boolean; name: string })`, a test-only fixture (FE-08).
  - The pattern every application form follows (written into `AGENTS.md.tmpl` in Task 7): `useForm` with `validators.onSubmit` set to a generated `z*` schema, composed locally when the form needs more, and `validators.onSubmitAsync` calling `mutateAsync` on the generated mutation and returning `formErrorsFromProblem(error)` when it throws.

- [ ] **Step 1: Set up Tailwind CSS as shadcn's Vite guide documents**

Run: `pnpm --dir template/frontend add -D tailwindcss @tailwindcss/vite`

Create `src/index.css` with the single line `@import "tailwindcss";`, import it from `src/main.tsx` (`import './index.css'`), and add `tailwindcss()` (from `@tailwindcss/vite`) after `react()` in `vite.config.ts`'s `plugins`. `@types/node`, the `@` alias in `resolve.alias` and `paths` came in Task 1 (E3-27).

- [ ] **Step 2: Initialize shadcn/ui**

Run: `pnpm --dir template/frontend dlx shadcn@latest init --base base --preset nova --no-monorepo`

Expected: "Found Vite.", "Found v4.", "✔ Validating import alias.", then `components.json` and `src/lib/utils.ts` written and `src/index.css` extended. The dependencies `@base-ui/react`, `cn`, `class-variance-authority`, `lucide-react`, `tw-animate-css`, `@fontsource-variable/geist` and `shadcn` are added (E3-27). Base UI is the component library the CLI marks "(Recommended)", and Nova is the first preset it offers (IC-03).

- [ ] **Step 3: Add the components the form uses**

Run: `pnpm --dir template/frontend dlx shadcn@latest add field input button`

Expected: `src/components/ui/` gains `button.tsx`, `field.tsx`, `input.tsx`, `label.tsx` and `separator.tsx` (E3-27).

Run: `task --dir template frontend:format`

shadcn writes its own quote and semicolon style; Prettier normalizes the copied source, which is the project's own from now on.

- [ ] **Step 4: Add TanStack Form**

Run: `pnpm --dir template/frontend add @tanstack/react-form`

- [ ] **Step 5: Write the failing contract tests** in `src/owners.contract.test.tsx`

```tsx
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { createOwner, listOwners } from '@/client'
import { createOwnerMutation, listOwnersOptions, listOwnersQueryKey } from '@/client/@tanstack/react-query.gen'
import { PetsForm } from '@/test/pets-form'
import { renderWithQuery } from '@/test/render'

const unique = (prefix: string) => `${prefix} ${crypto.randomUUID()}`

async function ownerNames() {
  const { data } = await listOwners({ throwOnError: true })
  return data.map((owner) => owner.name)
}

test('createOwner then listOwners return a typed owner', async () => {
  const name = unique('Ada')
  const created = await createOwner({ body: { name, pets: [{ kind: 'cat', name: 'Tom', lives: 9 }] }, throwOnError: true })
  expect(created.response.status).toBe(201)
  expect(created.data.name).toBe(name)
  const { data } = await listOwners({ throwOnError: true })
  expect(data.find((owner) => owner.id === created.data.id)?.pets).toEqual([{ kind: 'cat', name: 'Tom', lives: 9 }])
})

test('the generated zOwnerCreate rejects lives 10 before the request', async () => {
  const name = unique('Zed')
  await renderWithQuery(<PetsForm clientValidation name={name} />)
  await page.getByLabelText('Lives').fill('10')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect.element(page.getByRole('alert')).toBeVisible()
  await expect.element(page.getByRole('alert')).not.toHaveTextContent('Input should be less than or equal to 9')
  expect(await ownerNames()).not.toContain(name)
})

test('FastAPI’s message lands on pets[0].lives', async () => {
  await renderWithQuery(<PetsForm clientValidation={false} name={unique('Kai')} />)
  await page.getByLabelText('Lives').fill('10')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect.element(page.getByRole('alert')).toHaveTextContent('Input should be less than or equal to 9')
  await expect.element(page.getByLabelText('Lives')).toHaveAttribute('aria-invalid', 'true')
})

function OwnersWithCreate({ name }: { name: string }) {
  const queryClient = useQueryClient()
  const owners = useQuery(listOwnersOptions())
  const create = useMutation({
    ...createOwnerMutation(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: listOwnersQueryKey() }),
  })
  return (
    <>
      <ul aria-label="Owners">
        {owners.data?.map((owner) => (
          <li key={owner.id}>{owner.name}</li>
        ))}
      </ul>
      <button type="button" onClick={() => create.mutate({ body: { name, pets: [] } })}>
        Add owner
      </button>
    </>
  )
}

test('a mutation invalidates the generated list query key', async () => {
  const name = unique('Lin')
  await renderWithQuery(<OwnersWithCreate name={name} />)
  await expect.element(page.getByRole('list', { name: 'Owners' })).toBeInTheDocument()
  await expect.element(page.getByText(name)).not.toBeInTheDocument()
  await page.getByRole('button', { name: 'Add owner' }).click()
  await expect.element(page.getByText(name)).toBeVisible()
})
```

The names are unique because the contract backend's database lives for the whole run and owner names are unique (D0-14). `OwnersWithCreate` is the test-only mutation fixture (FE-10).

- [ ] **Step 6: Run them to see them fail**

Run: `pnpm --dir template/frontend exec vitest run --project browser contract`

Expected: FAIL: `@/test/pets-form` cannot be resolved. (`contract` selects only `*.contract.test.tsx`, as SP4's packaged run does.)

- [ ] **Step 7: Implement `PetsForm`** in `src/test/pets-form.tsx`

- `const createOwner = useMutation(createOwnerMutation())`.
- `useForm({ defaultValues, validators })`, with `defaultValues: OwnerCreate = { name, pets: [{ kind: 'cat', name: 'Tom', lives: 1 }] }`, and:
  - `onSubmit: clientValidation ? zOwnerCreate : undefined`. A Standard Schema validator at form level spreads its issues onto the matching fields, and TanStack Form skips the async validator while a sync one fails, so a rejected value never leaves the browser (E3-30).
  - `onSubmitAsync: async ({ value }) => { try { await createOwner.mutateAsync({ body: value }); return null } catch (error) { return formErrorsFromProblem(error) } }`. The generated mutation throws the parsed problem body (E3-24).
- One field, `<form.Field name="pets[0].lives">`, rendered the way shadcn's TanStack Form guide does (E3-27):
  - `const isInvalid = field.state.meta.isTouched && !field.state.meta.isValid`;
  - `<Field data-invalid={isInvalid}>` holding `<FieldLabel htmlFor={field.name}>Lives</FieldLabel>`;
  - `<Input id={field.name} name={field.name} type="number" value={field.state.value ?? ''} aria-invalid={isInvalid} onBlur={field.handleBlur} onChange={(event) => field.handleChange(event.target.valueAsNumber)} />`;
  - `{isInvalid && <FieldError errors={field.state.meta.errors} />}`.
- A `<form>` whose `onSubmit` calls `event.preventDefault()` and then `void form.handleSubmit()`, with `<Button type="submit">Save</Button>`.
- A one-line comment at the top says that this is a test-only fixture for FE-08.

- [ ] **Step 8: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run --project browser contract`

Expected: four passed. The backend's access log, streamed by `globalSetup`, shows `POST /api/owners` answered 201, 422 and 201, and that no `POST` was made for the client-validation test (FE-07, FE-08, FE-10, FE-17).

- [ ] **Step 9: Add shadcn/ui's notice** (D3-16)

Append to `template/THIRD-PARTY-NOTICES`, following SP1's rule (a blank line, a heading line naming the source, then the notice): the line `shadcn/ui`, the line `Source: https://github.com/shadcn-ui/ui`, a blank line, and the exact text of `https://github.com/shadcn-ui/ui/blob/main/LICENSE.md`, which begins `MIT License`, then `Copyright (c) 2023 shadcn` (E3-16, E3-27).

- [ ] **Step 10: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, the copied components included in lint, format and type checks.

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 11: Commit**

```bash
git add template/THIRD-PARTY-NOTICES template/frontend/package.json template/frontend/pnpm-lock.yaml template/frontend/components.json template/frontend/vite.config.ts template/frontend/src/index.css template/frontend/src/main.tsx template/frontend/src/lib/utils.ts template/frontend/src/components/ui template/frontend/src/test/pets-form.tsx template/frontend/src/owners.contract.test.tsx
```

```bash
git commit -m "feat(frontend): add shadcn/ui forms with server errors on fields and the API contract tests"
```

---

### Task 6: `task dev`, the Playwright suite and `check:dev`

**Decisions:** D3-13 (`frontend:dev` prints the URL and runs Vite, `backend:dev` runs the launcher with reload, root `dev` depends on `setup:if-needed` and runs both as concurrent `deps`, Ctrl-C), D3-14 (`check:dev`, the workflow test and its steps; `check`'s final order), D3-11 (`playwright.config.ts` with `BASE_URL`, `e2e/first-run.spec.ts`), D3-02 (the `dev` and `e2e` scripts), D0-07 (Vite proxies the backend's paths in development), D0-09 (the `dev` task), D0-10 (the shutdown budget bounds every process's exit), D2-02 (`PORT`), D0-08 (`backend/.env`, which the workflow test keeps out of `task dev` with `PYTHON_DOTENV_DISABLED`), D2-03 (`python -m app.launcher --reload`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-18 | Testing | Playwright | Runner configuration | Use Playwright Test in TypeScript with a configurable `baseURL` so the suite can target any running application instance. | [Playwright base URL and web server](https://playwright.dev/docs/test-webserver) |
| FE-61 | Development | Servers | Local execution | Run the Vite dev server and the FastAPI application served by Uvicorn directly on the development host, with Vite hot module replacement and Uvicorn reload. | [Vite dev server](https://vite.dev/config/server-options.html) · [Uvicorn development settings](https://uvicorn.dev/settings/#development) |
| FE-64 | Build | Vite | API proxy | Proxy development API requests, including `GET /healthz`, to FastAPI so the SPA uses origin-relative API URLs in both environments. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| CI-09 | Development | Contributor startup | Setup | From the generated repo root with the README’s toolchain prerequisites installed, `task setup` prepares project dependencies and the local application SQLite schema without starting servers. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-10 | Development | Contributor startup | Development processes | `task dev` performs the same preparation as needed, starts Vite and Uvicorn with reload, with the scheduler managed by the application lifespan, and prints the browser URL. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-11 | Development | Contributor startup | Process shutdown | Ctrl-C stops Vite and Uvicorn and cleans up the scheduler through application lifespan. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-12 | Development | Contributor startup | First-run verification | From a fresh clone without identity-provider configuration, opening the URL shows the project name and a successful API connection. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-13 | Development | Taskfile | Public command surface | Ship a root `Taskfile.yml` in each generated project. Expose the contributor commands (`task setup` and `task dev`) and project checks through the Taskfile. | [Task guide](https://taskfile.dev/docs/guide/) |

**Files:**

- Create: `template/frontend/playwright.config.ts`, `template/frontend/e2e/first-run.spec.ts`, `template/backend/tests/workflow/test_dev.py`
- Modify: `template/frontend/package.json`, `template/frontend/Taskfile.yml`, `template/Taskfile.yml`, `template/.gitignore`

**Interfaces:**

- Consumes: `backend:dev` (SP2, `uv run python -m app.launcher --reload`), the `workflow` marker and `isolated_environment` fixture (SP2), `app.settings.Settings`, the dev server settings in `vite.config.ts` (Task 1), `projectName` and the home page (Tasks 1 and 3).
- Produces:
  - Scripts `dev` = `vite` and `e2e` = `playwright test`; tasks `frontend:dev` and `frontend:e2e`.
  - `playwright.config.ts`: `defineConfig({ testDir: './e2e', use: { baseURL: process.env.BASE_URL ?? 'http://localhost:5173' } })`, with no projects, so Playwright uses Chromium (E3-32). SP4 adds its `packaged` project for `e2e/packaged/`, and SP7 its `auth` project; `check:dev` runs `pnpm exec playwright test e2e/first-run.spec.ts`, which must keep selecting this file.
  - Root `dev`; internal `setup:if-needed` (marker `.task/setup.stamp`) and `dev:servers`; root `check:dev`, which runs `uv run pytest -m workflow --no-cov` in `backend/`.
  - `backend/tests/workflow/test_dev.py`, whose helper `output()` returns the `task dev` log; SP6 adds `assert "scheduler stopped" in output()` after the shutdown assertion.

- [ ] **Step 1: Write the Playwright configuration and the first-run test**

Add the `dev` and `e2e` scripts, and write `playwright.config.ts` as the Interfaces block gives it. `e2e/first-run.spec.ts`:

```ts
import { expect, test } from '@playwright/test'
import { projectName } from '../src/project'

test('the first page shows the project name and a connected API', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(projectName)
  await expect(page.getByRole('status')).toHaveText('API connected')
})
```

Append `frontend/test-results/` and `.task/` to `template/.gitignore`. Playwright writes `test-results/`, and Task keeps its state under `.task/`, which its documentation says to ignore (E3-32, E3-33).

- [ ] **Step 2: Write the failing workflow tests** in `template/backend/tests/workflow/test_dev.py`

```python
import contextlib
import os
import signal
import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest

from app.settings import Settings

pytestmark = pytest.mark.workflow
APP = Path(__file__).resolve().parents[3]
MARKER = APP / ".task/setup.stamp"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(condition: Callable[[], bool], timeout: float, describe: Callable[[], str]) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(describe())
        time.sleep(0.2)


def healthy(url: str) -> bool:
    try:
        return httpx2.get(url, timeout=2).status_code == 200
    except httpx2.HTTPError:
        return False


def group_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def test_task_dev_serves_the_first_page_and_stops_on_ctrl_c(tmp_path):
    settings = Settings()  # the launcher's defaults: isolated_environment removed every core variable, and PYTHON_DOTENV_DISABLED keeps backend/.env out
    budget = settings.shutdown_drain_timeout + settings.shutdown_cleanup_timeout
    port, frontend_port = free_port(), free_port()
    url = f"http://localhost:{frontend_port}"
    env = os.environ | {"PORT": str(port), "FRONTEND_PORT": str(frontend_port), "PYTHON_DOTENV_DISABLED": "1", "DATABASE_PATH": str(tmp_path / "app.db"), "TASK_TEMP_DIR": str(tmp_path / "task")}
    saved_marker = MARKER.stat() if MARKER.exists() else None
    log = tmp_path / "dev.log"

    def output() -> str:
        return log.read_text(encoding="utf-8", errors="replace")

    with log.open("wb") as out:
        dev = subprocess.Popen(["task", "dev"], cwd=APP, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        wait_until(lambda: f"Open {url}" in output() or dev.poll() is not None, 600, output)  # setup:if-needed may install first
        assert f"Open {url}" in output(), output()
        wait_until(lambda: healthy(f"{url}/healthz"), 60, output)
        e2e = subprocess.run(["pnpm", "exec", "playwright", "test", "e2e/first-run.spec.ts"], cwd=APP / "frontend", env=env | {"BASE_URL": url}, check=False)
        assert e2e.returncode == 0
        interrupted = time.monotonic()
        os.killpg(dev.pid, signal.SIGINT)  # what the terminal sends the foreground group on Ctrl-C
        dev.wait(timeout=budget)
        wait_until(lambda: group_gone(dev.pid), budget - (time.monotonic() - interrupted), output)
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(dev.pid, signal.SIGKILL)
        dev.wait()
        deadline = time.monotonic() + 10
        while not group_gone(dev.pid) and time.monotonic() < deadline:  # no killed process may still write the marker
            time.sleep(0.05)
        if saved_marker is None:
            MARKER.unlink(missing_ok=True)
        else:
            MARKER.touch()
            os.utime(MARKER, ns=(saved_marker.st_atime_ns, saved_marker.st_mtime_ns))
    for listening in (port, frontend_port):
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("localhost", listening), timeout=1).close()
    assert "Application shutdown complete." in output()


def dry_dev() -> str:
    result = subprocess.run(["task", "--dry", "dev"], cwd=APP, capture_output=True, text=True, check=True)
    return result.stdout + result.stderr


def test_dev_runs_setup_only_when_it_is_missing_or_stale():
    lock = APP / "frontend/pnpm-lock.yaml"
    saved_lock = lock.stat()
    saved_marker = MARKER.stat() if MARKER.exists() else None
    install = "task: [frontend:setup] pnpm install --frozen-lockfile"
    try:
        MARKER.parent.mkdir(exist_ok=True)
        MARKER.touch()
        assert 'Task "setup:if-needed" is up to date' in dry_dev()
        newer = MARKER.stat().st_mtime + 1
        os.utime(lock, (newer, newer))
        assert install in dry_dev()
        MARKER.unlink()
        assert install in dry_dev()
    finally:
        os.utime(lock, ns=(saved_lock.st_atime_ns, saved_lock.st_mtime_ns))
        if saved_marker is None:
            MARKER.unlink(missing_ok=True)
        else:
            MARKER.touch()
            os.utime(MARKER, ns=(saved_marker.st_atime_ns, saved_marker.st_mtime_ns))
```

- **Ctrl-C:** the test sends `SIGINT` to the whole process group, as a terminal does. Task forwards nothing itself and waits for its dependencies; Vite exits, and Uvicorn's reloader stops its worker, which runs the lifespan shutdown (E3-11, E3-12, E3-34).
- **Exit status:** `task dev` exits with status 201 after Ctrl-C, because the interrupted Vite exits 130 (E3-34). The test asserts that every process exits within the shutdown budget (D0-10), not a status.
- **`PYTHON_DOTENV_DISABLED`:** the test sets it in `task dev`'s environment, so SP2's `get_settings()` loads no `backend/.env` (E2-29). With `isolated_environment` having removed every core variable, the launcher runs on the defaults, the test's `PORT` and its `DATABASE_PATH`, so `Settings()` gives the budget it runs with, and a developer's `backend/.env` cannot stretch the run beyond it.
- **The developer's database and stamps:** `task dev` runs on a `DATABASE_PATH` under `tmp_path`, so neither the launcher nor `setup`'s migration, when `setup:if-needed` runs it, touches the developer's database; `/healthz` checks no dependency (D2-12), so the first page loads whether or not `setup` ran. `TASK_TEMP_DIR` under `tmp_path` keeps Task's own state, `setup:if-needed`'s timestamp included, out of the checkout whatever temporary directory the developer has configured, because the variable takes precedence over `.taskrc.yml` (E3-33). `setup` can still rewrite `.task/setup.stamp`, which, left newer, would let the developer's next `task dev` skip a `setup` that migrated only the temporary database, so the test restores it as it found it, as the second test does.

- [ ] **Step 3: Run them to see them fail**

Run: `uv run --directory template/backend pytest -m workflow --no-cov -v`

Expected: both FAIL with `task: Task "dev" does not exist`: the first at its `Open …` assertion, as soon as `task dev` exits, with the log as the message; the second as the `CalledProcessError` that `check=True` raises in `dry_dev()`.

- [ ] **Step 4: Add the frontend tasks**

```yaml
  dev:
    desc: Run the Vite dev server with hot module replacement, proxying API requests to the backend
    cmds:
      - echo "Open http://localhost:${FRONTEND_PORT:-5173}"
      - pnpm run dev

  e2e:
    desc: Run the Playwright suite against BASE_URL (default http://localhost:5173; start task dev first)
    cmds:
      - pnpm run e2e
```

Task's shell expands `${FRONTEND_PORT:-5173}`, so the printed URL follows the same variable as `vite.config.ts` (E3-33).

- [ ] **Step 5: Add `dev`, its helpers and `check:dev` to the root Taskfile**

```yaml
  dev:
    desc: Run Uvicorn and Vite with reload, running setup first if its inputs changed (Ctrl-C stops both)
    deps: [setup:if-needed]
    cmds:
      - task: dev:servers

  setup:if-needed:
    internal: true
    method: timestamp
    sources:
      - backend/pyproject.toml
      - backend/uv.lock
      - backend/migrations/**/*.py
      - frontend/package.json
      - frontend/pnpm-lock.yaml
    generates:
      - .task/setup.stamp
    cmds:
      - task: setup
      - mkdir -p .task
      - touch .task/setup.stamp

  dev:servers:
    internal: true
    deps: [backend:dev, frontend:dev]

  check:dev:
    desc: Start task dev on free ports, load the first page in Chromium, press Ctrl-C and check every process stopped
    dir: backend
    cmds:
      - uv run pytest -m workflow --no-cov
```

- **`deps` then `cmds`:** `dev` finishes `setup:if-needed` before `dev:servers` starts both servers concurrently (E3-10, E3-33).
- **The marker:** it is written only after `setup` succeeds. Without `generates`, Task's timestamp method records its own stamp even when setup fails, and would then skip it (E3-33).
- **`--no-cov`:** turns off the coverage report that SP2's `addopts` enables, which measures nothing here (E3-35).

Append `- task: check:dev` as the last command of the root `check`, which now reads `backend:check`, `frontend:lint`, `frontend:format:check`, `frontend:types`, `frontend:test`, `check:api`, `check:dev` (D3-14).

- [ ] **Step 6: Run them to see them pass**

Run: `uv run --directory template/backend pytest -m workflow --no-cov -v`

Expected: both pass (FE-61, FE-64, CI-10, CI-11, CI-12), and Playwright's `1 passed` is printed. The `task dev` log stays as `dev.log` in pytest's temporary directory, which keeps the last three runs (E1-19). It shows `Open http://localhost:<port>`, Uvicorn's reloader and worker starting, Vite's `Local:   http://localhost:<port>/`, then `task: Signal received: "interrupt"`, `Application shutdown complete.` and `Stopping reloader process`.

- [ ] **Step 7: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, ending with `check:dev`'s `2 passed`.

Run: `task --dir template --list`

Expected: `* check:`, `* check:api:`, `* check:dev:`, `* dev:`, `* format:`, `* setup:`, `* api:generate:`, every `backend:` task, and `* frontend:dev:`, `* frontend:e2e:`, `* frontend:format:`, `* frontend:format:check:`, `* frontend:lint:`, `* frontend:setup:`, `* frontend:test:` and `* frontend:types:`, each with its description. `setup:if-needed`, `dev:servers`, `api:schema` and `api:client` are not listed (CI-13, CI-14).

- [ ] **Step 8: Try `task dev` by hand**

Run: `task --dir template dev`

Expected: `Open http://localhost:5173`; the page at that URL shows the name, then "API connected". Ctrl-C stops both servers, and the prompt returns with no process left (`pgrep -f app.launcher` and `pgrep -f vite` print nothing). Record the observation for the handoff.

- [ ] **Step 9: Run the template checks**

Run: `task test`

Expected: all pass, `1 deselected`.

Run: `task verify`

Expected: `1 passed`. In the freshly initialized application, which has no identity-provider configuration, `check:dev` starts `task dev`, which runs `setup` once (its marker does not exist yet), shows the substituted name and "API connected", and stops cleanly on `SIGINT` (CI-12, IC-01 on this operating system).

- [ ] **Step 10: Commit**

```bash
git add template/.gitignore template/Taskfile.yml template/frontend/Taskfile.yml template/frontend/package.json template/frontend/playwright.config.ts template/frontend/e2e/first-run.spec.ts template/backend/tests/workflow/test_dev.py
```

```bash
git commit -m "feat(dev): run Vite and Uvicorn with task dev and verify startup and Ctrl-C shutdown"
```

---

### Task 7: The application README and `AGENTS.md.tmpl`

**Decisions:** D3-15 (what each file covers), D3-09 (the search-parameter rule and the form pattern), D3-01 (the toolchain declarations the update procedure edits), D0-04 (the README names the application by its sentinel), D2-15 (SP2's sections stay where they are).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-12 | API | Generated client | Agent workflow | In `template/AGENTS.md.tmpl`, instruct the consuming project’s agent to run this command after changing API routes, request/response models or other OpenAPI-affecting code, before adapting or checking frontend consumers; review the generated changes, include the changed schema and client in the same commit as the API change, and run the project checks. Do not manually edit generated outputs. Generation does not stage or commit files. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |
| FE-16 | Validation | Browser input | Schema composition | Use Zod as the default runtime validator for browser input, including form values and URL search parameters. Reuse generated Zod schemas where they match the input contract, composing form-specific rules and transformations locally through the documented TanStack Form integration. | [Zod](https://zod.dev/) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [TanStack Router search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params) |
| RI-03 | Repository instructions | Application | README | Identify the application. Explain prerequisites, setup, startup, configuration and essential operation using the implemented commands. Include the first-page API connectivity check. |  |
| RI-04 | Repository instructions | Application | AGENTS.md | Identify this application’s Taskfile as the entry point for development and verification commands, discoverable through `task --list`. Include the API-regeneration instructions specified under Frontend → API → Generated client → Agent workflow. | [Task](https://taskfile.dev/docs/guide/) |

**Files:**

- Modify: `template/README.md`, `template/AGENTS.md.tmpl` (never hard-wrapped)

**Interfaces:**

- Consumes: every task name from Tasks 1–6, SP2's README sections (Configuration with Shutdown budget, Reverse proxy, Error responses) and `## Backend` agent rules.
- Produces: the README sections `## Prerequisites`, `## Getting started`, `## Checks`, `## API client` and `## Updating toolchain versions`, and the agent sections `## API changes` and `## Frontend`, which SP4–SP8 extend. SP8 adds the Dependabot sentence (CI-19) to `## Updating toolchain versions`.

- [ ] **Step 1: Write the README sections**

Insert, between the introductory line and SP2's `## Configuration` in `template/README.md`:

1. **`## Prerequisites`:** git; Task; uv (it downloads CPython 3.15 when missing); pnpm at exactly the version in `frontend/package.json` `devEngines.packageManager`, installed with pnpm's standalone installer and `PNPM_VERSION` set to that version (E3-36); and Docker, for the production image. Node.js needs no separate install: pnpm installs the version `devEngines.runtime` declares into the project.
2. **`## Getting started`:**
   - `task setup` installs the backend and frontend dependencies and the Chromium build the browser tests use, and migrates the local SQLite database, without starting servers.
   - On Linux, Chromium also needs system libraries: run `pnpm --dir frontend exec playwright install-deps chromium` once (it asks for `sudo`) (E3-32).
   - `task dev` runs setup first whenever a manifest, lockfile or migration has changed since it last succeeded, then starts Uvicorn with reload and Vite with hot module replacement, and prints `Open http://localhost:5173`.
   - **First-page check:** open that URL; the page shows the application's name at once, then "API connected". "Connecting to API…" means the request is in flight, and "Couldn’t reach the API" means the browser could not reach FastAPI through Vite's proxy; the status describes browser-to-API connectivity only.
   - **Ports:** `FRONTEND_PORT` changes Vite's port (Vite stops rather than pick another if it is taken). Vite proxies `/api` and `/healthz` to the backend's `PORT`, so the browser always uses origin-relative URLs. Vite reads `PORT` from the environment only, while the backend also loads `backend/.env` into its own environment without overriding a variable already set (D0-08), so to run the backend on another port under `task dev`, set `PORT` in the environment (`PORT=8001 task dev`), not in `backend/.env`.
   - **Stopping:** Ctrl-C stops both servers, after in-flight requests drain and application cleanup runs within the shutdown budget (see Configuration). A second Ctrl-C forces an immediate exit and skips that cleanup (E3-12).
3. **`## Checks`:**
   - `task check` runs every check that needs no Docker, in order: the backend checks; ESLint; Prettier; the TypeScript 7 type check (route tree generated first); the Vitest `unit` and `browser` projects with coverage; `check:api` (the committed schema and client match a fresh export); and `check:dev` (`task dev` on free ports, the first page in Chromium, then Ctrl-C).
   - `task --list` shows every task with its description, and any single check can run on its own, for example `task frontend:test`.
   - Coverage is informational: from `frontend/`, `pnpm exec vitest run --coverage` prints line and branch coverage, without the generated client and route tree.
   - Browser tests run headless. The contract tests start their own backend on a free port, against a temporary database.
   - `task frontend:e2e` runs the Playwright suite against `BASE_URL` (default `http://localhost:5173`).
   - `task format` applies Ruff and Prettier.
4. **`## API client`:** `frontend/src/client/` and `frontend/openapi.json` are generated and committed. After any change to the backend's routes or models, `task api:generate` exports the schema from the code, without a running server, and regenerates the client; commit both with the API change. `task check:api` fails when they are stale.

Insert before `## Licence`:

5. **`## Updating toolchain versions`:**
   - **Node.js:** set the exact new release in `frontend/package.json` `devEngines.runtime.version`, run `pnpm --dir frontend install` (pnpm records the runtime in `pnpm-lock.yaml`), then `task check`. That one declaration is what local development, the image build and CI use.
   - **pnpm:** install the new release and set it in `devEngines.packageManager.version`, keeping `"onFail": "ignore"` so the lockfile stays one YAML document, then `pnpm --dir frontend install` and `task check`.
   - **TypeScript:** TypeScript 7 is the `typescript7` alias (`npm:typescript`), and TypeScript 6 stays installed as `typescript` (`npm:@typescript/typescript6`) only because typescript-eslint and Hey API still need its compiler API. Update each with `pnpm --dir frontend add -D` and the same alias form. Once stable releases of both tools support TypeScript 7, remove the TypeScript 6 alias, install TypeScript 7 as `typescript`, and drop `typescript7`.

- [ ] **Step 2: Write the agent sections**

In `template/AGENTS.md.tmpl`, replace SP1's opening sentence with: this application's root `Taskfile.yml` is the entry point for development and verification commands; `task --list` shows them all with descriptions; `task setup` prepares the project, `task dev` runs it, and `task check` must pass before every commit (RI-04). Then add, before SP2's `## Backend`:

- **`## API changes`** (FE-12):
  - After changing API routes, request or response models, or anything else that affects OpenAPI, run `task api:generate` before adapting or checking frontend consumers.
  - Review the generated changes, and include the changed `frontend/openapi.json` and `frontend/src/client/` in the same commit as the API change.
  - Run `task check`.
  - Never edit `frontend/openapi.json`, `frontend/src/client/` or `frontend/src/routeTree.gen.ts` by hand.
  - Generation neither stages nor commits files.
- **`## Frontend`:**
  - Call the backend only through the generated client: `useQuery(<operation>Options())`, mutations from `<operation>Mutation()` invalidating `<operation>QueryKey()`, never a hand-written `fetch`.
  - A route that preloads data does it in its loader with `context.queryClient.ensureQueryData(<operation>Options())` and reads the same options in its component (FE-14).
  - Nontrivial forms use TanStack Form with shadcn's `Field` components. Validators reuse the generated `z*` schemas, composing form-only rules locally, and `onSubmitAsync` returns `formErrorsFromProblem(error)` from `@/lib/problem-errors` so FastAPI's messages land on their fields. FastAPI stays the authority.
  - Any route that reads URL search parameters validates them with a Zod schema through the route's `validateSearch` (FE-16, D3-09).
  - Add shadcn components with `pnpm dlx shadcn@latest add <name>` in `frontend/`, then run `task format`.
  - Test placement: `*.test.ts` run in Node, `*.test.tsx` in Chromium, `*.contract.test.tsx` against the real backend, and Playwright tests in `frontend/e2e/`. Nothing under `src/routes/` is a test, because every file there becomes a route.

- [ ] **Step 3: Review both files against RI-03, RI-04, FE-12 and D3-15**

Read each file once against the lists in Steps 1 and 2; every item must be present, with each paragraph and list item on one line.

Run: `task test`

Expected: all pass, `1 deselected`. The rendered README and `AGENTS.md` contain no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 4: Commit**

```bash
git add template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "docs: explain frontend setup, development, checks and API regeneration"
```

---

### Task 8: SP3 acceptance and handoff

**Decisions:** D0-11 (acceptance through the application's own tasks in `task verify` output, the units SP6 and SP7 complete, and the handoff), D1-08 (`task verify` runs `setup` and `check`).

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `1 deselected`.

- [ ] **Step 2: Run the acceptance gate**

Run: `task verify`

Expected: `1 passed`. The streamed output shows, in the application initialized with the maximum-length, non-ASCII identifiers: `uv sync --locked`, `alembic upgrade head`, `pnpm install --frozen-lockfile` and the Chromium install; then every backend check, ESLint, Prettier, `tsr generate && tsc -b`, both Vitest projects with the coverage table, `check:api` with no diff, and `check:dev`'s `2 passed`.

- [ ] **Step 3: Check discovery and the clean-checkout build**

Run: `task --dir template --list`

Expected: the list from Task 6 Step 7, each task with a description (CI-13, CI-14).

Run: `rm -r template/frontend/node_modules`

Run: `rm template/frontend/src/routeTree.gen.ts`

Run: `task --dir template frontend:setup`

Run: `pnpm --dir template/frontend run build`

Expected: the route tree is regenerated, the type check passes, then `vite build` writes `dist/` (FE-23, FE-63).

Run: `git status --porcelain template/frontend`

Expected: no output; the regenerated route tree is byte-identical to the committed one.

- [ ] **Step 4: Review the declarations**

Read `template/frontend/package.json` against FE-01, FE-02, FE-03 and FE-04 (one exact Node.js 26 LTS version with `"onFail": "download"`, one exact pnpm version with `"onFail": "ignore"`, `typescript` and `typescript7` aliases), `vite.config.ts` against FE-34, FE-62 and FE-64, and `components.json` plus `src/components/ui/` against FE-15, as design §7's review row asks.

- [ ] **Step 5: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–4, Task 1 Steps 12 and 13, Task 2 Step 8 and Task 6 Step 8, with its observed result line and the operating system it ran on.
  - **Outstanding verification, each with its consequence:**
    - **CI-10 and CI-11, the scheduler (SP6):** `task dev` and Ctrl-C are verified for Vite, Uvicorn and the lifespan, but no scheduler exists yet. Until SP6 adds its `scheduler stopped` assertion to `check:dev`, scheduler startup and cleanup under `task dev` are unverified.
    - **CI-12, identity-provider configuration, and FE-35, authenticated navigation (SP7):** the first page is verified from a fresh application, but authentication does not exist yet. Until SP7, neither "without identity-provider configuration" nor authenticated navigation has been exercised.
    - **FE-01, FE-02, FE-04, FE-23 and FE-29 in CI and the image:** local development gets Node.js and pnpm from the declarations and the checks run locally; `actions/setup-node`, the CI browser install and CI type checking arrive with SP8, and the image's frontend stage (`pnpm install --frozen-lockfile`, `pnpm run build`) with SP4.
    - **IC-01:** only the contributor's own operating system was exercised; Linux browser dependencies (`playwright install-deps`) and the other operating system run in CI from SP8.

## Interfaces for later sub-projects

These names are fixed; SP4–SP8 plans reuse them exactly.

- **Layout** (`template/frontend/`, D0-05): `package.json`, `pnpm-lock.yaml`, `Taskfile.yml`, `index.html`, `openapi.json`, `openapi-ts.config.ts`, `vite.config.ts`, `vitest.config.ts`, `playwright.config.ts`, `eslint.config.js`, `.prettierignore`, `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json`, `tsconfig.test.json`, `components.json`; `src/` (`main.tsx`, `router.tsx`, `project.ts`, `index.css`, `routes/`, `routeTree.gen.ts`, `client/`, `components/route-feedback.tsx`, `components/ui/`, `lib/utils.ts`, `lib/problem-errors.ts`, `test/`); `e2e/`.
- **`package.json`:** `devEngines.runtime` (`name: node`, one exact version, `onFail: download`) and `devEngines.packageManager` (`name: pnpm`, one exact version, `onFail: ignore`); `typescript` = `npm:@typescript/typescript6`, `typescript7` = `npm:typescript`. Scripts: `dev`, `typecheck`, `build` (`pnpm run typecheck && vite build`, for SP4's image stage), `lint`, `format`, `format:check`, `test`, `e2e`.
- **`vite.config.ts`:** `backendProxy(target)` lists the backend's paths (`/api/` and `/healthz`), each as `{ target, changeOrigin: false }`. SP5 (`/runtime-config.js`) and SP7 (`/auth/`) each add one entry of the same form. The default export is a function config: plugins `tanstackRouter` before `react()`, then `tailwindcss()`; alias `@` → `src`; `server.port` from `FRONTEND_PORT` (default 5173) with `strictPort`; the proxy targets `http://127.0.0.1:<PORT>`, where `PORT` comes from the environment only (default 8000).
- **Vitest** (`vitest.config.ts`): projects `unit` (Node, `src/**/*.test.ts`) and `browser` (Chromium, headless, `src/**/*.test.tsx`). The browser project's own proxy is `backendProxy(apiBaseUrl)`, `provide: { apiBaseUrl }` (`ProvidedContext.apiBaseUrl`), and `globalSetup: ['src/test/backend.ts']`, to which SP5 appends its receiver. `API_BASE_URL` set means no backend is started. Contract tests are `*.contract.test.tsx`; SP4 and SP8 run `pnpm exec vitest run --project browser contract` with `API_BASE_URL`. Helpers: `testQueryClient()` and `renderWithQuery(ui, queryClient?)` in `src/test/render.tsx`.
- **Playwright:** `testDir: './e2e'`, `use.baseURL` from `BASE_URL` (default `http://localhost:5173`), no projects. SP4 adds the `packaged` project (`e2e/packaged/`) and SP7 `auth`; `e2e/first-run.spec.ts` must stay runnable as `pnpm exec playwright test e2e/first-run.spec.ts`.
- **Bootstrap and router:**
  - `src/main.tsx` creates one `QueryClient` and calls `createRoot(document.getElementById('root')!)`. SP5 adds its first import and `createRoot` options, and SP7 its session wiring.
  - `src/router.tsx` exports `createAppRouter(queryClient, history?)` and `routerDefaults`.
  - `src/routes/__root.tsx` exports `RouterContext { queryClient }`, and its component renders `<main><Outlet /></main>`, where SP7 adds navigation.
  - `src/components/route-feedback.tsx` exports `RoutePending`, `RouteError` and `RouteNotFound`.
- **Generated client imports:** `@/client` (SDK, types), `@/client/@tanstack/react-query.gen` (`*Options`, `*QueryKey`, `*Mutation`), `@/client/zod.gen` (`z*`), `@/client/client.gen` (`client`, whose `setConfig` merges). Requests are origin-relative.
- **Forms:** `formErrorsFromProblem(error): FormErrors`, `pointerToFieldName(pointer)` and `GENERIC_ERROR` in `src/lib/problem-errors.ts`; shadcn/ui on Base UI with the Nova preset.
- **Backend additions:** `app.openapi.main(argv=None)` (`python -m app.openapi <path>`); `backend/tests/workflow/test_dev.py` (marker `workflow`), whose `output()` SP6 asserts `scheduler stopped` against.
- **Tasks:**
  - Root: `setup`, `dev`, `check` (`backend:check`, `frontend:lint`, `frontend:format:check`, `frontend:types`, `frontend:test`, `check:api`, `check:dev`), `check:api`, `check:dev`, `api:generate` and `format`.
  - Internal: `setup:if-needed` (marker `.task/setup.stamp`), `dev:servers`, `api:schema` and `api:client`.
  - Frontend: `frontend:setup`, `frontend:dev`, `frontend:lint`, `frontend:format`, `frontend:format:check`, `frontend:types`, `frontend:test` and `frontend:e2e`.
- **Documentation:**
  - README sections: Prerequisites, Getting started, Checks, API client, and Updating toolchain versions (SP8 adds CI-19's Dependabot sentence).
  - `AGENTS.md.tmpl` sections: API changes, Frontend.
  - `THIRD-PARTY-NOTICES` carries shadcn/ui's notice after the template's.
- **Ignored paths** (`template/.gitignore`): `node_modules/`, `frontend/dist/`, `frontend/coverage/`, `frontend/.tanstack/`, `frontend/.vitest/`, `frontend/test-results/`, `.task/`.

## Evidence

The design's evidence entries E3-01 to E3-18, and SP1's and SP2's (E1-10, E1-11, E2-03, E2-24 among them), are cited above without re-verification. The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS with Node.js 26.13.1, pnpm 12.23.0, Task 3.54.0, uv 0.13.1, CPython 3.15.0, TypeScript 7.0.2 and `@typescript/typescript6` 6.0.2, Vite 8.3.8, `@vitejs/plugin-react` 6.3.0, `@tanstack/react-router` 1.170.46, `@tanstack/router-plugin` 1.169.0, `@tanstack/router-cli` 1.168.0, `@tanstack/react-query` 5.108.4, `@tanstack/react-form` 1.33.5, Zod 4.6.7, `@hey-api/openapi-ts` 0.99.0, Vitest 5.1.2, `vitest-browser-react` 2.3.0, Playwright 1.65.1, ESLint 10.15.0, typescript-eslint 8.74.0, `eslint-plugin-react-hooks` 7.1.1, Prettier 3.10.1, Tailwind CSS 4.3.5, shadcn 4.23.1, FastAPI 0.165.0 and Uvicorn 0.54.0. The probes ran in a throwaway project, with a stand-in backend that reproduced SP2's OpenAPI shape (operation IDs, `Problem`, `ValidationProblem` and `FieldError` components, the `#/pets/0/lives` pointer). The versions are observations, not pins (D0-12).

**E3-19** pnpm's runtime and package-manager declarations.

- **Docs** (https://pnpm.io/package_json): `devEngines.runtime` "Allows to specify one or more JavaScript runtime engines used by the project"; "`pnpm install` resolves your specified range to the latest matching runtime version."; "The exact version (and checksum) is saved in the lockfile."; "Scripts use the local runtime, ensuring consistency across environments." The examples use `"onFail": "download"`.
- **Docs** (https://pnpm.io/settings/cli): `pmOnFail` values are `download`, `error`, `warn` and `ignore`; `ignore` will "skip the check entirely".
- **Probe:** with `devEngines.runtime` `{ "name": "node", "version": "26.13.1", "onFail": "download" }` and `devEngines.packageManager` `{ "name": "pnpm", "version": "12.23.0", "onFail": "ignore" }`, `pnpm add react …` reported `devDependencies: + node 26.13.1`. `pnpm-lock.yaml` held `node: specifier: runtime:26.13.1`, had no `---` line (one YAML document) and no `packageManagerDependencies`; `pnpm exec node --version` printed `v26.13.1`. `CI=true pnpm install --frozen-lockfile` exited 0.

**E3-20** TypeScript 7 beside TypeScript 6, and `baseUrl`.

- **Docs** (https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/): "While TypeScript 7.0 is here, it does not ship with an API."; `@typescript/typescript6` "provides an executable named `tsc6`", so "you can install TypeScript 7.0 (which ships its own `tsc` binary) side-by-side without naming conflicts"; the example aliases `"typescript": "npm:@typescript/typescript6@^6.0.2"` and adds TypeScript 7 under another alias.
- **Registry:** `npm view typescript` gives `latest: 7.0.2` with `bin: { tsc }`; `npm view @typescript/typescript6` gives `6.0.2` with `bin: { tsc6 }`.
- **Probe:** `pnpm add -D typescript@npm:@typescript/typescript6 typescript7@npm:typescript` wrote `"typescript": "npm:@typescript/typescript6@^6.0.2"` and `"typescript7": "npm:typescript@^7.0.2"`. `pnpm exec tsc --version` printed `Version 7.0.2`, and `pnpm exec tsc6 --version` printed `Version 6.0.3`. ESLint's typed rules and `openapi-ts` ran against the TypeScript 6 API (the lockfile resolves `@hey-api/openapi-ts` with `@typescript/typescript6@6.0.2`).
- **Probe, `baseUrl`:** a tsconfig with `"baseUrl": "."` failed `tsc` with `error TS5102: Option 'baseUrl' has been removed. Please remove it from your configuration.`; with `paths` alone, `@/…` imports type-checked and built.

**E3-21** pnpm's minimum release age.

- **Docs** (https://pnpm.io/settings/dependency-resolution): `minimumReleaseAge` "Default: **1440**", "Type: **number (minutes)**", and it "defines the minimum number of minutes that must pass after a version is published before pnpm will install it".
- **Probe:** `pnpm add -D vite` selected 8.3.8 (published 2026-11-11T02:49Z) while `npm view vite dist-tags.latest` reported 8.4.0 (published 2026-11-26T10:59Z, under a day before).

**E3-22** The Vite React project layout and the type-check scope.

- **Source:** `create-vite` 9.4.0's `template-react-ts`. `tsconfig.json` is `{ "files": [], "references": [{ "path": "./tsconfig.app.json" }, { "path": "./tsconfig.node.json" }] }`. `tsconfig.app.json` sets `"tsBuildInfoFile": "./node_modules/.tmp/tsconfig.app.tsbuildinfo"`, `"types": ["vite/client"]`, `"moduleResolution": "bundler"`, `"jsx": "react-jsx"` and `"include": ["src"]`. `tsconfig.node.json` sets `"module": "nodenext"` and `"types": ["node"]` and includes `vite.config.ts`. `src/main.tsx` calls `createRoot(document.getElementById('root')!).render(`, and its `build` script is `tsc -b && vite build`.
- **Probe:** with Task 1's four files (`strict` in each, `allowJs` and `checkJs` in the node project, `types: ["vite/client", "node"]` in the test project), `tsc -b` passed over the application, the browser and unit tests, `e2e/`, the four `*.config.ts` files and `eslint.config.js`. `vite.config.ts` then read `PORT` through `loadEnv`; its environment-only form has not been probed.

**E3-23** Vite configuration details.

- **Probe, `__dirname`:** `vite build` warned "Your Vite config uses features that are unsupported by `configLoader: 'native'`… `__dirname` … Use `import.meta.dirname` instead". With `import.meta.dirname` there was no warning.
- **Probe, the extension:** `import viteConfig from './vite.config'` in `vitest.config.ts` failed the type check with `TS2307: Cannot find module './vite.config'` and drew the same native-loader warning ("import … without a file extension"); `./vite.config.ts` passed both.
- **Probe:** `vite` printed `➜  Local:   http://localhost:<port>/`; requests to `/healthz` through its proxy reached the backend.

**E3-24** Hey API's output and client.

- **Probe:** with Task 2's configuration, `openapi-ts` wrote `client.gen.ts`, `types.gen.ts`, `sdk.gen.ts`, `index.ts`, `zod.gen.ts`, `@tanstack/react-query.gen.ts`, `core/` and `client/` ("6 files" reported). It exported `healthz`, `listOwners` and `createOwner`; `healthzOptions`, `healthzQueryKey`, `listOwnersOptions`, `listOwnersQueryKey` and `createOwnerMutation`; and `zCat`, `zDog`, `zOwner`, `zOwnerCreate`, `zProblem`, `zValidationProblem` and `zCreateOwnerBody`. `index.ts` re-exports only the SDK and the types. `client.gen.ts` is `createClient(createConfig<ClientOptions2>())`, with no `baseUrl`. The generated mutation calls the SDK with `throwOnError: true`.
- **Source,** the generated `client/client.gen.ts`: `const getConfig = (): Config => ({ ..._config });`, `setConfig` does `_config = mergeConfigs(_config, config)`, and each request uses `fetch: options.fetch ?? _config.fetch ?? globalThis.fetch`.
- **Docs** (https://heyapi.dev/docs/openapi/typescript/clients/fetch): "You can provide a custom `fetch` instance".
- **Probe, the output directory:** generating with `API_CLIENT_DIR` set to a directory outside the project and into `src/client` gave trees for which `git diff --no-index --stat` printed nothing.
- **Docs** (https://fastapi.tiangolo.com/tutorial/path-operation-configuration/): "you can declare the *path operation* description in the function docstring and **FastAPI** will read it from there."

**E3-25** TanStack Router in this project.

- **Probe:** `tsr generate` wrote `src/routeTree.gen.ts` beginning `/* eslint-disable */` and `// @ts-nocheck`. After deleting it, `vite build` regenerated a file for which `git diff --no-index --exit-code` against the CLI's printed nothing. Generation left a `.tanstack/tmp` directory. `tsr` printed "Warning: Accessing non-existent property 'replaceRouteChunk' of module exports inside circular dependency" and exited 0.
- **Probe, exports:** a route file that also exported its component made the plugin print "These exports from …/src/routes/index.tsx will not be code-split and will increase your bundle size: - Home".
- **Docs** (https://tanstack.com/router/latest/docs/guide/router-context): `createRootRouteWithContext<MyRouterContext>()({` with `queryClient: QueryClient`, and `createRouter({ … context: { queryClient, …`. (https://tanstack.com/router/latest/docs/installation/with-vite) shows `tanstackRouter({ target: 'react', autoCodeSplitting: true, })` before `react()`.
- **Docs** (https://tanstack.com/router/latest/docs/api/router/RouterOptionsType): for `history`, "If not provided, a new `createBrowserHistory` instance will be created and used."
- **Probe:** Task 4's three router tests passed in Chromium.

**E3-26** ESLint.

- **Docs:** `eslint-plugin-react-hooks` 7.1.1 README: `reactHooks.configs.flat.recommended` inside `defineConfig([…])` from `eslint/config`. typescript-eslint (https://typescript-eslint.io/getting-started/typed-linting/): `tseslint.configs.recommendedTypeChecked` with `projectService: true`, alongside `js.configs.recommended`.
- **Source,** `@tanstack/eslint-plugin-query` `src/index.ts`: the flat config is `configs['flat/recommended']`, with `'@tanstack/query/stable-query-client': 'error'` among its rules.
- **Probe:** with Task 1's `eslint.config.js` (no `globals` package), `eslint .` passed over the application, tests, `e2e/` and the copied shadcn components. A file with a conditional `useState`, `new QueryClient()` in a component and an unawaited `Promise.resolve(1)` failed with `react-hooks/rules-of-hooks`, `@tanstack/query/stable-query-client` and `@typescript-eslint/no-floating-promises`.

**E3-27** shadcn/ui.

- **Docs** (https://ui.shadcn.com/docs/installation/vite): for an existing Vite project, install `tailwindcss` and `@tailwindcss/vite`, replace `src/index.css` with `@import "tailwindcss";`, add `baseUrl` and `paths` (`"@/*": ["./src/*"]`) to `tsconfig.json` and `tsconfig.app.json`, install `@types/node`, add both plugins and `resolve.alias` `"@"` → `path.resolve(__dirname, "./src")`, run `shadcn init`, then `add button`.
- **Docs** (https://ui.shadcn.com/docs/forms/tanstack-form): `const isInvalid = field.state.meta.isTouched && !field.state.meta.isValid`, `<Field data-invalid={isInvalid}>`, `aria-invalid={isInvalid}` on the control, and `{isInvalid && <FieldError errors={field.state.meta.errors} />}`, with `validators: { onSubmit: formSchema }`.
- **Probe:** `shadcn init --help` (4.23.1) lists `-b, --base <base>` ("base, radix, aria"), `-p, --preset` and `--no-monorepo`. Without `--base` it prompted "Select a component library", with "Base UI (Recommended)" first. In a fresh project, `shadcn init --base base --preset nova --no-monorepo` ran without prompts, printing "Found Vite.", "Found v4.", "✔ Validating import alias." and "Created 1 file: src/lib/utils.ts". It added `@base-ui/react`, `cn`, `class-variance-authority`, `lucide-react`, `tw-animate-css`, `@fontsource-variable/geist` and `shadcn`, and wrote `components.json` with the aliases `@/components`, `@/lib/utils`, `@/components/ui`, `@/lib` and `@/hooks`. `shadcn add field input button` created `input.tsx`, `button.tsx`, `label.tsx`, `separator.tsx` and `field.tsx`. `FieldError` takes `errors?: Array<{ message?: string } | undefined>` and renders `role="alert"`. `npm view cn` describes "Fast, small, compiled class-name merging for Tailwind CSS", from `github.com/shadcn-ui/cn`.
- **Licence:** https://raw.githubusercontent.com/shadcn-ui/ui/main/LICENSE.md is the MIT text beginning `MIT License`, then `Copyright (c) 2023 shadcn`.

**E3-28** Vitest.

- **Docs** (https://vitest.dev/guide/browser/): `provider: playwright()` from `@vitest/browser-playwright`, `enabled: true`, `instances: [{ browser: 'chromium' }]`, and a `projects` example with a `unit` project (`environment: 'node'`) and a `browser` project.
- **Docs** (https://vitest.dev/guide/projects): inline projects inherit the root through `extends`, "which is enabled by default since Vitest 5.0"; `coverage` is unsupported in projects ("coverage is done for the whole process"); "`globalSetup` is not inherited from the root config". (https://vitest.dev/config/): "If your Vite config is defined as a function", `defineConfig(configEnv => mergeConfig(viteConfig(configEnv), defineConfig({…})))`.
- **Types,** `vitest` 5.1.2: `TestProject.getProvidedContext(): ProvidedContext` ("The project context is merged with the global context") and the config option `provide?: Partial<ProvidedContext>`. `vitest-browser-react` 2.3.0 declares `render(…): Promise<RenderResult>`.
- **Probe:** with Task 3's configuration, `vitest run --coverage` passed both projects (21 tests), with the backend started by `globalSetup` on a free port and stopped in teardown ("Application shutdown complete."). The v8 report listed `src/**` files without `src/client/` or `routeTree.gen.ts`. With `API_BASE_URL=http://127.0.0.1:8765` and a backend already running there, `vitest run --project browser contract` ran only the contract file (5 passed), and the requests reached that backend. A failing test wrote its screenshot under `.vitest/attachments/`. The browser project ran normally while another process held port 5173.
- **Probe, text matching:** with the error message and its button inside one `role="status"` element, `expect.element(page.getByRole('status')).toHaveTextContent('Something went wrong.')` failed with "Received: Something went wrong.Try again"; with `role="status"` on the message's own `<p>`, Task 4's three router tests passed.

**E3-29** TanStack Query in tests (https://tanstack.com/query/latest/docs/framework/react/guides/testing): under "Turn off retries", `new QueryClient({ defaultOptions: { queries: { retry: false } } })`, and a wrapper per test "helps to ensure that our test is completely isolated from any other tests".

**E3-30** TanStack Form.

- **Docs** (https://tanstack.com/form/latest/docs/framework/react/guides/validation): "You can set errors on the fields from the form's validators", returning `{ form: 'Invalid data', fields: { age: …, 'socials[0].url': …, 'details.email': … } }` from `onSubmitAsync`. The async validator runs only if the sync one passes, unless `asyncAlways` is `true`. Standard Schema validators at form level propagate their issues to the fields, and errors "match the types returned by the validators".
- **Probe:** `PetsForm` with Base UI's `Input` passed both FE-08 tests: with `zOwnerCreate`, the field showed Zod's message and no `POST` was made; without it, the field showed "Input should be less than or equal to 9" with `aria-invalid="true"`.

**E3-31** Prettier's ignore files.

- **Docs** (https://prettier.io/docs/cli): "By default, Prettier looks for `./.gitignore` and `./.prettierignore`."
- **Probe:** with `frontend/dist/` listed only in the parent directory's `.gitignore`, `prettier --check .` run in `frontend/` flagged `dist/assets/*.css` and `*.js`; listing `dist` in `frontend/.prettierignore` cleared them.

**E3-32** Playwright.

- **Probe:** `playwright install --dry-run chromium` listed "Chrome for Testing 159.0.8154.6 (playwright chromium v1255)", "FFmpeg (playwright ffmpeg v1013)" and "Chrome Headless Shell 159.0.8154.6 (playwright chromium-headless-shell v1255)". `playwright install-deps --help` reads "install dependencies necessary to run browsers (will ask for sudo permissions)", and `@playwright/test` installs the `playwright` binary.
- **Probe:** Task 6's `playwright.config.ts` with `BASE_URL` set to a running `task dev` gave `✓ 1 e2e/first-run.spec.ts … › the first page shows the project name and a connected API` and `1 passed`, in Chromium with no projects configured, and wrote `test-results/.last-run.json`.

**E3-33** Task.

- **Docs** (https://taskfile.dev/docs/guide/up-to-date): `checksum` is the default and "checks that declared outputs exist"; `timestamp` compares modification times. Task stores its state in `.task/`, which the page advises adding to `.gitignore`; a missing declared output makes the next run rebuild.
- **Probe,** in a scratch Taskfile:
  - A task with `deps: [setup:if-needed]` and `cmds: [task: dev:servers]` ran the dependency, then the command, whose own `deps` ran concurrently.
  - With `method: timestamp`, `sources` and no `generates`, a failing setup still left `.task/timestamp/setup-if-needed`, and the next `task --dry dev` printed `task: Task "setup:if-needed" is up to date`. With `generates: [.task/setup.stamp]` written by the last command, the same failure was followed by a dry run that listed the setup commands again.
  - With a fresh marker, `task --dry dev` printed `task: Task "setup:if-needed" is up to date`; after `touch` on a source it printed `task: [setup] …`. When the stale helper calls an included task, the dry run names it with its namespace: `task: [frontend:setup] pnpm install --frozen-lockfile`.
  - An unset variable passed into `env:` reached the process as `''`, and `echo "Open http://localhost:${FRONTEND_PORT:-5173}"` printed the variable's value.
- **Source,** Task 3.54.0 `setup.go`, `setupTempDir`: the temporary directory comes from the command-line flag, then `TASK_TEMP_DIR`, then `.taskrc.yml` ("flag > TASK_TEMP_DIR > taskrc"), and defaults to `.task` beside the Taskfile; an absolute one keeps the task fingerprints under `<directory>/<project directory name>`.

**E3-34** Ctrl-C through `task dev`.

- **Probe:** a Taskfile ran `uv run python -m app.launcher --reload` and `pnpm run dev` as concurrent `deps`. A Python driver started `task dev` with `start_new_session=True` and free `PORT` and `FRONTEND_PORT`, waited for `Open http://localhost:<port>` and for `/healthz` through Vite (`200 b'{"status":"ok"}'`), and ran `e2e/first-run.spec.ts` (`1 passed`).
- **Probe, the interrupt:** it then called `os.killpg(pid, SIGINT)`. The log showed `task: Signal received: "interrupt"`, `Shutting down`, `Waiting for application shutdown.`, the lifespan's own shutdown log line, `Application shutdown complete.`, `Finished server process` and `Stopping reloader process`, then `task: Failed to run task "dev": … "frontend": exit status 130`. Task exited 201; `os.killpg(pid, 0)` raised `ProcessLookupError` 0.21 s after the signal; and connections to both ports on `127.0.0.1` and `::1` were refused. The worker's lifespan shutdown ran under `uv run`.

**E3-35** pytest-cov and the new backend tests.

- **Help:** `pytest --help` with pytest-cov 7.1.0 lists `--no-cov  Disable coverage report completely (useful for debuggers). Default: False`.
- **Probe, the new backend tests,** run on their earlier forms, in which `test_dev.py` read its budget from `backend/.env` and the first export test called `app.main.create_app()` from a temporary working directory: Task 6's `test_dev.py` passed `ruff check --extend-select I` with Ruff 0.17.6's default rules and `ty check` 0.0.112 ("All checks passed!"), and Task 2's two export tests passed against a stand-in `app.main.create_app` ("2 passed"), the second by substituting `app.openapi.create_app`. The current forms, in which `test_dev.py` sets `PYTHON_DOTENV_DISABLED`, a temporary `DATABASE_PATH` and a temporary `TASK_TEMP_DIR` for `task dev`, takes its budget from the defaults and restores `.task/setup.stamp`, and the first export test substitutes the `app` fixture's application, have not been probed.

**E3-36** Installing pnpm (https://pnpm.io/installation): the standalone script accepts "an env variable `PNPM_VERSION` to install a specific version of pnpm", and "pnpm 12 is a native executable and does not require Node.js after it is installed."

**E3-37** Vite's proxy entries (checked during plan review on 2026-11-27, `packages/vite/src/node/server/middlewares/proxy.ts` on Vite's `main` branch). Line 105: `if (typeof opts === 'string') { opts = { target: opts, changeOrigin: true } }`; line 88: a plain key matches with `return (url) => url.startsWith(context)`. The middleware never assigns to an entry's options object. The SP7 plan's author observed the consequence in a probe (E7-12): with a string target the backend saw the backend's own address as `Host`, so a URL it built from the request pointed at the backend's port, and with `changeOrigin: false` it pointed at Vite's.
