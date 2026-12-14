<!-- >>> template -->
# spa-react-python

A template for a React single-page application and a FastAPI backend, served from one container image. This repository is the application at its root; `task init` removes the template layer in place and leaves the application.

## What the template provides

- **Backend:** a FastAPI application with settings, structured logging, one launcher, Problem Details errors, SQLite through SQLAlchemy and Alembic, an `owners` example, a shared outbound client and `GET /healthz`.
- **Frontend:** a React SPA that talks to FastAPI only through a client generated from the backend's OpenAPI schema, with type, lint, format, unit, browser and contract checks, and `task dev` for local development.
- **Production image and Compose deployment:** one non-root container image that serves the SPA and the API from one origin, migrates its SQLite database on a named volume before serving, recovers on its own, stops within its budget and can be backed up and restored. `compose.yaml` runs it from a download, and `task image:check` checks the image itself.
- **Observability:** Prometheus metrics on a port of their own, which is not published, and traces, metrics and logs exported to your own OpenTelemetry backend once the standard `OTEL_*` variables name it. Every log line written during a request carries its trace, and authentication parameters in URLs never reach logs or telemetry. The browser sends its own logs and traces to a destination configured at run time.
- **Scheduled jobs:** an APScheduler `AsyncIOScheduler` inside the single Uvicorn process, started and stopped by the lifespan. Every job is registered through one helper that requires an explicit timezone, overlap, missed-run and coalescing policy, and job failures land in the structured logs.
- **CI, release and dependency automation:** GitHub Actions checks every change, and the image, on Linux on amd64. Each merge to `main` publishes the tested image as `ghcr.io/<owner>/<repo>:latest` with provenance and an SPDX SBOM, and Dependabot's updates merge themselves only after every check passes.

## How the template is laid out

The repository is the application. The template is layered on top of it in two ways, and `task init` removes both:

- `initializer/` (the initializer and its tests), `LICENSE` and `SECURITY.md` are deleted.
- Marked blocks in other files are removed, markers included. A marker is a whole line holding only a comment prefix (`#` in YAML and Taskfiles, `<!--` and `-->` in Markdown), then `>>> template` to open a block or `<<< template` to close it. Blocks do not nest, and nothing else shares a marker's line. This section of the README is one such block.

## Template prerequisites

