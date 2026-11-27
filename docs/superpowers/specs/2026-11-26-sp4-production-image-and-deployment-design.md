# SP4 — Production image and deployment: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** PC-01–PC-17, PC-24, PC-31–PC-33, PC-35, PC-38–PC-40, FE-19.
- **Depends on:** SP1 (sentinels, `THIRD-PARTY-NOTICES`); SP2 (`create_app`, `Settings`, `launcher.main`, Alembic environment, `/healthz`, `owners`); SP3 (`pnpm run build`, Playwright `BASE_URL`, browser contract project honouring `API_BASE_URL`).
- **Delivers:** `Dockerfile`, `.dockerignore`, `compose.yaml`, SPA delivery inside FastAPI, startup migrations, health check, backup/restore commands, `task image:build` and `task image:check` with the packaged pytest and Playwright suites, operator documentation.

## 1. Intent

An operator with Docker and nothing else downloads `compose.yaml` and runs `docker compose up -d`. One container serves the SPA and API on one origin, migrates its SQLite database on a named volume first, recovers on its own when it exits, stops cleanly within a known budget, and can be backed up and restored with documented commands. Everything the image promises is checked against the image itself.

## 2. Goals, non-goals, anti-goals

- **Goals:** the units in §8; packaged checks reusable by SP7 and SP8 (CI-07, BE-55, PC-37).
- **Non-goals:**
  - publishing images or CI workflows (SP8);
  - a reverse proxy, TLS or a collector in the deployment (PC-02, PC-17);
  - backup scheduling (PC-40).
- **Anti-goals:**
  - a second service or a process supervisor;
  - running as root;
  - an SPA fallback that swallows API 404s or missing-asset 404s;
  - a stale `index.html` after an upgrade;
  - a backup written into the volume it protects.

## 3. Constraints

The units in §8, plus IN-01, IC-01–IC-07, CI-14.

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| Frontend stage base | (a) `node:26-trixie-slim`, with pnpm installed by npm, then Node supplied through pnpm's `devEngines.runtime`. (b) `debian:trixie-slim` plus pnpm's standalone installer. | **(a).** It is literally "the Node.js frontend stage" (PC-06), referenced by version tag (PC-05) and updated by Dependabot. npm installing pnpm is a documented pnpm install method (E4-06), and Corepack is not available because Node stopped shipping it in 25.0.0 (E4-06). The build still uses the Node that pnpm resolves from `devEngines.runtime` (FE-02). |
| Exact `index.html` caching header | (a) HTTP middleware that sets `Cache-Control: no-cache` on every `text/html` response. (b) A dependency on the frontend router, branching on path. | **(a).** `app.frontend()` has no header option, but HTTP middleware applies to its responses (E4-02). In this application only SPA entry HTML is `text/html`, so matching on media type is exact and path-independent. |
| Local image under test | (a) Build `<image>:check`, then run `compose.yaml` plus a test override that replaces only `image:`. (b) Tag the local build as `ghcr.io/<owner>/<repo>:latest`. | **(a).** It leaves `compose.yaml` literal (PC-35), never overwrites an operator's pulled `latest`, and lets SP8 test a pushed digest. Compose replaces single-value fields such as `image` and concatenates `ports` (E4-14), so the override touches only `image`. |
| Backup transport | (a) `docker compose exec -T app python -m app.backup > <host file>`: a snapshot to a temporary file in the container, then streamed to stdout. (b) `compose run` with a bind mount for the destination. | **(a).** The operator's shell writes the file wherever they choose, with their own ownership. No bind-mount permissions need managing. The container's temporary file is outside the data volume. |

## 5. Design

**D4-01 Dockerfile.** Every base image is referenced by version tag alone (PC-05). The stages are:
1. **`uv`:** `FROM ghcr.io/astral-sh/uv:<version> AS uv`. This is a named stage so that Dependabot's `docker` ecosystem sees the uv image (CI-19).
2. **`frontend`:** `FROM node:26-trixie-slim AS frontend` (E4-05).
   - Installs pnpm with `npm install -g pnpm@<version>`, where `<version>` is read from `frontend/package.json` `devEngines.packageManager` with `node -p`, so the version is declared once.
   - Runs `pnpm install --frozen-lockfile` as a full, non-production install, which obtains the `devEngines.runtime` Node (FE-02, FE-04).
   - Runs `pnpm run build`. That runs the type check, including route-tree generation, before `vite build` (FE-63, PC-06).
