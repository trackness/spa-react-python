# SP3 — Frontend and local development: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md), which defines the D0-xx decisions used here. **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** FE-01–FE-18, FE-20–FE-38, FE-40, FE-61–FE-64, CI-09–CI-13, RI-03, RI-04.
- **Depends on:**
  - SP1: `template/`, sentinels, `task verify`.
  - SP2: `create_app()`, the OpenAPI schema with clean operation IDs (D2-05), Problem Details with the `errors` extension (D2-04), `GET /healthz`, the `owners` example, `python -m app.launcher` (D2-03), `backend:setup` and the backend checks (D2-14).
- **Delivers:** the React SPA, the generated client, frontend tooling and checks, the contract tests, `task setup`, `task dev`, the application README and `AGENTS.md.tmpl`.

## 1. Intent

A contributor clones a generated project, runs `task setup` and `task dev`, and sees the project's name with "API connected" within a minute. The SPA talks to FastAPI only through a client generated from the backend's own OpenAPI schema. The browser checks input with the same rules (Zod), while the backend stays the authority. Every frontend check that CI will run is a `task` the contributor can run locally.

## 2. Goals, non-goals, anti-goals

- **Goals:**
  - The units in §8.
  - One definition of each frontend command, shared by Task, CI and the Dockerfile.
  - Contract tests that exercise the real FastAPI application through the generated client.
- **Non-goals:**
  - Application UI beyond the home page and the shared pending, error and not-found components. The nested form and the mutation fixture are test-only (FE-08, FE-10).
  - Frontend telemetry, which is SP5.
  - Authenticated routes, which are SP7.
- **Anti-goals:**
  - Hand-written fetch calls to the backend.
  - Hand-edited generated files.
  - A type check that can pass against a stale route tree.
  - Contract tests that mock the backend.
  - Dev-server shutdown that leaves orphaned processes.

## 3. Constraints

The units in §8. The umbrella units IN-01, IC-01–IC-07 and CI-14. Node.js 26 LTS, TypeScript 7 with TypeScript 6 beside it, pnpm.

## 4. Approaches

| Decision | Options considered | Picked (my call) and why |
|---|---|---|
| Where contract tests run | (a) Vitest Browser Mode, with origin-relative requests proxied by the project's Vite `server.proxy` to a real backend that `globalSetup` starts. (b) Playwright against `task dev`. (c) A Node-only test with mocked HTTP. | **(a).** The nested-validation fixture is a form rendered only in tests (FE-08), which Playwright cannot reach in a shipped app. Mocks would not be a contract (FE-07). A spike proved the proxy and `globalSetup` path (E3-15). |
| Generated client HTTP layer | Hey API's Fetch client (default), or Axios, ofetch or ky. | **Fetch.** It is Hey API's default (E3-02), adds no dependency, and SP5's browser fetch instrumentation covers it. |
| Route-tree freshness before type check | (a) Run `tsr generate` (TanStack Router CLI) before `tsc -b`. (b) Rely on the committed tree. (c) Run `vite build` first. | **(a).** (b) can be stale. (c) would build before the type check, against FE-63. The FAQ's advice to commit the tree is still followed (E3-07). TanStack says to use the CLI only without a supported bundler; generation here comes from the Vite plugin, and the CLI is a project-specific pre-check that FE-22 requires (IC-03). |
| Running both dev servers | (a) Two concurrent Task `deps`. (b) A custom Python process supervisor. | **(a).** Task runs `deps` concurrently and waits for them on Ctrl-C. The terminal delivers SIGINT to the whole foreground process group, so Vite and the Uvicorn reloader both receive it (E3-10, E3-11). A supervisor would be code nobody needs. |

## 5. Design

**D3-01 Toolchain declarations.** `frontend/package.json` declares the toolchain:
- **Node.js:** exactly one version in `devEngines.runtime` (FE-01, FE-02).
- **pnpm:** exactly one version in `devEngines.packageManager` with `"onFail": "ignore"` (FE-04).
- **TypeScript:** TypeScript 6 as `typescript` (for typescript-eslint and Hey API), and TypeScript 7 aliased as `typescript7`, following the TypeScript team's side-by-side instructions (FE-03). The type-check script invokes TypeScript 7's compiler from the `typescript7` alias.

**D3-02 One definition per command.** `package.json` scripts are the single definition of each frontend command. The frontend Taskfile tasks call `pnpm run <script>`, and the Dockerfile frontend stage (SP4) calls `pnpm run build`.

| Script | Runs |
|---|---|
| `typecheck` | `tsr generate`, then `tsc -b` with TypeScript 7 (D3-03) |
| `build` | `typecheck`, then `vite build` (FE-23, FE-63) |
| `lint` | `tsr generate`, then `eslint .`, because type-aware lint also reads the route tree (FE-22) |
| `format` | `prettier --write .` |
| `format:check` | `prettier --check .` |
| `test` | `vitest run --coverage`: both projects, with informational line and branch coverage (FE-25, FE-29) |
| `e2e` | `playwright test` |

The suites run once, with coverage, both locally and in CI, so no separate coverage run repeats them. The README and `AGENTS.md` give the exact command FE-25 names, `pnpm exec vitest run --coverage`, which is what `test` runs.

**D3-03 Route tree.**
- **Plugin order:** TanStack Router's Vite plugin `tanstackRouter` from `@tanstack/router-plugin/vite` comes before `@vitejs/plugin-react` (E3-05).
- **Generation and commit:** the plugin generates `src/routeTree.gen.ts` during `vite` dev and build (FE-34), and the file is committed (E3-06, E3-07).
- **Exclusions:** the file is excluded from ESLint, Prettier and coverage.
- **Type-check order:** `typecheck` runs `tsr generate` from `@tanstack/router-cli` with the same defaults before `tsc -b`, so the check never depends on whether Vite has run (FE-22).

