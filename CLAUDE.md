# SPA React Python: instructions for Claude

- `task check` must pass before every commit. `task format` applies the formatters first.
- One side only: `task backend:check` or `task frontend:check`.
- One test file: `uv run pytest --no-cov tests/test_db.py` in `backend/`, `pnpm exec vitest run src/home.test.tsx` in `frontend/`.
- The other checks are under [Checks](README.md#checks).

## API changes

- After changing API routes, request or response models, or anything else that affects OpenAPI, run `task api:generate` before adapting or checking frontend consumers.
- Review the generated changes.
- Never edit `frontend/openapi.json`, `frontend/src/client/`, `frontend/src/routeTree.gen.ts` or `.github/workflows/actions.lock` by hand. Run `task actions:lock` after changing any `uses:`.
- Generation neither stages nor commits files.

## Production image

- Run `task image:check` before committing changes to:
  - the image's own files: `Dockerfile`, `.dockerignore`, `compose.yaml` and `THIRD-PARTY-NOTICES`
  - migrations
  - dependency manifests and lockfiles: `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`, `frontend/pnpm-lock.yaml` and `frontend/pnpm-workspace.yaml`
  - `frontend/vite.config.ts` (`task check` never runs the production build)
  - `frontend.py`, `serve.py`, `healthcheck.py`, `backup.py` and `restore.py` in `backend/app/`
  - the packaged checks: `backend/tests/packaged/`, `frontend/e2e/packaged/` and the `image:` tasks
- A backend path family that a browser may navigate to, as `/api/` is, belongs in `RESERVED_PREFIXES` in `backend/app/frontend.py`, so unknown paths under it return the API's 404 instead of the SPA.
- The image writes only to `/data` and temporary files.
- The SPA never defines routes at `/docs`, `/docs/oauth2-redirect` or `/redoc`, which FastAPI answers in the image, or at or under `/metrics`, where it serves Prometheus metrics (see [Deployment](README.md#deployment)): under `task dev` Vite does not proxy them, so such a route works in development and shows FastAPI's answer in the image.

## Telemetry

- `backend/app/telemetry.py` follows [FastAPI's documented setup](https://fastapi.tiangolo.com/advanced/opentelemetry/). The libraries read the `OTEL_*` variables: add no setting or exporter of our own.
- Log with structlog and keyword fields (`log.info("owner created", owner_id=owner.id)`); fields become OTLP attributes. Pass plain values, because OpenTelemetry logs a warning for a `UUID` or a `date`. A field named like a `logging.LogRecord` attribute, such as `name`, is logged as `name_`.
- Bind request-scoped fields with `structlog.contextvars.bind_contextvars`; every request starts with none.
- Never log credentials, tokens, cookies or form values. A new sensitive query parameter goes into both `SENSITIVE_QUERY_PARAMETERS` lists, in `backend/app/logging.py` and `frontend/src/telemetry/redact.ts`.
- `productionErrorHandlers` in `frontend/src/telemetry/start.ts` reports the errors that React or router boundaries catch and those React recovers from; error components must not report or log them again.
- Add no frontend metrics SDK, metric exporter or web-vitals instrumentation.

## Scheduled jobs

- Follow [Adding a job](README.md#adding-a-job) and [Stopping](README.md#stopping).
- Register jobs only with `add_job` from `app.scheduler.registration`, never the scheduler's own: only runs it wraps are waited for at shutdown.
- Never create another scheduler or configure a persistent job store, and prefer plain `def` jobs.
- Test jobs live in `backend/tests/scheduler/` and are registered by passing `app.state.scheduler` to that `add_job` inside a `TestClient` context. Never add a demonstration job, or any production hook that loads test jobs.

## Branches and pull requests

- Never merge into `main` locally.
- After a pull request is merged, switch to `main` and fast-forward it to `origin/main`.
- No history in the tree: no comment, name or doc refers to earlier versions, removed files, specs, issues or pull requests.

## Review findings

- Fix a finding only if someone using this project would hit the problem in normal use, and keep the fix no bigger than the problem.
- Fix every occurrence of the same bug on the branch together.
<!-- >>> template -->

## Template maintenance

This repository is also the template: `task init` turns it into a new application (for what it removes, see [How the template is laid out](README.md#how-the-template-is-laid-out)), and everything in a marked block is template-only.

- Run `task template:test` after any change, and `task template:verify` after a change to the application. Run `task template:verify:image` too for a change that affects the image, `compose.yaml` or the packaged checks. [Template tasks](README.md#template-tasks) describes each, and template CI runs exactly these.
- The application's files carry the identity `ghcr.io/trackness/spa-react-python`, `SPA React Python` and `spa-react-python`, which init replaces. Write those only for that identity, and write `trackness/spa-react-python` where a reference to the template itself must survive init.
- Marker syntax: [How the template is laid out](README.md#how-the-template-is-laid-out). Prose that mentions the marker syntax must not itself form a whole marker line.
<!-- <<< template -->
