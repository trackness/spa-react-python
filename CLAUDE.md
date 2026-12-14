# SPA React Python: instructions for Claude

`task check` must pass before every commit. For the other commands, see [Getting started](README.md#getting-started).

## API changes

- After changing API routes, request or response models, or anything else that affects OpenAPI, regenerate as [API client](README.md#api-client) describes, before adapting or checking frontend consumers.
- Review the generated changes.
- Never edit `frontend/openapi.json`, `frontend/src/client/`, `frontend/src/routeTree.gen.ts` or `.github/workflows/actions.lock` by hand. Run `task actions:lock` after changing any `uses:`.
- Generation neither stages nor commits files.

## Frontend

- Call the backend only through the generated client: `useQuery(<operation>Options())`, mutations from `<operation>Mutation()` invalidating `<operation>QueryKey()`, never a hand-written `fetch`.
- A route that preloads data does it in its loader with `context.queryClient.query({ ...<operation>Options(), staleTime: "static" })` and reads it in its component with `useSuspenseQuery(<operation>Options())`.
- Nontrivial forms use TanStack Form with shadcn's `Field` components, as `frontend/src/test/pets-form.tsx` does. FastAPI stays the authority.
- A form's `onSubmit` validator is `({ formApi }) => formErrorsFromSchema(formApi, <schema>)`, from `@/lib/problem-errors`, with a generated `z*` schema and any form-only rules composed locally.
- A form sends its request in `onSubmitAsync`, because only validators can put the server's errors on fields. It returns `null` on success and `formErrorsFromProblem(error, formApi)` on failure. `onSubmit` holds only what follows success, such as navigation.
- Render each field's errors and the form-level error with `FieldError`. The form-level error is `state.errorMap.onSubmit` when that is a string: a problem's detail such as a 409's, an error on a field the form does not render, or the generic message.
- Any route that reads URL search parameters validates them with a Zod schema through the route's `validateSearch`.
- Add shadcn components with `pnpm dlx shadcn@latest add <name>` in `frontend/`, then run `task format`.
- Test placement: `*.test.ts` run in Node, `*.test.tsx` in Chromium, `*.contract.test.tsx` against the real backend, and Playwright tests in `frontend/e2e/`. Nothing under `src/routes/` is a test, because every file there becomes a route.

## Backend

- Request bodies that accept one of several shapes use a discriminated union (`Annotated[A | B, Field(discriminator="kind")]`), so validation errors point at the field and not at a union branch.
- Every route declares its error statuses with `error_responses(...)` from `app.problems`.
- Database-backed endpoints are plain `def` handlers that take `SessionDep`. The handler or service that writes owns the transaction with `with session.begin():`. A pure-read endpoint may take `ReadSessionDep` instead, which reads without waiting for or blocking a writer and refuses writes.
- Use FastAPI `BackgroundTasks` only for short, best-effort work after a response. Each task opens its own session and transaction with `owned_session(request.app.state.session_factory)`; never hand the request's session to a task.
- Make outbound HTTP calls with the shared client from `HttpClientDep`, keeping httpx2's default timeouts unless a call needs others, and never create a client per request.
- After changing ORM models, run `uv run alembic revision --autogenerate -m "<change>"` in `backend/`, review the revision, and run `task check`; its `backend:migrations:check` fails on any model change no revision covers. A revision whose upgrade or downgrade recreates a table that foreign keys reference declares `foreign_keys_off = True` at module level, and no revision ever executes `PRAGMA foreign_keys`.

## Production image

- Run `task image:check` before committing changes to `Dockerfile`, `.dockerignore`, `compose.yaml`, `THIRD-PARTY-NOTICES`, migrations, `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml`, `frontend/vite.config.ts` (`task check` never runs the production build), `backend/app/frontend.py`, `serve.py`, `healthcheck.py`, `backup.py` or `restore.py`, or the packaged checks (`backend/tests/packaged/`, `frontend/e2e/packaged/` and the `image:` tasks).
- A backend path family that a browser may navigate to, as `/api/` is, belongs in `RESERVED_PREFIXES` in `backend/app/frontend.py`, so unknown paths under it return the API's 404 instead of the SPA.
- The image writes only to `/data` and temporary files.
- The SPA never defines routes at `/docs`, `/docs/oauth2-redirect` or `/redoc`, which FastAPI answers in the image (see [Deployment](README.md#deployment)): under `task dev` Vite does not proxy them, so such a route works in development and shows the API documentation in the image.

## Telemetry

- Log with structlog and keyword fields (`log.info("owner created", owner_id=owner.id)`); fields become OTLP attributes. Bind request-scoped fields with `structlog.contextvars.bind_contextvars`; they are cleared at the start of every request.
- Never log credentials, tokens, cookies or form values. A new sensitive query parameter goes into both `SENSITIVE_QUERY_PARAMETERS` lists, in `backend/app/logging.py` and `frontend/src/telemetry/redact.ts`.
- Errors caught by React or router boundaries, and errors React recovers from, are reported by `frontend/src/telemetry/report.ts`; error components must not report or log them again.
- Add no frontend metrics SDK, metric exporter or web-vitals instrumentation.

## Scheduled jobs

- Follow [Adding a job](README.md#adding-a-job) and [Stopping](README.md#stopping). Never call the scheduler's own `add_job`, create another scheduler, or configure a persistent job store, and prefer plain `def` jobs.
- Test jobs live in `backend/tests/scheduler/` and are registered with `add_job` on `app.state.scheduler` inside a `TestClient` context. Never add a demonstration job, or any production hook that loads test jobs.

## Branches and pull requests

- Never merge into `main` locally.
- After a pull request is merged, switch to `main` and fast-forward it to `origin/main`.
- No history in the tree: no comment, name or doc refers to earlier versions, removed files, specs, issues or pull requests.

## Review findings

- Fix every review finding that can be fixed. Fix minor findings from a task's reviews in one pass after the last task, before the final review, and minor findings from the final review in one pass after it.
- Fix a finding only if someone using this project would hit the problem in normal use, and keep the fix no bigger than the problem. Otherwise leave it unfixed.
- In the handoff, list each finding left unfixed and the reason.
- Search the branch for other occurrences of the same bug and fix them all with it.
<!-- >>> template -->

## Template maintenance

This repository is also the template: `task init` turns it into a new application (for what it removes, see [How the template is laid out](README.md#how-the-template-is-laid-out)), and everything in a marked block is template-only.

- Run `task template:test` after any change, and `task template:verify` after a change to the application. Run `task template:verify:image` too for a change that affects the image, `compose.yaml` or the packaged checks. [Template tasks](README.md#template-tasks) describes each, and template CI runs exactly these.
- The application's files carry the identity `ghcr.io/trackness/spa-react-python`, `SPA React Python` and `spa-react-python`, which init replaces. Write those only for that identity, and write `trackness/spa-react-python` where a reference to the template itself must survive init.
- Marker syntax: [How the template is laid out](README.md#how-the-template-is-laid-out). Prose that mentions the marker syntax must not itself form a whole marker line.
<!-- <<< template -->