**D3-04 Generated client.** `frontend/openapi-ts.config.ts` uses `defineConfig`:
- `input` is `./openapi.json`.
- `output` is `src/client`, with the output path overridable by an environment variable for the freshness check (D3-05).
- The plugins are `@hey-api/client-fetch`, `@hey-api/typescript`, `@hey-api/sdk`, `@tanstack/react-query` and `zod` (E3-01, E3-02).
- The SDK `validator` stays at its default, which is off (FE-09, E3-03). The SDK therefore sends what it is given, and FastAPI stays the validator of record (FE-17).
- `output.clean` keeps its default of `true`, so regeneration removes stale files (E3-04).

`openapi.json` and everything under `src/client/` are committed (FE-05) and excluded from ESLint, Prettier and coverage. Application code imports only from `src/client`, using SDK functions, `*Options()`, `*QueryKey()`, `*Mutation()` and `z*` schemas (FE-06, FE-14). Requests use origin-relative URLs in every environment (FE-64).

**D3-05 `task api:generate` and `task check:api`.** Both are root-level tasks.
- **`api:generate`** (FE-11) has a `desc`. It runs without a server:
  1. `uv run python -m app.openapi ../frontend/openapi.json`, run in `backend/`, writes `create_app().openapi()` as indented JSON with `ensure_ascii=False` and a trailing newline (E3-18). Non-ASCII project names therefore stay readable and byte-stable. SP3 adds this module to `backend/app/openapi.py`.
  2. `pnpm exec openapi-ts` in `frontend/` regenerates the client.
- **`check:api`** (FE-13) writes the schema and client into a temporary directory, using the same two steps with output paths overridden. It then runs `git diff --no-index --exit-code` against the committed `openapi.json` and `src/client/`. That command compares two filesystem paths, reports added, removed and changed files, and exits 1 on any difference (E3-17).
- **Settings independence:** the OpenAPI schema must not depend on runtime settings. Every route is registered whatever the configuration, and routes that are not API (D0-07) are excluded from the schema. The exported file is therefore identical on every machine.