3. **`backend-build`:** `FROM python:3.15-slim-trixie`. It follows uv's Docker guide (E4-03):
   - `COPY --from=uv /uv /uvx /bin/`.
   - Sets `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_NO_DEV=1` and `UV_PYTHON_DOWNLOADS=0`.
   - Runs a dependency layer, then `uv sync --locked --no-editable` against the copied backend. `--locked` fails the build on a stale `uv.lock` (BT-02), and only runtime dependencies are installed (BT-03).
4. **Final:** `FROM python:3.15-slim-trixie` (PC-06).
   - Creates the group and user `app` with UID/GID `10001`.
   - Copies `/app/.venv` from `backend-build`, the Alembic environment and configuration (`backend/migrations/` and its config file) to `/app`, `frontend/dist` from `frontend` to `/app/static`, and `THIRD-PARTY-NOTICES` to `/app/` (LI-01).
   - Runs `mkdir /data && chown 10001:10001 /data`. A new named volume mounted on `/data` is populated from that directory, including its ownership and mode (E4-07, PC-07).
   - Sets `ENV PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/app.db HOST=0.0.0.0 STATIC_DIR=/app/static`. `FORWARDED_ALLOW_IPS` is not repeated (PC-19).
   - Then `USER 10001:10001`, `EXPOSE 8000`, `HEALTHCHECK CMD ["python", "-m", "app.healthcheck"]` and `CMD ["python", "-m", "app.serve"]`.

`.dockerignore` excludes `.git`, `**/.env`, `**/node_modules`, `**/.venv`, `**/dist`, `backend/data`, coverage output and test reports. Excluding `**/.env` keeps local secrets out of the build context, so the image holds no `.env` for `get_settings()` to load (D2-02); in a deployment Compose's `env_file` supplies the environment (D4-04).

**D4-02 Container startup (`python -m app.serve`).** `app/serve.py` runs once per container start (PC-14):
1. Load settings and call `configure_logging()`.
2. Run `alembic upgrade head` programmatically through the same environment, so BE-18's procedure applies. On any failure, log it and exit with status 1.
3. Call `launcher.main([])`, which runs Uvicorn with reload off, in the same process.

The application process is PID 1. There is no supervisor and no worker option (PC-03). The image's exec-form `CMD` delivers Docker's SIGTERM straight to it, and Uvicorn's handler starts the drain-then-lifespan shutdown (D0-10, E4-17). The scheduler (SP6) runs inside this process's lifespan (PC-31).

**D4-03 SPA delivery (`app/frontend.py`).** A core setting `static_dir: Path | None` (`STATIC_DIR`) is unset in development, where Vite serves the SPA. When it is set, `create_app()` wires the following.
- **Mount:** an `APIRouter(dependencies=[Depends(not_reserved)])` calls `router.frontend("/", directory=settings.static_dir)`, keeping `frontend()`'s defaults, and is included in the application.
  - Path operations are checked first; frontend routes are reached only when nothing else matched.
  - The fallback serves `index.html` only to GET and HEAD requests that explicitly accept HTML.
  - A missing file returns 404 (E4-01).

  Direct links and reloads on nested routes therefore work (PC-08, PC-09).
- **Reserved prefixes:** for any path under a reserved prefix, `not_reserved` raises a 404, which SP2's handler renders as Problem Details. The prefixes are `/api/`, and `/auth/` from SP7. A browser navigating to an unknown API or authentication path therefore gets the API's own 404, not the SPA (PC-11).
  - Router dependencies apply to frontend responses (E4-02) and run only after a frontend route has matched, so normal routing is untouched.
  - Probed with FastAPI 0.165.0 and Starlette 1.10.0 (E4-18). Trailing-slash redirects, 405 responses with `Allow`, and 404s for unknown paths under other methods all keep their usual behaviour.
  - GET/HEAD catch-all routes were tried first and rejected, because they shadowed all of these.