- [git](https://git-scm.com/)
- [Task](https://taskfile.dev/)
- [uv](https://docs.astral.sh/uv/)
- The GitHub CLI, [gh](https://cli.github.com/), signed in.

## Path 1: from a clone of the template

```sh
git clone https://github.com/trackness/spa-react-python.git
cd spa-react-python
task init -- --repo my-app --visibility private
```

Omit either flag and init asks for it. It runs `gh repo create <owner>/my-app --template trackness/spa-react-python --private --clone` in the parent directory, where `<owner>` is the account `gh` is signed in as, then initializes the clone `../my-app` as described below.

## Path 2: from a repository created on GitHub

On GitHub, choose **Use this template**, clone the new repository, then run the initializer in the clone:

```sh
task init
```

Until init runs, a repository made this way publishes no image: `release.yml` builds only in the template repository itself (for the template jobs in `ci.yml`, see [Template repository setup](#template-repository-setup)).

## What init does

Before writing anything, init refuses to run, and changes nothing, if the working tree is not clean, if `origin` is not a GitHub repository it can read (over HTTPS or SSH, an SSH host alias included), if a template marker is unpaired or nested, or if the owner and repository break the rules under [Identifiers](#identifiers). It then:

- removes the template layer (see [How the template is laid out](#how-the-template-is-laid-out));
- replaces the image `ghcr.io/trackness/spa-react-python`, the name `SPA React Python` and the slug `spa-react-python` with the application's own, leaving `trackness/spa-react-python` alone;
- through `gh`, posts the ruleset in `.github/required-checks.json` (see [Required checks](#required-checks)); GitHub Free allows this only for a public repository; for a private one, init says so and carries on;
- through `gh`, posts the policy in `.github/lockfile-policy.json`, so workflows run only with their actions locked in `.github/workflows/actions.lock`;
- through `gh`, turns on Dependabot alerts and security updates, private repository or not;
- commits the result as `feat: initial application` and pushes it with `git push -u origin HEAD`.

When a `gh` or `git` step fails, init says which one and prints the commands that finish the job, then carries on with the steps that do not depend on it. A refusal before writing leaves the tree as it was. A run that fails while writing stops with an error and leaves what it wrote, with `initializer/` already removed: `git reset --hard && git clean -fd` undoes the partial write, and `task init` can then run again.

## Identifiers

- The owner and the repository use only letters, digits, `.`, `_` and `-`, start and end with a letter or digit, and separate them only with `.`, `_`, `__` or a run of `-`.
- The application is named after the repository exactly as written in `origin`.
- The slug is the repository name by [Python's name normalization](https://packaging.python.org/en/latest/specifications/name-normalization/): lowercased, with each run of `.`, `_` and `-` turned into one `-`, so `my__app` gives `my-app`. It names the Python and npm projects and the default telemetry service name.
- The image is `ghcr.io/<owner>/<repo>`, lowercased.

## Template tasks

The root `Taskfile.yml` holds these in a marked block:

- `task init` turns this checkout into an application.
- `task template:test` runs the initializer's tests, which include running init on a copy.
- `task template:verify` initializes an application in a temporary directory and runs its own setup and check tasks.
- `task template:verify:image` does the same and runs the application's `image:check`; it needs Docker.

## Template repository setup

The repository's **Template repository** setting must be on, which needs admin permission. The template jobs below run only when it is. **Private vulnerability reporting** must be on too, because `SECURITY.md` sends reporters there.

`.github/workflows/ci.yml` runs as described under [Repository setup](#repository-setup), plus two jobs that exist only in the template repository: `template` runs `task template:test` and `task template:verify`, and `template-image` runs `task template:verify:image` (see [Template tasks](#template-tasks)). Here the `auto-merge` job waits for all four.

Required checks: add a ruleset on `main` like `.github/required-checks.json`, but requiring exactly `checks`, `image`, `template` and `template-image`. The template repository also has the lockfile policy in `.github/lockfile-policy.json`, which init applies only to applications; `gh api repos/<owner>/<repo>/actions/policies --input .github/lockfile-policy.json`, from the repository's root, applies it. Dependabot's pull requests here run the same checks and merge as described under [Dependabot updates merge themselves](#dependabot-updates-merge-themselves).

Dependencies: Dependabot covers the application as described under [Updating toolchain versions](#updating-toolchain-versions), plus `initializer/` from the template block. So new projects start from current dependencies and actions.

## Template licence

MIT, in `LICENSE`. For the application's licence and notices, see [Licence](#licence).

<!-- <<< template -->
# SPA React Python

Built on the [trackness/spa-react-python](https://github.com/trackness/spa-react-python) template.

## Prerequisites

- git.
- [Task](https://taskfile.dev/docs/installation/), the entry point for every command in this application.
- [uv](https://docs.astral.sh/uv/), which downloads CPython 3.15 when it is missing.
- [pnpm](https://pnpm.io/installation) at exactly the version in `frontend/package.json` under `devEngines.packageManager`, installed with pnpm's standalone installer and `PNPM_VERSION` set to that version.
- [gh](https://cli.github.com), for `task check`, which installs the `github/gh-actions-lock` extension when it is missing.
- Docker with Docker Compose 2.24.0 or later (see [Running it](#running-it)), for `task image:build` and `task image:check`.

Node.js needs no separate install: pnpm installs the version `devEngines.runtime` declares into the project.

## Getting started

- `task setup` installs the backend and frontend dependencies and the Chromium build the browser tests use, and migrates the local SQLite database, without starting servers.
- On Linux, Chromium also needs system libraries: run `pnpm --dir frontend exec playwright install-deps chromium` once (it asks for `sudo`).
- pnpm asks before a dependency may run build scripts or provide agent skills. The answers are in `frontend/pnpm-workspace.yaml`. When pnpm reports packages awaiting approval, answer with `pnpm approve` in `frontend/` and commit the file. The same file's `trustPolicy` refuses a release with weaker proof of origin than the package's earlier ones, and its `overrides` replace two vulnerable versions that Hey API pins.
- `task dev` runs setup first whenever a manifest, lockfile or migration has changed since it last succeeded, then starts Uvicorn with reload and Vite with hot module replacement, and prints the URL to open, `http://localhost:5173` by default.
- First-page check: open that URL. The page shows the application's name at once, then "API connected". "Connecting to API…" means the request is in flight, and "Couldn’t reach the API" means the browser could not reach FastAPI through Vite's proxy.
- Ports: `FRONTEND_PORT` changes Vite's port, and Vite stops rather than pick another if it is taken. Vite proxies `/api/`, `/healthz` and `/runtime-config.js` to the backend's `PORT`, so the browser always uses origin-relative URLs. To run the backend on another port, set `PORT` in the environment (`PORT=8001 task dev`), not in `backend/.env`, which Vite does not read.
- Stopping: Ctrl-C stops both servers, after in-flight requests drain and application cleanup runs within the [shutdown budget](#shutdown-budget). A second Ctrl-C forces an immediate exit and skips that cleanup.

## Checks

- `task check` runs every check that needs no Docker, in order: the backend checks; ESLint; Prettier; the TypeScript 7 type check (route tree generated first); the Vitest `unit` and `browser` projects with coverage; `check:api` (the committed schema and client match a fresh export); `check:actions-lock` (every action a workflow uses, directly or through a composite action, has an entry in `.github/workflows/actions.lock`); `check:workflows` (zizmor over the workflows, composite actions and Dependabot config); and `check:dev` (`task dev` at a pseudo-terminal on free ports, the first page in Chromium, then Ctrl-C, and again with one server failing).
- `task --list` shows every task with its description, and any single check can run on its own, for example `task frontend:test`.
- Coverage is informational: from `frontend/`, `pnpm exec vitest run --coverage` prints line and branch coverage, without the generated client and route tree.
- Browser tests run headless. The contract tests start their own backend on a free port, against a temporary database.
- `task frontend:e2e` runs the Playwright `dev` project against a running instance at `BASE_URL`, by default `task dev` at `http://localhost:5173`, or at `FRONTEND_PORT` when that is set, so start `task dev` first.
- `task image:check` builds the production image (`task image:build`) and runs the packaged checks against it through `compose.yaml`:
  - the Playwright `packaged` project: UI and API together, and a nested-route direct link;
  - the pytest `packaged` suite: non-root user, metrics only inside the Docker network, stop within the budget, backup and restore.

  It publishes the application on a free port, and removes its containers and volume afterwards. `CHECK_IMAGE=<image> task image:check` checks an existing image instead of building one.
- `task format` applies Ruff and Prettier.

## API client

`frontend/src/client/` and `frontend/openapi.json` are generated and committed. After any change to the backend's routes or models, `task api:generate` exports the schema from the code, without a running server, and regenerates the client; commit both with the API change. `task check:api` fails when they are stale.

## Configuration

The backend reads its settings from environment variables when it starts. In development they can also go in `backend/.env`, which the backend loads into its own environment at startup without overriding a variable already set, so a variable set in the environment wins over the file. An invalid value stops startup with an error naming the setting. So does an empty one, except for `FORWARDED_ALLOW_IPS` (see [Reverse proxy](#reverse-proxy)) and the `OTEL_*` and `FRONTEND_OTEL_*` variables, where empty means unset.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `data/app.db` | The SQLite file, relative to the working directory, which is `backend/` for every task; its directory is created if missing. |
| `HOST` | `127.0.0.1` | The address the server listens on. |
| `PORT` | `8000` | The port the server listens on. |
| `LOG_LEVEL` | `INFO` | The log level, applied to every logger. |
| `SHUTDOWN_DRAIN_TIMEOUT` | `10` | Seconds to wait for in-flight requests after a stop signal; see [Shutdown budget](#shutdown-budget). |
| `SHUTDOWN_CLEANUP_TIMEOUT` | `15` | Seconds allowed for application cleanup after in-flight requests drain; see [Shutdown budget](#shutdown-budget). |
| `FORWARDED_ALLOW_IPS` | see [Reverse proxy](#reverse-proxy) | The proxies whose forwarded headers are trusted. |
| `STATIC_DIR` | unset | The directory of the built SPA that FastAPI serves at every path the API does not claim. It stays unset in development, where Vite serves the SPA. |

Each feature keeps its own prefixed settings, described in its own section.

The production image sets `DATABASE_PATH=/data/app.db`, `HOST=0.0.0.0`, `STATIC_DIR=/app/static` and `OTEL_EXPORTER_PROMETHEUS_HOST=0.0.0.0`. In a deployment, settings go in a `.env` file beside `compose.yaml`, one `NAME=value` per line, and `docker compose up -d` applies them by recreating the container. `PORT` also moves the port the application listens on inside the container, and `compose.yaml` publishes it on host port `HOST_PORT`, 8000 unless set.

A change takes effect only when the server starts, so restart the launcher (`task backend:dev`, or `python -m app.launcher` in `backend/`) or recreate the container (`docker compose up -d`). Hot reload restarts application code, not server configuration.

### Shutdown budget

On a stop signal the server stops accepting requests and waits up to `SHUTDOWN_DRAIN_TIMEOUT` seconds for in-flight requests, then gives application cleanup up to `SHUTDOWN_CLEANUP_TIMEOUT` seconds. The budget is their sum, 25 seconds by default; work still running when it is spent may be interrupted. Telemetry not yet exported is sent last.

`compose.yaml` sets `stop_grace_period: 30s`, which exceeds the default 25-second budget. Docker kills anything still running after 30 seconds. If you raise either timeout so that their sum reaches 30 seconds, raise `stop_grace_period` above it.

## Reverse proxy

Behind a reverse proxy, Uvicorn takes the client address and scheme from `X-Forwarded-For` and `X-Forwarded-Proto`, but only from sources listed in `FORWARDED_ALLOW_IPS`. The default trusts loopback only (`127.0.0.1`, `::1`), as Uvicorn's own does. A proxy that reaches the application from any other address, which includes one in another container and usually one on the Docker host, is ignored until you name it: set `FORWARDED_ALLOW_IPS` in the deployment's `.env` to the address the application sees the proxy connect from, or to its network. For a proxy in another container that is the container's address on the network they share; for one on the Docker host it is the gateway of the application's Compose network, not `127.0.0.1`. Until you name it, that address is the client in the access lines of `docker compose logs app`. Docker assigns the subnet, so yours can differ from this example: `FORWARDED_ALLOW_IPS=172.18.0.0/16`.

Any caller in an allowed network can supply forwarded information, and so claim any client address or scheme. Name the proxy's own address where other hosts share its network.

The value replaces the whole default: a comma-separated list of addresses and CIDR ranges trusts only those, `*` trusts every source, and an empty value (`FORWARDED_ALLOW_IPS=`) trusts none.

## Error responses

Every API error is an [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) Problem Details object served as `application/problem+json`: `type` (always `about:blank`), `title` (the HTTP status phrase, or for a code with no registered phrase its RFC 9110 class name, such as `Client Error` for 499), `status`, and `detail` when there is something safe to say. An unexpected failure returns 500 with no detail, and its traceback goes to the backend log.

Request validation failures return 422 with the detail `Request validation failed.` and an `errors` extension member, which the OpenAPI schema documents as `ValidationProblem`. Each entry names one invalid input: `location` (`body`, `query`, `path`, `header` or `cookie`), `pointer` (an [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html) JSON Pointer within that location, such as `#/pets/0/lives`; `#` for a body that is not valid JSON) and `detail` (the validation message). For example, a request body whose first pet is a cat with `lives` set to 10 gets:

```json
{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Request validation failed.",
  "errors": [
    {
      "detail": "Input should be less than or equal to 9",
      "pointer": "#/pets/0/lives",
      "location": "body"
    }
  ]
}
```

Clients must ignore extension members they do not recognize.

An outbound call that fails, and that the application lets propagate, returns 504 (Gateway Timeout) when it timed out and 502 (Bad Gateway) otherwise, with no upstream details in the body.

## Deployment

The application ships as one image, `ghcr.io/trackness/spa-react-python:latest`, run by one Compose service, `app`, on one Docker host. Reverse proxies and telemetry destinations stay outside the deployment and are reached through settings.

On the published port, FastAPI answers the API under `/api/`, whose OpenAPI schema is `/api/openapi.json`, with a 404 for unknown paths there. It also answers `/healthz`, `/runtime-config.js`, and `/docs`, `/docs/oauth2-redirect` and `/redoc`, its interactive API documentation. Every other path goes to the SPA. [Metrics](#metrics) are on a second port, 9464, which needs no login and which `compose.yaml` does not publish.

### Running it

Copy this repository's `compose.yaml` into an empty directory on the Docker host, optionally create `.env` beside it (see Configuration), then run `docker compose up -d` in that directory. Compose pulls the image and creates the named volume for the database. No source checkout or build is needed. If the package is private, [sign the host in to ghcr.io](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry#authenticating-to-the-container-registry) with `docker login ghcr.io` first. The host needs Docker Compose 2.24.0 or later, for the optional `.env` entry in `compose.yaml`.

The host port, `HOST_PORT`, is published on every host interface, so other machines reach `http://<docker-host>:<HOST_PORT>`. A published port is open to other machines, and Docker diverts its traffic before it reaches `ufw`, so `ufw` rules do not block it. To keep the application local, for example behind a reverse proxy on the same host, change the mapping in `compose.yaml` to `"127.0.0.1:${HOST_PORT:-8000}:${PORT:-8000}"`.

### Startup and health

Every start runs `alembic upgrade head` before the server begins serving. If a migration fails, the container logs `startup migration failed` with the cause and exits with status 1, and Docker keeps restarting it until the cause is fixed. `docker compose logs app` shows the error.

`docker compose ps` shows `health: starting` until `/healthz` first answers, then `healthy`, which means migrations completed and FastAPI is serving. It shows `unhealthy` after three failed checks in a row.

### Updating

Note the digest of the image you run, which `docker image inspect --format '{{index .RepoDigests 0}}' ghcr.io/trackness/spa-react-python:latest` prints as `ghcr.io/trackness/spa-react-python@sha256:<digest>`. Run `docker compose pull`, then back up the database (see Backup and restore), because a new image may migrate it in place, then run `docker compose up -d`. It stops the running container within the [shutdown budget](#shutdown-budget) before the new one starts, migrates and serves. `docker compose up -d` alone keeps a `latest` image already on the host.

Every published image stays in the package under its digest after `latest` moves on. To go back to the image you noted, set `image:` in `compose.yaml` to it and run `docker compose up -d`. If the newer image migrated the database, the older one fails its startup migration, so restore the backup you took before the update (see Backup and restore). While `image:` names a digest, `docker compose pull` keeps that image; set it back to `:latest` to update again.

### Restarts and stopping

With `restart: unless-stopped`, the container starts again after it exits for any reason and after Docker or the host restarts. After `docker compose stop` or `docker compose down` it stays stopped, across Docker restarts too, until you run `docker compose up -d`. `docker compose stop` lets requests drain and cleanup run within the [shutdown budget](#shutdown-budget).

### Data

The database is `/data/app.db` on the named volume `data`. `docker compose down` keeps the volume; `docker compose down --volumes` deletes it. Compose prefixes the volume's name with the deployment directory's name, so after a rename of that directory the application starts with a new, empty volume. The old one remains, and returns with the old name. To rename for good, back up before and restore after.

Run without Compose and without a mount at `/data`, the image keeps the database in an anonymous volume. Removing the container leaves that volume behind (`docker run --rm` and `docker rm --volumes` delete it), but a new container gets a new, empty one, so name a volume to keep the data: `docker run -v <name>:/data …`.

To keep the database in a host directory instead, replace `- data:/data` with `- ./data:/data` in `compose.yaml` and prepare the directory. The application runs as UID 10001 and GID 10001 and must own it. Run each command on its own:

- `mkdir data`
- `chmod 0750 data`
- `sudo chown 10001:10001 data`

### Backup and restore

To back up, run this in the deployment directory while the service runs:

- `docker compose exec -T app python -m app.backup > app-backup.db`

It writes a consistent, integrity-checked snapshot of the live database, using SQLite's online backup API, to the file you name, outside the data volume. `-T` keeps the output binary-clean, and log lines go to standard error. A non-zero exit status means the file is not a backup. The shell empties the named file before the command starts, so a failed run destroys whatever backup was already under that name: write each backup to a new file name, and keep the previous one until the new one succeeds. No source checkout is needed.

Each deployment schedules its own backups, for example with cron on the host. The application schedules none.

To restore, run each command in the deployment directory, in order. Step 1 deletes the data volume and with it the current database. First save the current database to a different file than the snapshot you are restoring. This command works whether or not the service is running:

- `docker compose run --rm --no-deps -T app python -m app.backup > app-before-restore.db`

In step 2, `app-backup.db` stands for the snapshot you are restoring.

If you keep the database in a host directory instead of the named volume (see Data), step 1 deletes nothing. Before step 2, move the old directory away with `sudo mv data data-before-restore`, and prepare a new `data` directory as described under Data.

| Step | Command | What it does |
|---|---|---|
| 1 | `docker compose down --volumes` | Stops the container and deletes the data volume. |
| 2 | `docker compose run --rm --no-deps -T app python -m app.restore < app-backup.db` | Creates a fresh, correctly owned volume, loads the snapshot into it and publishes no ports. |
| 3 | `docker compose up -d` | Starts the service. If step 2 failed, do not run this step: starting the service would create a new empty database, and restore would then refuse. Fix the cause and run step 2 again. |
| 4 | Wait until `docker compose ps` shows `healthy`, then open `http://<docker-host>:<HOST_PORT>/api/owners`, or the application's own pages | Confirms the recovered data. |

`restore` refuses to overwrite an existing database and rejects input that is empty or not an intact SQLite database. In each case it exits with status 1 and leaves nothing behind.

### Behind a reverse proxy

Point your reverse proxy at `http://<docker-host>:<HOST_PORT>`. You supply the host, domain, DNS and HTTPS. Set `FORWARDED_ALLOW_IPS` as [Reverse proxy](#reverse-proxy) describes, or redirects use `http` and logs show the proxy as the client. With the loopback mapping from [Running it](#running-it), a proxy on the same host uses `http://127.0.0.1:<HOST_PORT>`.

## Publishing

Each push to `main`, a merge included, runs `.github/workflows/release.yml`. It builds the image from the head of `main` for `linux/amd64`, runs `task image:check` against it, and only then pushes it as `ghcr.io/trackness/spa-react-python:latest`, replacing the previous `latest`. No other tag, version or GitHub Release is published, and pull requests publish nothing. To start it by hand, for example after the `auto-merge` job merged an update but could not start it, choose the `release` workflow in the repository's Actions tab and **Run workflow** on `main`.

The project is checked and published for one platform, Linux on amd64. An image you build on your own machine, with `task image:build` or `task image:check`, is built for that machine instead, and the published image runs on an Apple-silicon Mac under emulation.

The image carries BuildKit provenance (`mode=max`) and an SPDX SBOM of its runtime image, which these commands print:

- `docker buildx imagetools inspect ghcr.io/trackness/spa-react-python:latest --format '{{json .Provenance}}'`
- `docker buildx imagetools inspect ghcr.io/trackness/spa-react-python:latest --format '{{json .SBOM}}'`

Releases run one at a time. When several merges land close together, GitHub cancels the waiting runs that a newer one replaces, and the last run publishes them all. Re-running an old release publishes the head of `main`, not the old commit; to go back to an older image, see [Updating](#updating).

The workflow authenticates with `GITHUB_TOKEN` and the `packages: write` permission, and publishing from the workflow links the package to the repository.

Package visibility is a one-time setting. Public Container registry packages can be pulled without signing in; a private one needs the login in [Running it](#running-it). An admin of the package makes it public in the package's settings: Package settings → Danger Zone → Change visibility → Public. GitHub's documentation disagrees on whether a package published from a workflow starts with the repository's visibility, so check the package's visibility after the first release.

## Telemetry

The backend uses [FastAPI's own OpenTelemetry support](https://fastapi.tiangolo.com/advanced/opentelemetry/), and `backend/app/telemetry.py` adds database queries, outbound requests, logs and Prometheus metrics to it. It needs no configuration: until a variable names a destination, nothing is sent anywhere, the log goes to stdout and Prometheus can scrape [the metrics port](#metrics).

To export traces, metrics and logs, point the application at an OpenTelemetry Collector or any backend that accepts OTLP over HTTP:

```
OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318
OTEL_EXPORTER_OTLP_HEADERS=authorization=Bearer%20<token>
```

These are OpenTelemetry's standard variables, read by its libraries: see its [exporter](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/) and [general](https://opentelemetry.io/docs/languages/sdk-configuration/general/) settings for the rest. The ones most often needed, with this application's defaults:

| Variable | Default | Purpose |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | unset | The base URL for every signal; `/v1/traces`, `/v1/metrics` and `/v1/logs` are appended. `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, and the same for `METRICS` and `LOGS`, is the full URL for one signal. |
| `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER` | `otlp` | `none` stops the export of that signal. Use no other value. |
| `OTEL_SERVICE_NAME` | `spa-react-python` | The backend's service name; the browser's is the same with `-web` added, so a trace shows which side each span ran on. A `service.name` in `OTEL_RESOURCE_ATTRIBUTES` works too. |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | `3` | Seconds one export may take. A Collector that is down, or accepts connections and never answers, delays a stop by several times this. If that outlasts `stop_grace_period`, Docker kills the container, and only unsent telemetry is lost. |
| `OTEL_EXPORTER_PROMETHEUS_HOST`, `OTEL_EXPORTER_PROMETHEUS_PORT` | `localhost`, `9464` | The address [Prometheus metrics](#metrics) are served on. The image sets the host to `0.0.0.0`. |
| `OTEL_SEMCONV_STABILITY_OPT_IN` | `http,database` | Gives spans OpenTelemetry's current attribute names, such as `db.query.text`. |

**Do not set `OTEL_METRICS_EXPORTER=prometheus`.** The [metrics port](#metrics) is always on and needs no variable. With `OTEL_EXPORTER_OTLP_ENDPOINT` set, any value but `otlp` or `none` stops the export of traces and logs as well. So does a protocol other than `http/protobuf`, or an endpoint without `http://` or `https://`. The application starts all the same and logs `FastAPI automatic telemetry configuration failed` with the reason.

To verify, request `/healthz`, copy `otelTraceID` from its line in `docker compose logs app`, and search for that trace in your backend.

### Metrics

Prometheus can get the same metrics by either route. Choose one, or every series arrives twice:

- Scrape: the application serves metrics at `http://localhost:9464/metrics`, and in a container on port 9464 for the other containers on its networks. They need no login, so never route them through a public reverse proxy.
- Push: export to a Collector, or straight to Prometheus started with [`--web.enable-otlp-receiver`](https://prometheus.io/docs/guides/opentelemetry/) by setting `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://<prometheus>:9090/api/v1/otlp/v1/metrics`. Metrics are pushed every 60 seconds.

To scrape from a Prometheus container on the same Docker host, put it on the application's network. Compose names the network and the container after the deployment directory, here `my-app`:

```yaml
# Prometheus's compose.yaml
services:
  prometheus:
    image: prom/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    networks: [my-app_default]
networks:
  my-app_default:
    external: true
```

```yaml
# prometheus.yml
scrape_configs:
  - job_name: my-app
    static_configs:
      - targets: ["my-app-app-1:9464"]
```

To scrape from another machine, publish the port on a private address of the Docker host, by adding a line such as `- "10.0.0.5:9464:9464"` under `ports:` in the application's `compose.yaml`, and use `10.0.0.5:9464` as the target. Every machine that reaches that address can read the metrics. For a Prometheus that runs on the Docker host itself, outside a container, use `127.0.0.1` instead.

If the port is taken, for example by a second `task dev`, the application runs without serving metrics and logs `metrics server not started`. Set `OTEL_EXPORTER_PROMETHEUS_PORT` to give it another. If you publish the port and the host's is taken, Docker refuses to start the container instead: change the host side of the mapping, such as `10.0.0.5:9465:9464`, and the target with it.

The launcher runs exactly one Uvicorn process, because the OpenTelemetry Prometheus exporter does not support several. Do not add workers.

### Logs

The container always writes JSON lines to stdout; read them with `docker compose logs app` (`-f` to follow). Docker keeps the last 100 MB of them. A line written during a request carries its trace as `otelTraceID` and `otelSpanID`, which are `0` elsewhere.

Over OTLP the same records arrive with their fields as attributes, with two differences. FastAPI exports its own record of an unhandled exception in an HTTP request, `Unhandled exception in FastAPI request`, and the application's `unhandled exception` line, with the same trace and bound fields, stays on stdout. Fields bound inside a `def` handler are on neither: it runs in a thread with its own copy of the context. A failed export is reported on stdout only. If you also collect the container's output into the same backend, every record is stored twice: choose one.

### Sensitive data

Sign-in parameters (`code`, `state`, tokens and `client_secret`) and the keys of signed URLs are redacted from the URLs in spans, the access log, WebSocket connections included, and the log of outbound requests before they leave the application. The list is `SENSITIVE_QUERY_PARAMETERS` in `backend/app/logging.py`. Exception messages are not redacted, and httpx2's `raise_for_status()` puts the full URL in its message. For anything else, OpenTelemetry's [guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) is not to collect it, or to redact it in a Collector. For example, to redact an `email` parameter:

```yaml
processors:
  transform:
    trace_statements:
      - replace_pattern(span.attributes["url.query"], "((?:^|&)email=)[^&]*", "$${1}REDACTED")
```

Add `transform` to the `processors` of the Collector's traces pipeline. Exception messages and stack traces are exported as they are.

### Browser telemetry

`FRONTEND_OTEL_LOGS_ENDPOINT` and `FRONTEND_OTEL_TRACES_ENDPOINT` each turn on one signal. Each is the full URL that the browser posts to, for example `https://otel.example.com/v1/traces`: nothing is appended, and anything but an absolute `http` or `https` URL stops startup. The browser gets both, and its service name, from `/runtime-config.js` at each page load, so a change needs no rebuild.

- Reachability: the receiver must be reachable from users' browsers, not only from the Docker host.
- CORS: the receiver must allow the application's origin for `POST` with a `Content-Type` header; browsers send a preflight `OPTIONS` request first.
- CSP: a Content-Security-Policy must list the receiver's origin in `connect-src`.
- Credentials: never put them in these URLs or anywhere else the browser can read them; a URL with a user name or password stops startup. If the receiver needs authentication, put an operator-managed reverse proxy in front of it that adds the credentials.

Logs hold the page's errors: uncaught ones and those React recovers from. Those that a React or router error boundary catches are sent only by a production build; in development React logs them to the console instead. There are no browser metrics, by design.

To verify receipt, open the page, watch the browser's network panel for `POST …/v1/traces` after API requests, and find the spans in the backend: a browser request and the backend request it caused share one trace ID.

### Updating telemetry dependencies

The OpenTelemetry Python packages are released together, so update them together, then run `task check` and `task image:check`.

The browser packages are pre-1.0, so any minor release may break them; the same two tasks test them. Keep `@opentelemetry/api` inside their peer range (1.10 today).

## Scheduled jobs

The application runs one APScheduler `AsyncIOScheduler` inside its [single Uvicorn process](#metrics), under `task dev` and in the container alike.

Schedules are declared in code, in `register_jobs` in `backend/app/scheduler/jobs.py`, and recreated in memory at every start, so a schedule added while the application runs is gone after a restart. The baseline declares no jobs.

### Adding a job

Add the job and its registration to `backend/app/scheduler/jobs.py`:

```python
from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.scheduler.registration import Scheduler, add_job


def nightly_cleanup(session_factory: sessionmaker[Session]) -> None:
    with owned_session(session_factory) as session:
        ...


def register_jobs(scheduler: Scheduler, app: FastAPI) -> None:
    add_job(
        scheduler,
        nightly_cleanup,
        "cron",
        id="nightly-cleanup",
        timezone="Europe/London",
        max_instances=1,
        misfire_grace_time=600,
        coalesce=True,
        trigger_args={"hour": 3, "minute": 15},
        kwargs={"session_factory": app.state.session_factory},
    )
```

- `trigger`: APScheduler's built-in `"cron"`, `"interval"` or `"date"`. `trigger_args` holds that trigger's own arguments, for example `{"hour": 3}` or `{"minutes": 30}`.
- `timezone`: the IANA zone the trigger computes run times in. Every job states its own, and the scheduler's own zone is never used for it. A misspelt zone stops startup.
- `max_instances`: how many runs of the job may overlap. A run that would exceed it is skipped, with a warning.
- `misfire_grace_time`: how many whole seconds late a run may still start, or `None` for no limit. A later run is skipped and logged as missed.
- `coalesce`: when several run times were missed, for example because the event loop was busy, `True` runs the job once for all of them and `False` once for each.
- `kwargs`: passed to the job. Pass `app.state.session_factory`, and open the job's own session and transaction with `owned_session(session_factory)`: committed on success, rolled back on error, always closed. Never hand a request's session to a job. The job's transaction holds SQLite's write lock from its first statement until it ends; other writes, and reads outside `ReadSessionDep`, wait for it at most five seconds and then fail with "database is locked", so keep the transaction short.
- Plain `def` jobs run in a worker thread, off the event loop, so synchronous database work is safe. An `async def` job runs on the event loop and must not block it.
- `add_job` refuses a keyword the job does not take, and a `timezone` inside `trigger_args`.

### Failures and missed runs

An exception in a job is logged once, at `error` with its traceback, by the `apscheduler.executors.default` logger. It appears in the same JSON lines as every other log, and in the OTLP log export when that is on.

The job stays scheduled and runs again at its next time; nothing retries it. Skipped and missed runs are `warning` records.

### Stopping

When the server stops, it first drains requests, and the scheduler keeps running meanwhile. Then the scheduler starts no more runs and waits up to `SHUTDOWN_CLEANUP_TIMEOUT` seconds (15 by default) for the ones in progress. It logs `scheduler stopped`, as a warning with `in_flight`, the number of runs it gave up on, if there were any.

An interrupted run is not resumed or retried. An `async def` job still running at that point is cancelled. A `def` job cannot be: its thread carries on, and what happens to it depends on how the process ends:

- Under `task dev`, Ctrl-C and every code reload, which restarts the scheduler too, end the server process as soon as its shutdown completes, interrupting the job.
- In a container, the process stays alive until the thread returns, so Docker kills it when `stop_grace_period` runs out (see [Shutdown budget](#shutdown-budget)), interrupting the work.

Keep every run well within the budget; longer work belongs in a separate worker or service.

### Scheduler settings

| Variable | Default | Purpose |
|---|---|---|
| `SCHEDULER_TIMEZONE` | `UTC` | The scheduler's own zone, an IANA name such as `Europe/London`. Jobs never rely on it, because each states its own; an unknown name stops startup. |

It is read like every other setting (see [Configuration](#configuration)).

## Repository setup

Beyond [Required checks](#required-checks), GitHub needs only the lockfile policy applied and Dependabot alerts and security updates turned on, which init does. If it could not, run `gh api repos/<owner>/<repo>/actions/policies --input .github/lockfile-policy.json` from the repository's root for the policy, and `gh api -X PUT repos/<owner>/<repo>/vulnerability-alerts`, then the same for `automated-security-fixes`. The workflows run as soon as the repository has them, and Dependabot starts from `.github/dependabot.yml`.

GitHub's other security features depend on the repository. A public one has secret scanning, push protection, code scanning and private vulnerability reporting for free; turn on those you want under **Settings → Advanced Security**. A private one has no private vulnerability reporting, and has the others only in an organization on GitHub Team or Enterprise Cloud that pays for GitHub Secret Protection and GitHub Code Security.

`.github/workflows/ci.yml` checks every pull request and every push to `main` with the same tasks contributors run, and can be started by hand (`workflow_dispatch`). Its `checks` job verifies `.github/workflows/actions.lock` against the workflows and the locked commits, then runs `task setup` and `task check`, and its `image` job lints the Dockerfile with hadolint, then runs `task setup` and `task image:check`, each on Ubuntu 26.04 on amd64. Both jobs keep Playwright's report, with a trace of any retried test, as an artifact for 30 days, and so does `release.yml`. The `image` job runs on pull requests only; on `main`, `release.yml` checks the image it publishes (see [Publishing](#publishing)).

### Dependabot updates merge themselves

On a Dependabot pull request, the `auto-merge` job in `ci.yml` runs only after `checks` and `image` have passed in that same run. The checks are the gate: the job then squash-merges the pull request whatever its updates are, major and security updates included, using the head commit that was checked, and starts `release.yml` and `ci.yml`, because a merge made with a workflow's own token [starts no workflow](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow#triggering-a-workflow-from-a-workflow). An update whose checks fail stays open for you. It uses only the workflow's built-in token: no App, no secret and no repository setting, so it also works in a private repository on GitHub Free, which has no auto-merge.

When GitHub refuses the merge, for example because of a conflict with `main` or a rule you added such as a required approval, the job fails visibly and the pull request stays open.

The job merges only the head commit that was checked. A commit that someone with write access pushes onto that branch merges with the update once the checks pass, with no review, so push such a fix as a separate pull request if it should be reviewed.

If a check, or the merge itself, fails for a reason that has nothing to do with the update, re-run the failed jobs, and the `auto-merge` job runs after them. Otherwise the pull request waits until Dependabot next rebases it.

### Required checks

`.github/required-checks.json` is a ruleset that requires `checks` and `image` on the default branch, as reported by GitHub Actions (integration ID 15368): without the ID, GitHub would accept a commit status of the same name from anyone with write access or any app allowed to post statuses. `task init` applied it through a signed-in `gh` when it initialized this repository; if that step failed, apply it once, from the repository's root, with `gh api repos/<owner>/<repo>/rulesets --input .github/required-checks.json`. A private repository on GitHub Free cannot have rulesets.

With it, a repository admin's own push to `main` goes straight through, which is what lets the owner push the application's first commit, but an admin who merges a pull request before its checks pass has to choose to bypass the rule. Everyone else, and every bot, waits for `checks` and `image`. The file leaves "Require branches to be up to date before merging" off, so a Dependabot pull request that is behind `main` can still merge.

## Updating toolchain versions

Dependabot (`.github/dependabot.yml`) opens weekly pull requests, one per ecosystem for minor and patch updates and separate ones for major updates: uv in `backend/`, pnpm in `frontend/`, the Dockerfile's `FROM` lines, and the actions in the workflows and in `.github/actions/`. The Dockerfile's lines are pinned by digest, and all their updates, major ones included, share one pull request. All of them merge as described under [Dependabot updates merge themselves](#dependabot-updates-merge-themselves); exclude one you do not want with an `ignore` rule in `.github/dependabot.yml`, as the Python and Node.js lines are: those images stay on 3.15 and 26 until you move them.

Dependabot proposes a release only once it is seven days old (the `cooldown` in `.github/dependabot.yml`). Security updates do not wait, and neither does the `uv` image, because ghcr.io gives Dependabot no publication date. For the Node.js and Python images the seven days start again each time the tag is pushed.

Dependabot updates `.github/workflows/actions.lock` with each action. After changing a `uses:` line yourself, run `task actions:lock`; in a Claude Code session, the hook in `.claude/settings.json` does that after every edit under `.github/`. Dependabot does not update the Dockerfile's `# syntax=` line, which follows Docker's stable `1` channel, nor these, which you update by hand:

- Node.js: set the exact new release in `frontend/package.json` `devEngines.runtime.version`, run `pnpm --dir frontend install` (pnpm records the runtime in `pnpm-lock.yaml`), then `task check` and `task image:check`. That one declaration is what local development, the image build and CI use.
- pnpm: install the new release and set it in `devEngines.packageManager.version`, keeping `"onFail": "ignore"` so the lockfile stays one YAML document, then `pnpm --dir frontend install`, `task check` and `task image:check`.
- TypeScript: TypeScript 7 is the `typescript7` alias (`npm:typescript`), and TypeScript 6 stays installed as `typescript` (`npm:@typescript/typescript6`) only because typescript-eslint and Hey API still need its compiler API. Update each with `pnpm --dir frontend add -D` and the same alias form, then `task check` and `task image:check`. Once stable releases of both tools support TypeScript 7, remove the TypeScript 6 alias, install TypeScript 7 as `typescript`, and drop `typescript7`.

## Licence

Choose the licence for your own work and add it as `LICENSE`. Third-party notices are kept in two places. `THIRD-PARTY-NOTICES` is maintained by hand: it holds the notices for source copied into this repository, starting with the template's MIT notice, and for any dependency that ships no licence file of its own. Keep it with the application. The image build generates `/app/static/.vite/license.md` from the frontend bundle's packages, Tailwind CSS, tw-animate-css and the Geist font.
