# spa-react-python

A template for a React single-page application and a FastAPI backend, served from one container image. `task init` turns the `template/` directory into a new application.

## What the template provides

- **Backend:** a FastAPI application with settings, structured logging, one launcher, Problem Details errors, SQLite through SQLAlchemy and Alembic, an `owners` example, a shared outbound client and `GET /healthz`.
- **Frontend:** a React SPA that talks to FastAPI only through a client generated from the backend's OpenAPI schema, with type, lint, format, unit, browser and contract checks, and `task dev` for local development.
- **Production image and Compose deployment:** one non-root container image that serves the SPA and the API from one origin, migrates its SQLite database on a named volume before serving, recovers on its own, stops within its budget and can be backed up and restored. `compose.yaml` runs it from a download, and `task image:check` checks the image itself.
- **Observability:** traces, metrics and logs exported to your own OpenTelemetry backend (or Prometheus metrics) only when the standard `OTEL_*` variables say so. Every log line carries its trace, and authentication parameters never reach logs or telemetry. The browser sends its own logs and traces to a destination configured at run time.
- **Scheduled jobs:** an APScheduler `AsyncIOScheduler` inside the single Uvicorn process, started and stopped by the lifespan. Every job is registered through one helper that requires an explicit timezone, overlap, missed-run and coalescing policy, and job failures land in the structured logs.
- **CI, release and dependency automation:** GitHub Actions checks every change on macOS and Linux, and the image on amd64 and arm64. Each merge to `main` publishes the tested images as `ghcr.io/<owner>/<repo>:latest` with provenance and a per-platform SPDX SBOM, and Dependabot's patch and minor updates merge themselves only after every check passes.

## Prerequisites

- [git](https://git-scm.com/)
- [Task](https://taskfile.dev/)
- [uv](https://docs.astral.sh/uv/)
- Optionally, the GitHub CLI, [gh](https://cli.github.com/): with it signed in, `task init` also turns on required checks when it initializes a clone of a repository that already exists on GitHub (Path 2).

Python needs no separate install: uv downloads CPython 3.15 when it is missing.

## Path 1: from a clone of the template

Clone the template and run the initializer. It creates the application next to the clone.

```sh
git clone https://github.com/trackness/spa-react-python.git
```

```sh
cd spa-react-python
```

```sh
task init -- --name "My App" --owner my-org --repo my-app
```

The application then appears in `../my-app`, as a new repository on `main` with no commits and no remote. Continue with:

```sh
cd ../my-app
```

```sh
git remote add origin <url>
```

```sh
git add -A
```

```sh
git commit -m "feat: initial application"
```

Once the repository exists on GitHub and this commit is pushed, require the application's four checks before a merge, as `task init` printed:

```sh
gh api repos/my-org/my-app/rulesets --input .github/required-checks.json
```

## Path 2: from a repository created on GitHub

On GitHub, choose **Use this template**. The new repository starts from a single commit of the template's default branch. Until the `task init` commit is pushed, the repository still holds the template's own `.github/`: its `template-ci` jobs are skipped there, but Dependabot may open pull requests from the template's configuration, and those should be closed, because the `task init` commit replaces `.github/` with the application's. Clone it, then run the initializer in the clone:

```sh
task init -- --name "My App"
```

Review `git status`, then commit. In this mode:

- Owner and repository come from the clone's `origin` and follow the rules under [Identifiers](#identifiers), so `--owner` and `--repo` are not needed.
- An `--owner` or `--repo` that differs from `origin` is rejected.
- The working tree must be clean.
- Ignored files are never touched.
- The run stops before anything is written if the checkout has a submodule, if anything other than a directory (a file, tracked or ignored, or a symbolic link) sits where an application file's directory belongs, if a directory sits where an application file belongs, or if an untracked or ignored file or symbolic link sits where an application file belongs (a tracked one there is replaced).
- A failed run is rolled back.
- `.git` is never changed, except that rolling back a failed run may refresh the index's cached stat data, with its entries unchanged.

Once the files are written, init also asks GitHub, through `gh`, to require the application's four checks on the default branch. Repository admins can bypass them, which is what lets you push the init commit. When init cannot ask, or GitHub refuses, it still succeeds, says why, and prints the one command that does it later. It asks only when `origin` names github.com directly, not a `~/.ssh/config` alias of it, and prints that command otherwise.

## Identifiers

- `--name`: the display name. It is 1–64 characters: letters, digits, spaces, `.`, `-` or `_`, starting with a letter, digit or `_` and not ending with a space.
- `--owner` and `--repo`: the GitHub owner and repository. They are required only from a template clone, and together they must form a valid container image path.
- The slug is the repository name lowercased, with `.` and `_` turned into `-`. It must be at most 64 characters of letters and digits joined by single `-`, so `my__app` is rejected. It names the directory, the Python and npm projects, and the default telemetry service name.
- The image is `ghcr.io/<owner>/<repo>`, lowercased.

Running `task init` without arguments in a terminal prompts for anything missing. Nothing is written until every check passes.

## Maintainer note

The repository's **Template repository** setting must be enabled, which needs admin permission.

## Continuous integration

`.github/workflows/template-ci.yml` runs on every pull request and on every push to `main`. Its jobs are `initializer` (`task test` on Ubuntu 26.04 and macOS 26), `baseline` (`task verify`, on both operating systems) and `image` (`task verify:image`, natively on amd64 and arm64). The jobs run only in a repository whose **Template repository** setting is on (see the Maintainer note), so enable that setting before the required checks can report.

Required checks: add a ruleset on `main` that requires exactly `initializer (ubuntu-26.04)`, `initializer (macos-26)`, `baseline (ubuntu-26.04)`, `baseline (macos-26)`, `image (amd64)` and `image (arm64)`. Dependabot's pull requests in this repository run the same six checks, and a maintainer merges them after the checks pass. The template does not auto-merge.

Dependencies: `.github/dependabot.yml` updates `initializer/`, `template/backend/`, `template/frontend/`, `template/Dockerfile`, and the action pins, which live in this repository's `setup` action and in the composite actions under `template/.github/actions/`; the workflow files hold none. So new projects start from current dependencies and actions.

## Licence

MIT, in `LICENSE`. Each application carries the notice in `THIRD-PARTY-NOTICES` and chooses its own licence.