- **Missing assets:** `app.frontend()` raises the framework's 404 for a missing file, so the response is Problem Details (E4-01). A request that accepts HTML still gets the SPA fallback, as PC-09 requires, so missing assets are checked the way browsers load them, with `Accept: */*`.
- **Cache header:** middleware sets `Cache-Control: no-cache` on every response whose media type is `text/html` (PC-10, E4-02).

**D4-04 `compose.yaml`.** One service, no build, the image referenced literally:
```yaml
services:
  app:
    image: ghcr.io/spa-template-owner/spa-template-app:latest   # sentinel image (D0-04)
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
- **Restart:** `unless-stopped` restarts the container whatever its exit code, until an operator stops it (E4-08, PC-32).
- **Ports:** `"8000:8000"` publishes on all host interfaces (`0.0.0.0`), so another machine can reach it at the Docker host's address (E4-15, PC-33). The README repeats Docker's warning that this bypasses host firewall rules, and shows `"127.0.0.1:8000:8000"` for a reverse proxy on the same host.
- **Configuration:** the optional `.env` beside `compose.yaml` carries the operator's settings (E4-11).
- **Shutdown:** `stop_grace_period: 30s` exceeds the 25 s default budget (D0-10, PC-03).
- **Health:** the health check comes from the image's `HEALTHCHECK`, which Compose inherits (E4-08, PC-24).
- **Scope:** identity providers, reverse proxies and telemetry destinations stay external and are reached through configuration only (PC-01, PC-02).

**D4-05 Health check (`python -m app.healthcheck`).** It requests `http://127.0.0.1:$PORT/healthz` with the standard library and exits 0 on 200, 1 otherwise. The image contains neither curl nor wget (E4-04). Uvicorn starts only after migrations succeed (D4-02), so a healthy status means migrations completed and FastAPI is serving (PC-24). The home page uses the same endpoint through the generated client (SP3).

**D4-06 Backup and restore.**
- **`python -m app.backup`** (PC-38) uses `sqlite3.Connection.backup` from the live database into a temporary file under `/tmp`, outside the data volume. It runs `PRAGMA integrity_check` on the copy, writes the copy to stdout, then deletes it.
  - The operator runs `docker compose exec -T app python -m app.backup > app-backup.db` from the deployment directory. `-T` keeps stdout binary-clean (E4-09). The command logs to stderr only, so stdout carries nothing but the database bytes.
  - No source checkout is needed.
- **`python -m app.restore`** reads a snapshot from stdin into a temporary file and checks its integrity. It refuses if `DATABASE_PATH` already exists, then moves the file into place. The documented and tested procedure (PC-39) is:

| Step | Command | Note |
|---|---|---|
| 1 | `docker compose down --volumes` | Stops the container and removes the data volume. The README warns to back up first. |
| 2 | `docker compose run --rm --no-deps -T app python -m app.restore < app-backup.db` | Creates a fresh, correctly owned volume and publishes no ports (E4-09). |
| 3 | `docker compose up -d` | Starts the service. |
| 4 | `GET /api/owners` | Confirms the recovered data. |

- **Scheduling:** the README states that each deployment schedules its own backups (PC-40).

`docker compose down` without `--volumes` keeps named volumes (E4-10).