**D3-06 Application bootstrap.**
- **`src/main.tsx`** creates one `QueryClient` with TanStack Query's defaults and creates the router with `context: { queryClient }` and the generated route tree, then renders `RouterProvider` inside `QueryClientProvider`. It is the integration point for SP5 (telemetry initialization before the app, and React's root error options) and SP7 (the session guard, passed as the query caches' global callbacks, and the CSRF hook, D7-03, D7-05).
- **`src/project.ts`** exports `projectName = "SPA Template App"`, the sentinel display name. `index.html`'s `<title>` uses the same sentinel.
  - Both files are listed in `.prettierignore`. Prettier would reflow a long name, and `frontend:format:check` would then fail in a generated project (D0-04; reproduced with Prettier 3.10.1 at names over 50 characters).
  - Tests import `projectName` instead of repeating the name.

**D3-07 Router-wide feedback and recovery.** `createRouter` sets three defaults (FE-35, FE-36). It keeps `defaultPendingMs` (1000) and `defaultPendingMinMs` (500) unchanged (E3-08).
- **`defaultPendingComponent`:** a "Loading…" indicator in an element with `role="status"`.
- **`defaultErrorComponent`:** a fixed, safe message (no error details) and a "Try again" `<button>`. The component follows TanStack's documented Query pattern (E3-09, FE-37):
  - On mount, it calls `useQueryErrorResetBoundary().reset()` in an effect.
  - The button calls `router.invalidate()`.
- **`defaultNotFoundComponent`:** a "Page not found" message with a `<Link to="/">`.

All three use semantic elements, and status changes are announced through `role="status"` (FE-38). SP5 reports the errors these boundaries catch through React's root error options in `src/main.tsx`, so the error component imports nothing from telemetry (FE-39, D5-06).

**D3-08 Home page (`src/routes/index.tsx`).**
- **Title:** an `<h1>` showing `projectName`, rendered on first paint without waiting for any request (FE-31).
- **Status:** `useQuery(healthzOptions())` calls `GET /healthz` through the generated options and client (FE-32), with Query's defaults retained. A `role="status"` element shows the exact copy:
  - `Connecting to API…` while pending (U+2026);
  - `API connected` on success;
  - `Couldn’t reach the API` on error (U+2019).

  The status describes browser-to-API connectivity only (FE-33). The home route has no loader, so the name never waits on the API.

**D3-09 Forms, browser validation and server errors.**
- **Components:** shadcn/ui is initialized with its documented Vite and Tailwind CSS setup. Components are added with its CLI as needed and are committed under `src/components/ui/` (FE-15).
  - FE-15's "documented setup" is read as shadcn/ui's Vite guide minus the options that TypeScript 7 (FE-03) and the selected Vite reject (E3-20, E3-27): `paths` without `baseUrl`, which TypeScript 7 rejects with TS5102, and `import.meta.dirname` in place of `__dirname` in `vite.config.ts`, which Vite's native config loader does not support (E3-23). Nothing else changes.
- **Forms:** nontrivial forms use TanStack Form with shadcn's documented field integration (FE-30).
- **Client validation:** form validators reuse the generated `z*` schemas where they match, composing form-only rules locally (FE-16).
- **Server errors:** a shared helper converts each Problem Details `errors[]` entry (D2-04) into a TanStack Form field error. The entry's JSON Pointer, `#/pets/0/lives` for example, becomes the field name `pets[0].lives`. FastAPI's message appears on that field (FE-08, FE-17).
- **Search parameters:** no baseline SPA route reads URL search parameters; SP7's login return path is carried by the backend. `AGENTS.md.tmpl` states the rule: any route that reads search parameters validates them with a Zod schema through the router's `validateSearch` (FE-16).

**D3-10 Vitest projects and contract tests.** `vitest.config.ts` defines exactly two test projects (FE-27).
- **`unit`** runs in the Node environment, for pure modules such as the pointer-to-field conversion.
- **`browser`** runs in Browser Mode with `@vitest/browser-playwright` (Chromium) and `vitest-browser-react`. It follows Vitest's React setup, rendering, `userEvent` interactions and retrying `expect.element` assertions (FE-28). It contains:
  - **Component tests:** the home page (Connecting, connected and failed states; Query integration, FE-10), and the router feedback tests (FE-40: loading feedback past the default pending delay, an unknown route showing not-found with a home link, and recovery after a loader fails once then succeeds when "Try again" is pressed).
  - **Contract tests (`*.contract.test.tsx`):**
    - FE-07: `createOwner` then `listOwners` through the generated SDK, asserting typed fields.
    - FE-08: a test-only `PetsForm` fixture. With client validators on, the generated `zOwnerCreate` rejects `lives: 10` before submission. With them off, FastAPI's message appears on the `pets[0].lives` input.
    - FE-10: a test-only mutation fixture. `createOwnerMutation()` with `onSuccess` invalidating `listOwnersQueryKey()` makes a rendered list refetch and show the new owner.
- **Backend for the browser project:**
  - The browser project's own `server.proxy` sends `/api` and `/healthz` to a backend URL chosen when the configuration loads.
  - When `API_BASE_URL` is unset, the project's `globalSetup` starts `python -m app.launcher` with `uv run` on that port, against a temporary migrated database, with `PYTHON_DOTENV_DISABLED=1` so that a developer's `backend/.env` stays out (D0-08). It waits for `/healthz`, passes the URL to tests with `provide`, and stops the process in teardown.
  - When `API_BASE_URL` is set, it targets that instance instead. SP4 uses this for packaged contract verification (CI-07).
  - A spike confirmed both mechanisms (E3-15).

Both projects run through `pnpm run test`, which is `vitest run --coverage`, inside `task check` (FE-29).
- **Headless:** `browser.headless` is set to `true` explicitly. Vitest's default follows `process.env.CI` (E3-14), and FE-29 asks for headless runs in local setup too, including Linux hosts without a display.
- **Browsers:** `task setup` installs the Chromium build Playwright needs (D3-14).
- **Packaged runs:** SP4's packaged run selects only the `*.contract.test.tsx` files inside `browser`, so component tests never re-run per architecture (PC-36).

**D3-11 Playwright suite.**
- **Configuration:** `playwright.config.ts` takes `baseURL` from `BASE_URL`, defaulting to the dev URL `http://localhost:5173`, so the suite can target any running instance (FE-18). Tests live in `e2e/`, written in TypeScript.
- **SP3 ships `e2e/first-run.spec.ts`:** opening `/` shows the project name, then `API connected` (CI-12).
- **Packaged project:** SP4 adds the `packaged` project and its checks (FE-19).

**D3-12 Lint, format and coverage.**
- **ESLint:** `eslint.config.js` uses flat config with typescript-eslint's type-aware configuration (project service), `eslint-plugin-react-hooks` and `@tanstack/eslint-plugin-query`. It ignores `src/client/**`, `src/routeTree.gen.ts`, `dist/` and coverage output (FE-24).
- **Prettier:** formats everything else, with the same ignores in `.prettierignore` (FE-20).
- **Coverage:** uses `@vitest/coverage-v8` with line and branch coverage over `src/**`. It excludes `src/client/**`, `src/routeTree.gen.ts` and test files, and sets no thresholds, so it is informational (FE-25, FE-26).
- **TypeScript:** `tsconfig.json` uses project references (`tsconfig.app.json`, `tsconfig.node.json` for tooling configuration, and `tsconfig.test.json` for unit, browser and e2e tests), all with `strict: true`, so `tsc -b` covers the application, generated API consumers, tests and tooling configuration (FE-21).

**D3-13 Vite and the development servers.**
- **`vite.config.ts`:** uses `tanstackRouter` (before React), `@vitejs/plugin-react` and Tailwind CSS's Vite plugin (FE-62, FE-34). It sets `server.port` from `FRONTEND_PORT` (default 5173) and `server.strictPort: true`, so the printed URL is always the real one (E3-13). It proxies `/api` and `/healthz` to `http://127.0.0.1:${PORT}`, where `PORT` is the variable the backend's setting reads (default 8000), read from the environment only, like every other reader of the configuration (FE-64, D0-08). `backend/.env` reaches only the backend's own process, so the README says to set `PORT` in the environment to move both. SP5 and SP7 add their own proxy entries (D0-07).
- **`frontend:dev`** prints `Open http://localhost:<FRONTEND_PORT>` and then runs Vite with hot module replacement.
- **`backend:dev`** runs `python -m app.launcher --reload` (D2-03).
- **Root `dev`** (FE-61, CI-10):
  - It depends on `setup:if-needed`, an internal task that runs `setup` only when its inputs are newer than its marker, using Task's `sources`/`generates`.
  - It then runs `backend:dev` and `frontend:dev` as concurrent `deps`.
  - The scheduler starts and stops with the application lifespan (SP6).
- **Ctrl-C** (CI-11):
  - The terminal sends SIGINT to the whole foreground process group (E3-11).
  - Vite exits.
  - Uvicorn's reloader terminates its worker, which runs lifespan shutdown (E3-12).
  - Task waits for both.

**D3-14 `task setup`, `task check` and the dev-workflow check.**
- **`setup`** (CI-09) runs `backend:setup`, which runs `uv sync --locked` and `alembic upgrade head` on the local SQLite file. It then runs `frontend:setup`: `pnpm install --frozen-lockfile`, followed by `pnpm exec playwright install chromium` (E3-14). On Linux the README documents `pnpm exec playwright install-deps` for system libraries. Neither step starts a server.
- **`check`** runs `backend:check` (SP2) plus the frontend and cross-cutting checks below, in that order:
  1. `frontend:lint`, `frontend:format:check`, `frontend:types` (`pnpm run typecheck`) and `frontend:test`.
  2. `check:api` (D3-05).
  3. `check:dev`.

  The root Taskfile exposes `setup`, `dev` and the checks (CI-13), each with a `desc` (CI-14).
- **`check:dev`** verifies IC-01's development server startup and shutdown, plus CI-10, CI-11 and CI-12, on the contributor's operating system. It is a pytest module, `backend/tests/workflow/test_dev.py`, which is excluded from `backend:test` by marker. The test:
  1. Starts `task dev` in a new process group, with `PORT` and `FRONTEND_PORT` set to free ports, so it can run beside a developer's own `task dev`, and with `PYTHON_DOTENV_DISABLED=1`, so a developer's `backend/.env` stays out (D0-08).
  2. Waits for the printed URL and for `/healthz` through the Vite proxy.
  3. Runs `pnpm exec playwright test e2e/first-run.spec.ts` against it.
  4. Sends SIGINT to the process group.
  5. Asserts that every process exits within the shutdown budget (D0-10), that its two ports are free afterwards, and that Uvicorn logged that application shutdown completed.

  SP6 adds an assertion that the scheduler shut down.

**D3-15 Application README and AGENTS.md.**
- **`template/README.md`** (RI-03):
  - Identifies the application by its sentinel display name.
  - Lists the prerequisites: git, Task, uv, pnpm at the exact `devEngines.packageManager` version, and Docker for image checks. Node.js arrives through pnpm.
  - Covers `task setup`, `task dev` and the first-page connectivity check (open the URL, see the name and "API connected").
  - Covers `task check` and `task --list`, the Linux browser dependencies, and how to update the Node.js, pnpm and TypeScript alias versions by hand (a pointer kept for SP8's CI-19 text).
  - Later sub-projects add their own sections.
- **`template/AGENTS.md.tmpl`** (RI-04, FE-12):
  - Names the Taskfile as the entry point (`task --list`).
  - Instructs: after changing API routes, request or response models, or anything else that affects OpenAPI, run `task api:generate` before adapting or checking frontend consumers. Review the generated changes, and commit the schema and client in the same commit as the API change. Run `task check`. Never edit `openapi.json`, `src/client/` or `src/routeTree.gen.ts` by hand. Generation neither stages nor commits.
  - States the search-parameter rule (D3-09).

**D3-16 Notices.** `THIRD-PARTY-NOTICES` gains shadcn/ui's MIT copyright and permission notice ("Copyright (c) 2023 shadcn", E3-16), because its component source is copied into `src/components/ui/`.

## 6. Interfaces

- **Produces:**
  - `pnpm run build` (type check first) for SP4.
  - The `browser` Vitest project, which honours `API_BASE_URL`, used by SP4 and SP8 for packaged contract verification.
  - `playwright.config.ts` with `BASE_URL` and the `e2e/` directory, which SP4 extends with a `packaged` project.
  - The root tasks `setup`, `dev`, `check`, `check:api`, `check:dev` and `api:generate`, plus the frontend tasks `frontend:{setup,dev,lint,format,format:check,types,test,e2e}`.
  - `src/main.tsx` and `src/router.tsx` as integration points for SP5 and SP7.
  - The server-error-to-field helper.
- **Consumes:** the SP2 items listed in the header.

## 7. Verification

| Check | Proves |
|---|---|
| `check:dev` passes, and `first-run.spec.ts` shows the name and "API connected" from a fresh `task verify` application with no identity-provider settings | FE-31–FE-33 (copy also asserted in component tests), FE-61, FE-64, CI-09–CI-12, IC-01 (local operating system) |
| `browser` contract tests | FE-05–FE-10, FE-16, FE-17 |
| `browser` router and home tests | FE-14, FE-35–FE-38, FE-40 |
| `check:api` fails when one generated file is deleted, when an extra file is added, or when the schema changes, and passes on a fresh application | FE-11, FE-13 |
| `frontend:types`, run from a fresh `task verify` application whose route tree was deleted, passes, and the regenerated tree matches the committed one | FE-21–FE-23, FE-34, FE-63 |
| `frontend:lint` and `frontend:format:check` pass, and a seeded rule violation in a throwaway branch fails each | FE-20, FE-24 |
| `pnpm exec vitest run --coverage` reports line and branch coverage, with `src/client` and the route tree absent from the report | FE-25–FE-29 |
| `task --list` shows `setup`, `dev`, `check`, `api:generate` and the granular tasks, each with a description | CI-13, CI-14 |
| Review: `package.json` declarations, `vite.config.ts` plugins, shadcn setup, README and `AGENTS.md.tmpl` content | FE-01–FE-04, FE-15, FE-18, FE-30, FE-62, RI-03, RI-04, FE-12 |

CI-10 and CI-11 (the scheduler) are finished by SP6, and CI-12 and FE-35 (authentication) by SP7. SP3's handoff marks those parts outstanding (D0-11).

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-01 | Toolchain | Node.js | Runtime | Use Node.js 26 LTS for local frontend development, CI and the frontend image build stage. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-02 | Toolchain | Node.js | Version pin | Declare one exact Node.js version in `devEngines.runtime` in `frontend/package.json`, pnpm's documented runtime declaration, which pnpm records in its lockfile. Local development and the frontend image build stage get Node from it through pnpm (a full, non-production install), and CI gets it through `actions/setup-node`, which reads `devEngines.runtime`. Change the version everywhere by updating that one declaration. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-03 | Toolchain | TypeScript | Version | Use TypeScript 7 for type checking and builds. Where a required tool needs the TypeScript compiler API that TypeScript 7.0 does not provide (typescript-eslint, Hey API), install TypeScript 6 beside it using the TypeScript team's documented side-by-side setup, with TypeScript 7 aliased as `typescript7`, because `@typescript/native` collides with typescript-eslint's optional peer. Remove TypeScript 6 once stable releases of those tools support TypeScript 7. | [TypeScript 7.0 announcement](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) |
| FE-04 | Dependencies | pnpm |  | Use pnpm and commit `pnpm-lock.yaml`. Use `pnpm install --frozen-lockfile` in CI and the production image build. Declare one exact pnpm version in `devEngines.packageManager` in `frontend/package.json` with `"onFail": "ignore"`, so `pnpm-lock.yaml` stays a single YAML document: with any other `onFail` value pnpm writes a leading boot document, GitHub's dependency graph then does not detect the dependencies in `pnpm-lock.yaml`, and Dependabot alerts and security updates are not created for them. | [pnpm install](https://pnpm.io/cli/install) · [pnpm version declaration](https://pnpm.io/package_json#devenginespackagemanager) · [pnpm lockfile documents](https://pnpm.io/lockfile#when-a-lockfile-has-two-documents) · [Dependabot pnpm support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories#pnpm) |
| FE-05 | API | Generated client | Generated artifacts | Generate TypeScript types, SDK functions, TanStack Query keys and query/mutation options, and Zod schemas from FastAPI’s OpenAPI schema using Hey API (`@hey-api/openapi-ts`) and its documented plugins. Commit the exported OpenAPI schema and all generated client artifacts. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-06 | API | Generated client | Application usage | Use the generated client for the React application’s backend API calls. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-07 | API | Generated client | Success contract test | In a contract test, call FastAPI through the generated client and check a typed success response. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-08 | API | Generated client | Nested validation contract test | In the nested validation contract test, submit invalid nested input and verify that the form displays FastAPI’s validation message on the input that failed. For example, if a Pydantic error location is `["body", "pets", 0, "cat", "lives"]` and `cat` identifies a union branch, the error belongs to `pets[0].lives`. This is a test fixture. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [TanStack Query integration](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Zod integration](https://heyapi.dev/docs/openapi/typescript/plugins/zod) |
| FE-09 | API | Generated client | Library composition | Compose the generated SDK, TanStack Query helpers and Zod schemas directly with the documented library APIs. Retain Hey API’s default SDK runtime-validation behaviour. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-10 | API | Generated client | Integration verification | Verify Query integration through the existing health-page call and generated Zod validation through the nested-form contract fixture, while retaining its separate check of FastAPI’s field-validation response. Add a focused test fixture covering a mutation and application-specific cache invalidation using generated query keys. | [Hey API Query plugin](https://heyapi.dev/docs/openapi/typescript/plugins/tanstack-query) · [Hey API Zod plugin](https://heyapi.dev/docs/openapi/typescript/plugins/zod) · [SDK validation](https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [Mutation invalidation](https://tanstack.com/query/latest/docs/framework/react/guides/invalidations-from-mutations) |
| FE-11 | API | Generated client | Generation command | Ship `task api:generate`, runnable from the generated repository root. It exports the OpenAPI schema from the current local FastAPI application without requiring a running server, then runs Hey API against that exported file to regenerate all client artifacts, including Query helpers and Zod schemas. Give the task a description visible through `task --list`. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |
| FE-12 | API | Generated client | Agent workflow | In `template/AGENTS.md.tmpl`, instruct the consuming project’s agent to run this command after changing API routes, request/response models or other OpenAPI-affecting code, before adapting or checking frontend consumers; review the generated changes, include the changed schema and client in the same commit as the API change, and run the project checks. Do not manually edit generated outputs. Generation does not stage or commit files. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |
| FE-13 | API | Generated client | Freshness verification | The required freshness check regenerates the schema and all client artifacts and fails when committed outputs differ, including added or removed generated files. | [FastAPI SDK generation](https://fastapi.tiangolo.com/advanced/generate-clients/) · [Hey API input](https://heyapi.dev/docs/openapi/typescript/configuration/input) · [Task guide](https://taskfile.dev/docs/guide/) |
| FE-14 | Data | Server state |  | Use TanStack Query to manage shared server data in React, consuming Hey API’s generated query keys and query/mutation options. Where navigation benefits from preloading, have TanStack Router loaders preload the same generated query options, with any application-specific options composed alongside them, that components consume. | [Query options](https://tanstack.com/query/latest/docs/framework/react/guides/query-options) · [Router integration](https://tanstack.com/router/latest/docs/guide/external-data-loading) |
| FE-15 | UI | Components |  | Use shadcn/ui with its documented Tailwind CSS and Vite setup. Add components as needed and follow the documented TanStack Form integration for form controls and validation feedback. | [Vite setup](https://ui.shadcn.com/docs/installation/vite) · [TanStack Form integration](https://ui.shadcn.com/docs/forms/tanstack-form) |
| FE-16 | Validation | Browser input | Schema composition | Use Zod as the default runtime validator for browser input, including form values and URL search parameters. Reuse generated Zod schemas where they match the input contract, composing form-specific rules and transformations locally through the documented TanStack Form integration. | [Zod](https://zod.dev/) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [TanStack Router search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params) |
| FE-17 | Validation | Browser input | Server authority | FastAPI remains authoritative for request validation. | [Zod](https://zod.dev/) · [TanStack Form validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) · [TanStack Router search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params) |
| FE-18 | Testing | Playwright | Runner configuration | Use Playwright Test in TypeScript with a configurable `baseURL` so the suite can target any running application instance. | [Playwright base URL and web server](https://playwright.dev/docs/test-webserver) |
| FE-20 | Quality | Formatting |  | Use Prettier to format frontend source files. | [Prettier installation and usage](https://prettier.io/docs/install) |
| FE-21 | Quality | Type checking | Configuration and scope | Use TypeScript with `strict` enabled and Vite-compatible project configuration. Provide a type-check command using `tsc -b`, covering application code, generated API consumers, tests and tooling configuration. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-22 | Quality | Type checking | Route generation order | Ensure route-tree generation completes before checking code that imports it. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-23 | Quality | Type checking | Build and check integration | Include type checking in local project checks and CI, and require it to pass before accepting the production frontend build. Verify the workflow from a clean checkout. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-24 | Quality | Linting |  | Run ESLint with typescript-eslint, React’s `eslint-plugin-react-hooks` and `@tanstack/eslint-plugin-query` to check TypeScript with type-aware rules, React Hooks usage and TanStack Query usage. | [Type-aware linting](https://typescript-eslint.io/getting-started/typed-linting/) · [React Hooks rules](https://react.dev/reference/eslint-plugin-react-hooks) · [TanStack Query rules](https://tanstack.com/query/latest/docs/eslint/eslint-plugin-query) |
| FE-25 | Testing | Coverage | Measurement command | Provide informational line and branch coverage for frontend application code using Vitest and `@vitest/coverage-v8`. From the frontend directory, run `pnpm exec vitest run --coverage`. | [Vitest coverage](https://vitest.dev/guide/coverage.html) |
| FE-26 | Testing | Coverage | Generated exclusions | Exclude the generated API client and route tree. | [Vitest coverage](https://vitest.dev/guide/coverage.html) |
| FE-27 | Testing | Vitest | Test projects | Use Vitest test projects for frontend unit tests in the Node environment and React component tests in Browser Mode with `@vitest/browser-playwright` and `vitest-browser-react`. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-28 | Testing | Vitest | Component conventions and example | Follow Vitest’s documented React setup, rendering, browser interactions and retrying DOM assertions. Ship the configuration and a representative component test exercising user-visible behaviour. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-29 | Testing | Vitest | Local and CI execution | Include the required browser installation and headless execution in documented local setup and CI, and run both test projects through the agreed project checks and coverage command. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| FE-30 | UI | Forms |  | Use TanStack Form for nontrivial React forms. | [React form composition](https://tanstack.com/form/latest/docs/framework/react/guides/form-composition) · [Form and field validation](https://tanstack.com/form/latest/docs/framework/react/guides/validation) |
| FE-31 | UI | Home page | Project identity | At `/`, show the generated project’s name immediately. |  |
| FE-32 | UI | Home page | API request | Call FastAPI’s `GET /healthz` through TanStack Query using the generated query options and TypeScript client. |  |
| FE-33 | UI | Home page | Connectivity feedback | Show “Connecting to API…” while waiting, “API connected” after success and “Couldn’t reach the API” on failure. This status describes browser-to-API connectivity only. |  |
| FE-34 | Routing | TanStack Router | File-based route generation | Use TanStack Router with its Vite plugin and file-based routes. Generate the route tree as part of the Vite development and build workflow. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |
| FE-35 | Routing | TanStack Router | Application integration | Integrate the shared navigation feedback, recovery and authenticated-navigation requirements below. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |
| FE-36 | Routing | Navigation | Shared feedback | Configure shared pending, error and not-found components through TanStack Router’s documented APIs. Provide a simple loading indication, a safe error message with recovery, and a not-found message with a home link. Retain the router’s default pending timings. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-37 | Routing | Navigation | Query recovery | Coordinate route recovery with TanStack Query’s documented error-reset behaviour where applicable. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-38 | Routing | Navigation | Accessibility | Use semantic buttons and links and accessible status announcements. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-40 | Routing | Navigation | Verification | Test loading feedback, unknown routes and successful recovery after a transient failure. | [Router loading and error handling](https://tanstack.com/router/latest/docs/guide/data-loading) · [Not-found handling](https://tanstack.com/router/latest/docs/guide/not-found-errors) · [Router/Query error recovery](https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query) · [Accessible status messages](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) |
| FE-61 | Development | Servers | Local execution | Run the Vite dev server and the FastAPI application served by Uvicorn directly on the development host, with Vite hot module replacement and Uvicorn reload. | [Vite dev server](https://vite.dev/config/server-options.html) · [Uvicorn development settings](https://uvicorn.dev/settings/#development) |
| FE-62 | Build | Vite | Development and build | Use Vite with `@vitejs/plugin-react` to serve the React SPA during development and build its static assets for production. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| FE-63 | Build | Vite | Type-check prerequisite | Accept the production frontend build only after the Frontend type checking workflow passes with the generated route tree available. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| FE-64 | Build | Vite | API proxy | Proxy development API requests, including `GET /healthz`, to FastAPI so the SPA uses origin-relative API URLs in both environments. | [React plugin](https://vite.dev/plugins/#vitejs-plugin-react) · [Development proxy](https://vite.dev/config/server-options.html#server-proxy) · [Production build](https://vite.dev/guide/build.html) |
| CI-09 | Development | Contributor startup | Setup | From the generated repo root with the README’s toolchain prerequisites installed, `task setup` prepares project dependencies and the local application SQLite schema without starting servers. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-10 | Development | Contributor startup | Development processes | `task dev` performs the same preparation as needed, starts Vite and Uvicorn with reload, with the scheduler managed by the application lifespan, and prints the browser URL. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-11 | Development | Contributor startup | Process shutdown | Ctrl-C stops Vite and Uvicorn and cleans up the scheduler through application lifespan. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-12 | Development | Contributor startup | First-run verification | From a fresh clone without identity-provider configuration, opening the URL shows the project name and a successful API connection. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-13 | Development | Taskfile | Public command surface | Ship a root `Taskfile.yml` in each generated project. Expose the contributor commands (`task setup` and `task dev`) and project checks through the Taskfile. | [Task guide](https://taskfile.dev/docs/guide/) |
| RI-03 | Repository instructions | Application | README | Identify the application. Explain prerequisites, setup, startup, configuration and essential operation using the implemented commands. Include the first-page API connectivity check. |  |
| RI-04 | Repository instructions | Application | AGENTS.md | Identify this application’s Taskfile as the entry point for development and verification commands, discoverable through `task --list`. Include the API-regeneration instructions specified under Frontend → API → Generated client → Agent workflow. | [Task](https://taskfile.dev/docs/guide/) |

## 9. Evidence

Each entry was checked on 2026-11-26. Each document source was read at its release tag.

- **E3-01** Hey API configuration (`@hey-api/openapi-ts` 0.99.0, `web/src/content/docs/docs/openapi/typescript/configuration*.mdx` at tag `@hey-api/openapi-ts@0.99.0`). Quotes: `import { defineConfig } from '@hey-api/openapi-ts';`; "The input can be a string path, URL, [API registry], an object containing any of these, or an object representing an OpenAPI specification."; "Output can be a path to the destination folder or an object containing the destination folder path and optional settings."
- **E3-02** Plugin identifiers, from the same tag. Quotes: "add `@hey-api/client-fetch` to your plugins … This step is optional because Fetch is the default client."; "add `@hey-api/sdk` to your plugins"; "add `@hey-api/typescript` to your plugins"; `'@tanstack/react-query',`; and "add `zod` to your plugins".
- **E3-03** SDK validation is off by default (https://heyapi.dev/docs/openapi/typescript/plugins/sdk#validators, 0.99.0). Quote: "Validating data at runtime comes with a performance cost, which is why it's not enabled by default. To enable validation, set `validator` to `zod` or one of the available validator plugins."
- **E3-04** Output cleaning (0.99.0 `output.mdx`; source `packages/openapi-ts/src/config/output/config.ts` reads `clean: true,`). Quote: "By default, you can't keep custom files in the `path` folder because it's emptied on every run." Example output (repo `examples/openapi-ts-tanstack-react-query/src/client/`): `@tanstack/react-query.gen.ts`, `client.gen.ts`, `client/`, `core/`, `index.ts`, `sdk.gen.ts`, `types.gen.ts`.
- **E3-05** TanStack Router Vite plugin (`docs/router/installation/with-vite.md` at `@tanstack/react-router@1.170.46`). Quotes: `import { tanstackRouter } from '@tanstack/router-plugin/vite'`; "Please make sure that '@tanstack/router-plugin' is passed before '@vitejs/plugin-react'".
- **E3-06** Route tree file and CLI, from the same tag. Quotes: `"generatedRouteTree": "./src/routeTree.gen.ts",`; "To use file-based routing with the TanStack Router CLI, you'll need to install the `@tanstack/router-cli` package."; `"generate-routes": "tsr generate",`; "You should only use the TanStack Router CLI if you are not using a supported bundler." npm reports `@tanstack/router-cli` 1.168.0 with bin `tsr`.
- **E3-07** Committing and ignoring the route tree (`docs/router/faq.md` and `with-vite.md`, same tag). Quotes: "You should commit this file into git so that other developers can use it to build your application."; "If your project is configured to use a linter and/or formatter, you may want to ignore the generated route tree file."
- **E3-08** Router defaults (`docs/router/api/router/RouterOptionsType.md`, same tag; source `packages/router-core/src/router.ts` reads `defaultPendingMs: 1000,` / `defaultPendingMinMs: 500,`). The document lists `defaultErrorComponent` "Defaults to `ErrorComponent`", `defaultNotFoundComponent` "Defaults to `NotFound`", and `defaultPendingMs` / `defaultPendingMinMs` "Defaults to `1000`" / "Defaults to `500`".
- **E3-09** Router and Query error recovery (https://tanstack.com/router/latest/docs/guide/external-data-loading#error-handling-with-tanstack-query, same tag). Quote: "This can be done by using the `reset` function provided by the `useQueryErrorResetBoundary` hook. You can invoke this function in an effect as soon as the error component mounts." The example calls `router.invalidate()` from its retry button.
- **E3-10** Task (go-task v3.54.0, `website/src/latest/docs/...`). Quotes:
  - "`--list` shows tasks with descriptions. Use `--list-all` to include tasks without descriptions; [internal tasks] remain hidden."
  - "Set `internal: true` on a helper that should only be called by other tasks."
  - "Dependencies run concurrently by default."
  - "The `docs` namespace comes from the include key, not the directory name."
  - "Everything after `--` is available in `.CLI_ARGS`".
  - The schema accepts "`"3"`, `3`, or any valid semver string".
- **E3-11** Task's handling of Ctrl-C (go-task v3.54.0 source; the prose documentation does not cover it). `signals.go`: "This function intercepts SIGINT and SIGTERM signals so the Task process is not killed immediately and processes running have time to do cleanup work." `const maxInterruptSignals = 3`, after which it reports "Forcing shutdown" and calls `os.Exit(1)`. `signals_test.go`: "When we have a running program in a shell and type CTRL-C, the tty driver will send a SIGINT signal to all the processes in the foreground process group". Task forwards no signal itself; children receive the terminal's SIGINT directly, and `runDeps` waits on its errgroup.
- **E3-12** Uvicorn reload shutdown (uvicorn 0.54.0 source, `supervisors/basereload.py` and `server.py`).
  - The reloader's signal handler sets `should_exit`. `shutdown()` then calls `self.process.terminate()` followed by `self.process.join()`. On POSIX, `terminate()` sends SIGTERM (Python multiprocessing documentation: "On POSIX this is done using the SIGTERM signal").
  - The worker's `handle_exit` sets `should_exit`, and the server then sends the lifespan shutdown event (`if not self.force_exit: await self.lifespan.shutdown()`).
  - A second Ctrl-C sets `force_exit`, which skips lifespan shutdown.
- **E3-13** Vite server options (vite 8.4.0, `docs/config/server-options.md`). Quotes: "**Default:** `5173`"; "Set to `true` to exit if port is already in use, instead of automatically trying the next available port."; "Any requests whose request path starts with that key will be proxied to the specified target."
- **E3-14** Vitest Browser Mode in CI (vitest 5.1.2 `docs/config/browser/headless.md`, `docs/guide/browser/visual-regression-testing.md`). Quotes: "**Default:** `process.env.CI`"; "If you are running Vitest in CI, it will be enabled by default."; "GitHub runners don't have browsers preinstalled." with `npx --no playwright install --with-deps --only-shell`. Vitest's browser initializer installs browsers with `playwright install --with-deps` (`packages/vitest/src/create/browser/creator.ts`).
- **E3-15** Browser Mode proxy and `globalSetup` (spike plus source).
  - **Spike (2026-11-26):** a throwaway project outside the repository. It used vitest 5.1.2, @vitest/browser-playwright 5.1.2, Playwright 1.65.1 and the Chromium headless shell.
    - `server.proxy: { '/api': 'http://127.0.0.1:43123' }` was set.
    - A `globalSetup` spawned a Node HTTP server and called `project.provide('serverPid', …)`.
    - A browser test ran `fetch('/api/ping')` and checked the server's JSON body and `inject('serverPid')`.
    - The run reported `✓ |chromium| proxy.test.ts > origin-relative fetch in Browser Mode reaches the proxied server` (1 passed).
  - **Source:** vitest v5.1.2 `packages/vitest/src/node/plugins/browserLoader.ts` uses `const server = await createViteServer(viteConfig)`, and vite 8.4.0 installs `proxyMiddleware` whenever `server.proxy` is set.
  - **Documentation:** `docs/config/globalsetup.md` says "you can pass down serializable data to tests via [`provide`] method and read them in your tests via `inject` imported from `vitest`". `docs/guide/projects.md` says "`globalSetup` is not inherited from the root config".
- **E3-16** shadcn/ui licence (https://github.com/shadcn-ui/ui/blob/main/LICENSE.md; the GitHub licence API reports SPDX `MIT`). Quotes: "MIT License"; "Copyright (c) 2023 shadcn".
- **E3-17** `git diff --no-index`, from git-diff(1) for git 2.54.0 (local manual page). Quotes: "This form is to compare the given two paths on the filesystem." … "This form implies `--exit-code`." and `--exit-code` "exits with 1 if there were differences and 0 means no differences".
- **E3-18** Exporting OpenAPI without a server (FastAPI 0.165.0, `docs/en/docs/how-to/extending-openapi.md`; fastapi-cli 0.0.34 `cli.py` defines only the `dev` and `run` commands). Quote: "A `FastAPI` application (instance) has an `.openapi()` method that is expected to return the OpenAPI schema."

E3-20, E3-21, E3-23 and E3-27 are the SP3 plan's entries, checked on 2026-11-27 with TypeScript 7.0.2 and `@typescript/typescript6` 6.0.2, pnpm 12.23.0, Vite 8.3.8 and shadcn 4.23.1. They are carried here because D3-09 and the umbrella's D0-12 cite them.

- **E3-20** TypeScript 7 beside TypeScript 6, and `baseUrl`.
  - **Docs** (https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/): "While TypeScript 7.0 is here, it does not ship with an API."; `@typescript/typescript6` "provides an executable named `tsc6`", so "you can install TypeScript 7.0 (which ships its own `tsc` binary) side-by-side without naming conflicts".
  - **Probe, `baseUrl`:** a tsconfig with `"baseUrl": "."` failed `tsc` with `error TS5102: Option 'baseUrl' has been removed. Please remove it from your configuration.`; with `paths` alone, `@/…` imports type-checked and built.
- **E3-21** pnpm's minimum release age.
  - **Docs** (https://pnpm.io/settings/dependency-resolution): `minimumReleaseAge` "Default: **1440**", "Type: **number (minutes)**", and it "defines the minimum number of minutes that must pass after a version is published before pnpm will install it".
  - **Probe:** `pnpm add -D vite` selected 8.3.8 (published 2026-11-11T02:49Z) while `npm view vite dist-tags.latest` reported 8.4.0 (published 2026-11-26T10:59Z, under a day before).
- **E3-23** Vite configuration details.
  - **Probe, `__dirname`:** `vite build` warned "Your Vite config uses features that are unsupported by `configLoader: 'native'`… `__dirname` … Use `import.meta.dirname` instead". With `import.meta.dirname` there was no warning.
- **E3-27** shadcn/ui.
  - **Docs** (https://ui.shadcn.com/docs/installation/vite): for an existing Vite project, install `tailwindcss` and `@tailwindcss/vite`, replace `src/index.css` with `@import "tailwindcss";`, add `baseUrl` and `paths` (`"@/*": ["./src/*"]`) to `tsconfig.json` and `tsconfig.app.json`, install `@types/node`, add both plugins and `resolve.alias` `"@"` → `path.resolve(__dirname, "./src")`, run `shadcn init`, then `add button`.

## 10. Left to the builder

- Visual design of the home page and the shared components, beyond the exact copy and semantics fixed above.
- The exact Prettier and ESLint rule options beyond the required plugin set.
- How the browser project's configuration picks a free backend port, provided the selection is race-safe enough for CI.
- The internal sentinel file `setup:if-needed` writes for its `sources`/`generates` check.
