# SPA React Python: instructions for Claude

This application's root `Taskfile.yml` is the entry point for development and verification commands. `task --list` shows them all with descriptions. `task setup` prepares the project, `task dev` runs it, and `task check` must pass before every commit.

## API changes

- After changing API routes, request or response models, or anything else that affects OpenAPI, run `task api:generate` before adapting or checking frontend consumers.
- Review the generated changes, and include the changed `frontend/openapi.json` and `frontend/src/client/` in the same commit as the API change.
- Run `task check`.
- Never edit `frontend/openapi.json`, `frontend/src/client/` or `frontend/src/routeTree.gen.ts` by hand.
- Generation neither stages nor commits files.

## Frontend

- Call the backend only through the generated client: `useQuery(<operation>Options())`, mutations from `<operation>Mutation()` invalidating `<operation>QueryKey()`, never a hand-written `fetch`.
- A route that preloads data does it in its loader with `context.queryClient.ensureQueryData(<operation>Options())` and reads the same options in its component.
- Nontrivial forms use TanStack Form with shadcn's `Field` components. Validators reuse the generated `z*` schemas, composing form-only rules locally, and `onSubmitAsync` returns `formErrorsFromProblem(error)` from `@/lib/problem-errors` so FastAPI's messages land on their fields. Render the form-level error with `FieldError` as well as each field's errors: it is `state.errorMap.onSubmit` when that is a string, and carries a problem's detail such as a 409's, a validation error that names no field, or the generic message for a failure with no detail (as `frontend/src/test/pets-form.tsx` does). FastAPI stays the authority.
- Any route that reads URL search parameters validates them with a Zod schema through the route's `validateSearch`.
- Add shadcn components with `pnpm dlx shadcn@latest add <name>` in `frontend/`, then run `task format`.
- Test placement: `*.test.ts` run in Node, `*.test.tsx` in Chromium, `*.contract.test.tsx` against the real backend, and Playwright tests in `frontend/e2e/`. Nothing under `src/routes/` is a test, because every file there becomes a route.

## Backend

- Request bodies that accept one of several shapes use a discriminated union (`Annotated[A | B, Field(discriminator="kind")]`), so validation errors point at the field and not at a union branch.
- Every route declares its error statuses with `error_responses(...)` from `app.problems`.
- Database-backed endpoints are plain `def` handlers that take `SessionDep`. The handler or service that writes owns the transaction with `with session.begin():`.
- Use FastAPI `BackgroundTasks` only for short, best-effort work after a response. Each task opens its own session and transaction with `owned_session(request.app.state.session_factory)`; never hand the request's session to a task.
- Make outbound HTTP calls with the shared client from `HttpClientDep`, keeping httpx2's default timeouts unless a call needs others, and never create a client per request.
- After changing ORM models, run `uv run alembic revision --autogenerate -m "<change>"` in `backend/`, review the revision, and run `task check`; its `backend:migrations:check` fails on any model change no revision covers. A revision whose upgrade or downgrade recreates a table that foreign keys reference declares `foreign_keys_off = True` at module level, and no revision ever executes `PRAGMA foreign_keys`.

## Production image

- `task check` does not build the image. Run `task image:check` (it needs Docker) before committing changes to `Dockerfile`, `.dockerignore`, `compose.yaml`, migrations, `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml`, or `backend/app/frontend.py`, `serve.py`, `healthcheck.py`, `backup.py` or `restore.py`.
- A backend path family that a browser may navigate to, as `/api/` is, belongs in `RESERVED_PREFIXES` in `backend/app/frontend.py`, so unknown paths under it return the API's 404 instead of the SPA.
- The image runs as UID/GID 10001 and writes only to `/data` and temporary files.
- In the image FastAPI answers `/docs`, `/docs/oauth2-redirect` and `/redoc` itself, so the SPA never defines routes at those paths: under `task dev` Vite does not proxy them, so such a route works in development and shows the API documentation in the image. The OpenAPI schema is served under the API's own prefix, at `/api/openapi.json`.

## Telemetry

- Log with structlog and keyword fields (`log.info("owner created", owner_id=owner.id)`); fields become OTLP attributes. Bind request-scoped fields with `structlog.contextvars.bind_contextvars`; they are cleared at the start of every request.
- Never log credentials, tokens, cookies or form values. A new sensitive query parameter goes into both `SENSITIVE_QUERY_PARAMETERS` lists, in `backend/app/logging.py` and `frontend/src/telemetry/redact.ts`.
- Errors caught by React or router boundaries are reported by `reportCaughtError`; error components must not report or log them again.
- Frontend metrics are out of scope by design: add no metrics SDK, metric exporter or web-vitals instrumentation.

## Scheduled jobs

- Register every job with `add_job` from `app.scheduler.registration`, inside `register_jobs` in `backend/app/scheduler/jobs.py`, giving `timezone`, `max_instances`, `misfire_grace_time` and `coalesce` explicitly. Never call the scheduler's own `add_job`, create another scheduler, or configure a persistent job store.
- Jobs take `app.state.session_factory` through `kwargs` and own their session and transaction with `owned_session(session_factory)`.
- Prefer plain `def` jobs. An `async def` job must not block the event loop.
- Execution stops with the application: interrupted work is not recovered, and nothing is queued durably. Keep each run well within the shutdown budget; the scheduler waits at most `SHUTDOWN_CLEANUP_TIMEOUT` − 5 seconds. Move longer work elsewhere.
- Test jobs live in `backend/tests/scheduler/` and are registered with `add_job` on `app.state.scheduler` inside a `TestClient` context. Never add a demonstration job, or any production hook that loads test jobs.

## Branches and pull requests

- Never merge into `main` locally.
- After a pull request is merged, switch to `main` and fast-forward it to `origin/main`.

## Review findings

- Fix every review finding that can be fixed. Fix minor findings from a task's reviews in one pass after the last task, before the final review, and minor findings from the final review in one pass after it.
- Fix a finding only if someone using this project would hit the problem in normal use, and keep the fix no bigger than the problem. Otherwise leave it unfixed.
- In the handoff, list each finding left unfixed and the reason.
- Search the branch for other occurrences of the same bug and fix them all with it.
<!-- >>> template -->

## Template maintenance

This repository is also the template: `task init` turns it into a new application by deleting `initializer/` and `LICENSE` and removing every marked block, so everything in a block is template-only.

- Run `task template:test` after any change, and `task template:verify` after a change to the application, which initializes it in a temporary directory and runs its own setup and check tasks. Run `task template:verify:image` too for a change that affects the image, `compose.yaml` or the packaged checks; it needs Docker. `task --list` shows the template tasks, and template CI runs exactly these.
- The application's files carry the identity `ghcr.io/trackness/spa-react-python`, `SPA React Python` and `spa-react-python`, which init replaces. Write those only for that identity, and write `trackness/spa-react-python` where a reference to the template itself must survive init.
- A marker is a whole line holding only a comment prefix (`#` in YAML, `<!--` and `-->` in Markdown) and `>>> template` or `<<< template`. Blocks never nest, and a marker shares its line with nothing. Prose that mentions the marker syntax must not itself form a whole marker line.
<!-- <<< template -->