**D4-07 Operator documentation (README sections).**
- **Deploying:** download `compose.yaml`, optionally create `.env`, run `docker compose up -d`. Compose pulls the image and creates the named volume; no checkout or build is needed (PC-35).
- **Updating:** `docker compose pull`, then `docker compose up -d`. `up` alone does not refresh a locally present `latest` (E4-13).
- **Schema upgrades:** run `docker compose pull`, then `docker compose stop`, so requests and jobs finish within the grace period before migrations begin, then `docker compose up -d` (PC-15).
- **Restart behaviour:** the container recovers automatically after exiting or after a Docker restart, and stays stopped after `docker compose stop`/`down` (PC-32).
- **Shutdown budget:** D0-10.
- **Persistence:** the named volume by default (PC-13). The alternative bind mount replaces `data:/data` with `./data:/data`; the host directory must be owned by UID/GID 10001 (`sudo chown 10001:10001 ./data`, mode `0750`) (PC-07, PC-13).
- **Backup and restore:** D4-06.
- **Hosting:** one Docker host (PC-16). Point an operator-managed reverse proxy at `http://<docker-host>:8000`; the operator provides the host, domain, DNS and HTTPS. This links to SP2's forwarded-header section (PC-17).
- **Health:** what `docker compose ps` health means (PC-24).

**D4-08 Packaged checks.**
- **`task image:build`** runs `docker build -t <image>:check .`, where `<image>` is the sentinel image.
- **`task image:check`** checks an image without rebuilding when `CHECK_IMAGE` names one (SP8 passes a pushed digest); otherwise it depends on `image:build`. It:
  1. Brings up `compose.yaml` plus `backend/tests/packaged/compose.check.yaml` (which overrides only `image: ${CHECK_IMAGE}`), under the Compose project name `<slug>-check`, with `docker compose … up -d --wait` (E4-12).
  2. Registers `defer: docker compose … down --volumes` cleanup (E4-16).
  3. Runs the three suites below against `http://localhost:8000`.

| Suite | Checks | Proves |
|---|---|---|
| Playwright project `packaged` (`frontend/e2e/packaged/`) | UI and API together: `/` shows the name and "API connected". A direct link to `/nested/route` returns the SPA, and a reload shows the router's not-found page. `Cache-Control: no-cache` is present at `/` and on that nested direct link. `/api/does-not-exist` with `Accept: text/html` returns `application/problem+json` 404. `/assets/does-not-exist.js` with `Accept: */*`, as a browser loads scripts, returns 404. `/healthz` returns JSON. | FE-19, PC-08–PC-12 |
| The `*.contract.test.tsx` files of the Vitest `browser` project, run with `API_BASE_URL=http://localhost:8000`. Component tests are not re-run (PC-36). | The packaged contract | CI-07, owned by SP8 |
| pytest `-m packaged` (`backend/tests/packaged/`), driving `docker compose` with subprocess; it runs last because it stops and recreates the service | See the list below | See the list below |

The pytest `packaged` suite checks, in order:
1. **Non-root:** the application runs as UID/GID 10001 (`docker compose exec app id`).
2. **Migrations:** they ran (Alembic `current` equals `head`).
3. **Writes:** an owner can be created and read back on the named volume. Steps 1–3 back PC-37, owned by SP8.
4. **Startup:** the service is healthy within the timeout.
5. **Restart after an exit Docker did not initiate:** SIGTERM is sent to PID 1 from inside the container with a Python one-liner. The restart count rises and the service is healthy again; `unless-stopped` restarts whatever the exit code (E4-08).
6. **Intentional stop:** `docker compose stop` completes before `stop_grace_period`, the exit code is 0 rather than 137, and the log shows lifespan shutdown complete (PC-04).
7. **Backup and restore:** a backup, then the documented restore into a fresh volume, recovers the owner (PC-38, PC-39).
8. **Scope:** `docker compose -f compose.yaml config --services` prints exactly one line, `app`, and the service has no `build` key (PC-01, PC-31; CI-05 in SP8).
9. **Notices:** `/app/THIRD-PARTY-NOTICES` in the image equals the initialized application's file. This completes LI-01 (D0-11).

`image:check` uses host port 8000, as shipped. It fails fast with a clear message if that port is taken, for example by `task dev`'s backend.

SP4 also adds the template task `verify:image`. It initializes an application as D1-08 does, then runs `task setup` and `task image:check`. It is SP4's acceptance gate on initialized output, and SP8's template CI runs it (CI-04).

## 6. Interfaces

