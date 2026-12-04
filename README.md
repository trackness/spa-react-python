# spa-react-python

A template for a React single-page application and a FastAPI backend, served from one container image. `task init` turns the `template/` directory into a new application.

## What the template provides

- **Backend:** a FastAPI application with settings, structured logging, one launcher, Problem Details errors, SQLite through SQLAlchemy and Alembic, an `owners` example, a shared outbound client and `GET /healthz`.
- **Frontend:** a React SPA that talks to FastAPI only through a client generated from the backend's OpenAPI schema, with type, lint, format, unit, browser and contract checks, and `task dev` for local development.
- **Production image and Compose deployment:** one non-root container image that serves the SPA and the API from one origin, migrates its SQLite database on a named volume before serving, recovers on its own, stops within its budget and can be backed up and restored. `compose.yaml` runs it from a download, and `task image:check` checks the image itself.
- **Observability:** traces, metrics and logs exported to your own OpenTelemetry backend (or Prometheus metrics) only when the standard `OTEL_*` variables say so. Every log line carries its trace, and authentication parameters never reach logs or telemetry. The browser sends its own logs and traces to a destination configured at run time.
- **Scheduled jobs:** an APScheduler `AsyncIOScheduler` inside the single Uvicorn process, started and stopped by the lifespan. Every job is registered through one helper that requires an explicit timezone, overlap, missed-run and coalescing policy, and job failures land in the structured logs.
- **CI, release and dependency automation:** GitHub Actions checks every change, and the image, on Linux on amd64. Each merge to `main` publishes the tested image as `ghcr.io/<owner>/<repo>:latest` with provenance and an SPDX SBOM, and Dependabot's patch and minor updates merge themselves only after every check passes.

## Prerequisites

- [git](https://git-scm.com/)
- [Task](https://taskfile.dev/)
- [uv](https://docs.astral.sh/uv/)
- The GitHub CLI, [gh](https://cli.github.com/), signed in: `task init` uses it to create the repository, require its checks and close the template's Dependabot pull requests.

Python needs no separate install: uv downloads CPython 3.15 when it is missing.

## Path 1: from a clone of the template

Clone the template and run the initializer. It creates your repository on GitHub and the application next to the clone.

```sh
git clone https://github.com/trackness/spa-react-python.git
```

```sh
cd spa-react-python
```

```sh
task init -- --repo my-app --visibility private
```

In a terminal, init asks for `--repo` or `--visibility` when either is missing; without one, a missing value is an error. It runs `gh repo create <owner>/my-app --template trackness/spa-react-python --private --clone` in the parent directory, where `<owner>` is the account `gh` is signed in as, then initializes `../my-app` as described below. If creating or cloning fails, init says why and prints the commands that remain.

## Path 2: from a repository created on GitHub

On GitHub, choose **Use this template**, clone the new repository, then run the initializer in the clone:

```sh
task init
```

init asks nothing here, and `--repo` and `--visibility` are errors.

## What init does

`origin` must be on github.com or ssh.github.com, in the form `https://github.com/<owner>/<repo>`, `git@github.com:<owner>/<repo>` or `ssh://git@github.com/<owner>/<repo>`. Before writing anything, init checks that the working tree is clean and that the owner and repository follow the rules under [Identifiers](#identifiers).

It then removes every tracked file, writes the application in their place and, through `gh`, requires the application's checks, `checks` and `image`, to pass before a merge into the default branch, which repository admins can bypass. It closes the template's open Dependabot pull requests, commits the result as `feat: initial application` and pushes it with `git push -u origin HEAD`. A failed `gh` step is reported and the run carries on; a failed commit or push says why and prints the commands that remain.

Nothing is rolled back: a run that fails while writing stops with an error and leaves what it wrote. Running init again is then refused, from the template clone because `../<repo>` exists and in the application's clone because its working tree is not clean; `git reset --hard && git clean -fd` there undoes the partial write.

## Identifiers

- The owner and the repository use only letters, digits, `.`, `_` and `-`, start and end with a letter or digit, and separate them only with `.`, `_`, `__` or a run of `-`.
- The application is named after the repository exactly as written. The name is only text in the generated files, so renaming the application later means editing those strings.
- The slug is the repository name lowercased, with `.` and `_` turned into `-`. It must be at most 64 characters of letters and digits joined by single `-`, so `my__app` is rejected. It names the Python and npm projects and the default telemetry service name.
- The image is `ghcr.io/<owner>/<repo>`, lowercased.

## Maintainer note

The repository's **Template repository** setting must be enabled, which needs admin permission.

## Continuous integration

`.github/workflows/template-ci.yml` runs on every pull request and on every push to `main`. Its jobs are `initializer` (`task test`), `baseline` (`task verify`) and `image` (`task verify:image`), each on Ubuntu 26.04 on amd64. The jobs run only in a repository whose **Template repository** setting is on (see the Maintainer note), so enable that setting before the required checks can report.

Required checks: add a ruleset on `main` that requires exactly `initializer`, `baseline` and `image`. Dependabot's pull requests in this repository run the same checks. Once all three pass, the workflow's `auto-merge` job squash-merges a pull request whose every update is a patch or minor update, then starts `template-ci` on `main`, because a merge made with the workflow's token starts no workflow. Any other update stays open for a maintainer.

Dependencies: `.github/dependabot.yml` updates `initializer/`, `template/backend/`, `template/frontend/`, `template/Dockerfile`, and the action pins, which live in this repository's `setup` and `auto-merge` actions and in the composite actions under `template/.github/actions/`; the workflow files hold none. So new projects start from current dependencies and actions.

## Licence

MIT, in `LICENSE`. Each application carries the notice in `THIRD-PARTY-NOTICES` and chooses its own licence.