- **Produces:**
  - the image and the `app` service;
  - `task image:build` and `task image:check`, which honour `CHECK_IMAGE`;
  - `backend/tests/packaged/` (pytest marker `packaged`) and Playwright project `packaged`, which SP7 extends with authentication sentinel checks (BE-55) and SP8 runs per architecture (PC-37);
  - `python -m app.serve|backup|restore|healthcheck`;
  - the template task `verify:image`;
  - the reserved-prefix list in `app/frontend.py`, which SP7 extends with `/auth`;
  - the `STATIC_DIR` setting.
- **Consumes:** the SP2 and SP3 items named in the header.

## 7. Verification

| Check | Proves |
|---|---|
| `task image:check` passes on the contributor's machine, for its native architecture | FE-19, PC-01, PC-03, PC-04, PC-08–PC-14, PC-24, PC-31–PC-33, PC-35, PC-38, PC-39 |
| A migration made to fail on purpose, in a throwaway branch, makes the container exit with status 1, and Uvicorn never starts | PC-14 |
| `docker build` with a deliberately stale `uv.lock` fails | BT-02, in the image build |
| The test from D0-10 shows the defaults are below `stop_grace_period` | PC-03 |
| Review of the Dockerfile and README operator sections | PC-02, PC-05–PC-07, PC-13, PC-15–PC-17, PC-32, PC-35, PC-40 |

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-01 | Deployment | Container | Single application container | Deploy the generated application as exactly one container. All included runtime features operate within that application container. |  |
| PC-02 | Deployment | Container | External operator services | Operator-owned external identity providers, reverse proxies and telemetry destinations remain supported without becoming services in the generated deployment. |  |
| PC-03 | Deployment | Container | Shutdown | Run the settings-aware Uvicorn launcher as the container’s main process, without a separate worker or process supervisor. Use FastAPI lifespan to shut down the scheduler and application resources. Set an explicit Compose `stop_grace_period` that exceeds the configured application shutdown budget, including job completion and telemetry flushing; work exceeding that budget may be interrupted. | [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [Uvicorn shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-04 | Deployment | Container | Lifecycle verification | Against the shipped production image, verify startup, restart after unexpected application-process exit and intentional stopping within the configured shutdown budget. Scheduled-job execution and in-flight completion are covered by Backend → Scheduled jobs → APScheduler → Logging and verification. | [Compose restart](https://docs.docker.com/reference/compose-file/services/#restart) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-05 | Deployment | Image | Base image references | Reference Dockerfile base images by version tag alone. | [Official Python image](https://hub.docker.com/_/python) |
| PC-06 | Deployment | Image | Build stages | Build the React SPA in the Node.js frontend stage. Copy the built static assets into the final `FROM python:3.15-slim-trixie` stage with the FastAPI application. | [Official Python image](https://hub.docker.com/_/python) |
| PC-07 | Deployment | Image | Runtime user | Run the application process and startup migrations as a dedicated non-root user with stable UID/GID. Prepare the default named-volume directory with suitable permissions; document ownership requirements for the supported host bind mount. | [Docker runtime user](https://docs.docker.com/build/building/best-practices/#user) |
| PC-08 | Deployment | Image | HTTP origin | Serve the SPA and API from the same HTTP origin. | [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) · [Starlette static files](https://starlette.dev/staticfiles/) |
| PC-09 | HTTP | SPA | History fallback | Serve the SPA entry HTML for GET/HEAD browser navigation requests so direct links and reloads work on nested routes. Serve the Vite build output with FastAPI’s `app.frontend()`, which checks path operations first and uses its fallback only for GET and HEAD requests that explicitly accept HTML. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-10 | HTTP | SPA | Entry HTML caching | Send every SPA entry HTML response with `Cache-Control: no-cache` so caches revalidate it and browsers load the current image’s hashed assets after a newer image starts. Verify the header against the packaged application at `/` and on a nested-route direct link. | [Vite load error handling](https://vite.dev/guide/build.html#load-error-handling) · [RFC 9111 no-cache](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.4) |
| PC-11 | HTTP | SPA | Backend and asset separation | Keep backend endpoints, authentication endpoints and static assets handled separately, preserving their normal responses and errors. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-12 | HTTP | SPA | Packaged verification | Verify direct navigation and reload against the packaged application, including unknown API paths and missing assets. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-13 | Database | SQLite | Persistence | Mount the SQLite data directory on a Docker-managed local named volume by default. Document how to bind-mount a local host directory at the same container path instead. Include bind-mount ownership and permission setup in the application README. | [Docker volumes](https://docs.docker.com/engine/storage/volumes/) · [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) |
| PC-14 | Database | Alembic | Migration execution | On production application-container startup, run `alembic upgrade head` before starting Uvicorn. If migration fails, exit with a non-zero status. Run migrations once per container startup. | [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html) · [FastAPI container startup](https://fastapi.tiangolo.com/deployment/docker/) |
| PC-15 | Database | Alembic | Upgrade coordination | Document stopping the application container before upgrades that change the schema, so application requests and scheduled jobs finish or stop before migrations begin. | [Alembic upgrades](https://alembic.sqlalchemy.org/en/latest/tutorial.html) |
| PC-16 | Deployment | Hosting | Single host | Support running the application on one Docker host. | [Compose in production](https://docs.docker.com/compose/how-tos/production/) |
| PC-17 | Deployment | Hosting | Operator setup | Document connecting its HTTP endpoint to an operator-managed reverse proxy. The operator supplies the host, domain, DNS and HTTPS. | [Compose in production](https://docs.docker.com/compose/how-tos/production/) · [FastAPI HTTPS deployment](https://fastapi.tiangolo.com/deployment/https/) |
| PC-24 | Operations | Health | Container and browser checks | Use this endpoint for the production image’s Docker health check and the home page’s API connectivity check through the generated client. A successful response after container startup indicates that the startup migrations completed and FastAPI is serving. | [Docker HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck) |
| PC-31 | Deployment | Compose | Service definition | Ship a one-service `compose.yaml` in generated projects. After successful migrations, run the web application with its in-process scheduler. | [Compose application model](https://docs.docker.com/compose/intro/compose-application-model/) |
| PC-32 | Deployment | Compose | Restart policy | Set `restart: unless-stopped` in the Compose service. Document automatic recovery after container exit or Docker restart, and intentional operator stops. | [Compose restart](https://docs.docker.com/reference/compose-file/services/#restart) |
| PC-33 | Deployment | Compose | HTTP publication | Publish the application’s HTTP port on the host’s network interfaces by default so a browser on another machine can reach it using the Docker host’s address. | [Compose ports](https://docs.docker.com/reference/compose-file/services/#ports) |
| PC-35 | Deployment | Compose | Operator launch | The operator downloads the generated project’s `compose.yaml`, whose `image:` is `ghcr.io/<owner>/<repo>:latest`, and runs `docker compose up -d` in that directory. Compose pulls the image and mounts the default local named volume containing the application SQLite database. No source checkout or local build is required. To run a newer image, the operator runs `docker compose pull` and then `docker compose up -d`. | [Compose up](https://docs.docker.com/reference/cli/docker/compose/up/) · [Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/) |
| PC-38 | Database | SQLite | Snapshot command | Document and ship an on-demand backup command an operator can run from the Compose deployment without a source checkout. It writes a consistent snapshot of the running database to an operator-selected destination outside the application data volume. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-39 | Database | SQLite | Restore verification | Document and test restoring into a fresh volume with the application container stopped, restarting it and verifying the recovered data. | [Python SQLite backup](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Connection.backup) · [SQLite online backup API](https://sqlite.org/backup.html) |
| PC-40 | Database | SQLite | Scheduling | Each deployment owns backup scheduling. |  |
| FE-19 | Testing | Playwright | Packaged application smoke test | In CI, run a small smoke test against the built release image to verify that it serves the React UI and FastAPI API together. Extend the packaged-app smoke test with the SPA delivery direct-link/reload and backend/static-path separation checks. | [Playwright base URL and web server](https://playwright.dev/docs/test-webserver) |

## 9. Evidence

Checked 2026-11-26.

- **E4-01** `app.frontend()` (FastAPI 0.165.0: https://fastapi.tiangolo.com/tutorial/frontend/; source `fastapi/applications.py`, `fastapi/routing.py`, `tests/test_frontend.py`).
  - Signature: `frontend(path, *, directory, fallback="auto", check_dir="auto")`.
  - "**FastAPI** checks *path operations* first. The frontend files are checked only if no normal route matched, so your API won't be affected."
  - "**FastAPI** uses this fallback only for `GET` and `HEAD` requests that explicitly accept HTML with `Accept: text/html` or `Accept: application/xhtml+xml` … Missing files like JavaScript, CSS, and images still return `404`."
  - "Requests with other methods, like `POST` or `PUT`, to paths that only match the frontend fallback also return `404`."
  - The 404 is raised as `HTTPException(status_code=404)`. `test_index_fallback_requires_explicit_html_acceptance` covers `("/api/missing", "application/json")`. Frontend routes are excluded from OpenAPI (`test_frontend_routes_are_not_in_openapi`).
- **E4-02** Middleware on frontend responses (same source). `frontend()` has no headers parameter. The guide says: "Frontend responses run inside the normal **FastAPI** application, so HTTP middleware applies to them."
- **E4-03** uv in Docker (https://docs.astral.sh/uv/guides/integration/docker/, uv 0.13.10).
  - `COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/`; "it is best practice to pin to a specific uv version".
  - `ENV UV_NO_DEV=1` with "Sync the project into a new environment, asserting the lockfile is up to date" / `RUN uv sync --locked`.
  - `ENV UV_COMPILE_BYTECODE=1`; `ENV UV_LINK_MODE=copy`.
  - "`--no-editable` can be used to include the project in the synced virtual environment from one stage, then copy the virtual environment alone (and not the source code) into the final image."
- **E4-04** No curl or wget in `python:3.15-slim-trixie` (https://github.com/docker-library/python/blob/f4c67ece208dead594e43628d22e3c6027dd97ab/3.15/slim-trixie/Dockerfile). The runtime install lists only `ca-certificates`, `netbase` and `tzdata`. `wget` is a build dependency removed by `apt-get purge -y --auto-remove`.
- **E4-05** Node image and LTS status.
  - Docker Hub `node` supported tags include "`26-slim`, `26-trixie-slim`, …, `lts-trixie-slim`" (26.13.1, pushed 2026-11-24).
  - The Node.js Release schedule lists "| [26.x][] | **Active LTS** | [Lithium][] | 2026-05-05 | 2026-10-28 | 2027-10-20 | 2029-04-30 |" (https://github.com/nodejs/Release).
- **E4-06** Installing pnpm.
  - https://pnpm.io/installation: "You can also install the `pnpm` package globally with npm, which needs Node.js 18 or newer: `npm install -g pnpm@latest`".
  - https://pnpm.io/continuous-integration: "Do not use Corepack."
  - The Corepack README says "Corepack is distributed with Node.js from version 14.19.0 up to (but not including) 25.0.0".
  - The Node v25.0.0 release notes say "stop distributing Corepack".
- **E4-07** Volume population (https://docs.docker.com/engine/storage/volumes/; moby docker-v29.10.1 source).
  - "If you mount an _empty volume_ into a directory in the container in which files or directories exist, these files or directories are propagated (copied) into the volume by default."
  - `daemon/container/container_unix.go`: "copyExistingContents copies from the source to the destination and ensures the ownership is appropriately set". The vendored `continuity/fs/copy.go` applies `os.Chmod(dst, stat.Mode())` and `os.Lchown(name, int(st.Uid), int(st.Gid))`. The documentation does not mention ownership; the source shows it.
- **E4-08** Compose restart, grace and health (https://docs.docker.com/reference/compose-file/, Compose v5.8.0).
  - "`unless-stopped`: The policy restarts the container irrespective of the exit code but stops restarting when the service is stopped or removed."
  - "`stop_grace_period` specifies how long Compose must wait when attempting to stop a container if it doesn't handle SIGTERM … before sending SIGKILL."
  - "It works in the same way, and has the same default values, as the HEALTHCHECK Dockerfile instruction set by the service's Docker image."
- **E4-09** Compose `exec` and `run` (https://docs.docker.com/reference/cli/docker/compose/exec/ and …/run/).
  - "`-T`, `--no-tty` … Disable pseudo-TTY allocation. By default 'docker compose exec' allocates a TTY."
  - "Commands you use with run start in new containers with configuration defined by that of the service, including volumes".
  - "the `docker compose run` command does not create any of the ports specified in the service configuration".
- **E4-10** `docker compose down` (https://docs.docker.com/reference/cli/docker/compose/down/). "`-v`, `--volumes` … Remove named volumes declared in the "volumes" section of the Compose file"; by default only containers and networks are removed.
- **E4-11** Optional `env_file` (https://docs.docker.com/reference/compose-file/container-spec/#env_file). "When `required` is set to `false` and the `.env` file is missing, Compose silently ignores the entry." (Docker Compose 2.24.0 and later.)
- **E4-12** `up --wait` (https://docs.docker.com/reference/cli/docker/compose/up/). "With `--wait`, the command exits once the services are running or healthy, and leaves them running."
- **E4-13** Local `latest` under `up` (Compose v5.8.0 `pkg/compose/pull.go`, `mustPull`). With the default policy, `up` pulls only when the image is absent locally: `_, ok := images[service.Image]` / `return !ok, nil`. The documentation sentence "The `latest` tag is always pulled even when the `missing` pull policy is used" applies only to `docker compose pull` (`shouldPullImage`). Hence the README's `pull`, then `up -d`.
- **E4-14** Merging Compose files (https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/). "For single-value options like `image`, `command` or `mem_limit`, the new value replaces the old value." Also: "For the multi-value options `ports`, `expose`, … Compose concatenates both sets of values".
- **E4-15** Default publish address (docker/docs `content/reference/compose-file/workload-spec.md`, `ports`; https://docs.docker.com/engine/network/port-publishing/).
  - "`HOST` is `[IP:](port | range)` (optional). If it is not set, it binds to all network interfaces (`0.0.0.0`)."
  - "If you do not specify a host IP (such as `127.0.0.1`), Docker binds to all interfaces (`0.0.0.0`), bypassing host firewall rules."
- **E4-16** Task `defer` (go-task v3.54.0, https://taskfile.dev/docs/guide/errors-and-cleanup#cleanup-with-defer). "Once Task reaches that entry in `cmds`, it registers the command to run when the task finishes, including if a later command fails."
- **E4-18** The frontend router dependency. Probed with FastAPI 0.165.0 and Starlette 1.10.0 on CPython 3.15.
  - GET/HEAD catch-all `"/api/{path:path}"` routes turned `GET /api/owners/` from 307 into 404, `POST /api/does-not-exist` from 404 into 405, and `GET /auth/logout` (a POST-only route) from 405 into 404. They also shadowed GET routes added later.
  - `router.frontend()` on an `APIRouter(dependencies=[Depends(not_reserved)])` kept the 307, the 404, and the 405 with `Allow: POST`. It returned 404 for GET and HEAD `/api/does-not-exist` with `Accept: text/html`, and left the OpenAPI schema unchanged.
  - `app.frontend()` with defaults returned 200 `index.html` for `/assets/missing.js` with `Accept: text/html`, and 404 with `Accept: */*`. Its 405 carried no `Allow` header.
- **E4-17** Uvicorn signal handling (uvicorn 0.54.0 `uvicorn/server.py`). `handle_exit` sets `self.should_exit = True` for SIGINT and SIGTERM. Shutdown then drains and runs the lifespan shutdown (E2-03).

## 10. Left to the builder

- The exact `HEALTHCHECK` interval, timeout and retries. The start period must cover startup migrations.
- How each packaged test waits for container state, for example by polling `docker compose ps --format json`.
- The nested route path used for direct-link checks. It must be one the SPA does not define, so the router's not-found page is the expected result.
