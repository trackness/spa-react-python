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
- The GitHub CLI, [gh](https://cli.github.com/), signed in: it is what lets `task init` do the GitHub work, creating the repository, requiring its checks and closing the template's leftover Dependabot pull requests. Without it, `task init` prints the commands instead.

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
task init -- --name "My App"
```

Answer its one question, `Create github.com/<owner>/my-app? [public/private/no]`, where `<owner>` is the account `gh` is signed in as. With `public` or `private`, that is all: init creates the application in `../my-app`, creates the repository on GitHub with that visibility, commits the application as `feat: initial application`, pushes it to `main` and requires its checks, `checks` and `image`, to pass before a merge. `--github public`, `--github private` or `--github no` answers the question in advance, and without a terminal the answer is `no`.

With `no`, init changes nothing on GitHub: `../my-app` is a new repository on `main` with no commits and no remote, and init prints what remains. In `../my-app`, that is:

```sh
gh repo create <owner>/my-app --private --source .
```

```sh
git add -A -f
```

```sh
git commit -m "feat: initial application"
```

```sh
git push -u origin main
```

```sh
gh api repos/<owner>/my-app/rulesets --input .github/required-checks.json
```

`--public` instead of `--private` makes the repository public. When a step fails, init stops there, says why and prints the commands that remain, and the application stays in `../my-app`.

## Path 2: from a repository created on GitHub

On GitHub, choose **Use this template**. The new repository starts from a single commit of the template's default branch, which still holds the template's own `.github/`: its `template-ci` jobs are skipped there, but Dependabot may open pull requests from the template's configuration. Clone it, then run the initializer in the clone:

```sh
task init
```

That is all; init asks nothing. Once the files are written, it asks GitHub, through `gh`, to require the application's checks, `checks` and `image`, on the default branch, notes Dependabot's open pull requests, commits the result as `feat: initial application` and pushes it with `git push -u origin HEAD`, so the branch tracks what was pushed. Repository admins can bypass the required checks, which is what lets that push through. If the pushed branch is `origin`'s default branch, init then closes the pull requests it noted, because they came from the template's configuration, which the commit replaces with the application's. From another branch it closes nothing: merging that branch into the default branch is what remains, and if it noted any pull requests, init prints the `gh pr close` commands to run after that.

When `origin` is a `~/.ssh/config` alias of github.com rather than github.com itself, init never runs `gh`, which acts as its own signed-in account rather than the one behind the alias's key: it prints the `gh` commands instead, and still commits and pushes. The printed `gh pr list` lists only pull requests opened before init's push, because once the push puts the application's Dependabot configuration on the default branch, Dependabot opens the application's own pull requests, which must stay open. A step that fails stops only the steps that depend on it: when GitHub refuses the required checks, or `gh` is missing, init still commits and pushes, and when the push fails, it closes no pull request. Each failure is reported with its reason and the commands that remain, and the written files stay.

In this mode:

- The name defaults to the repository's name; `--name "My App"` sets another.
- Owner and repository come from the clone's `origin` and follow the rules under [Identifiers](#identifiers), so `--owner` and `--repo` are not needed.
- An `--owner` or `--repo` that differs from `origin` is rejected, and so is `--github`, which applies only when init creates the repository.
- The working tree must be clean.
- The commit holds exactly what init changed: the files it wrote and the template files it removed, staged by path. Ignored files are never touched, and an untracked file init did not write, such as one that only the template's `.gitignore` ignored, stays out of the commit; init names it.
- The run stops before anything is written if the checkout has a submodule, if anything other than a directory (a file, tracked or ignored, or a symbolic link) sits where an application file's directory belongs, if a directory sits where an application file belongs, or if an untracked or ignored file or symbolic link sits where an application file belongs (a tracked one there is replaced).
- A run that fails while writing the files is rolled back, and `.git` is left as it was, except that the rollback may refresh the index's cached stat data, with its entries unchanged. A failure after the files are written never rolls them back.

## Identifiers

- `--name`: the display name. It is 1–64 characters: letters, digits, spaces, `.`, `-` or `_`, starting with a letter, digit or `_` and not ending with a space. In a clone of the project's own repository it defaults to the repository's name.
- `--owner` and `--repo`: the GitHub owner and repository, which together must form a valid container image path. In a clone of the project's own repository both come from `origin`. From a template clone, `--owner` defaults to the account `gh` is signed in as, and `--repo` to the name in lowercase with each run of spaces turned into one `-`, so `My App` gives `my-app`. init asks for the owner only when `gh` gives no account, and for the repository only when the name cannot be turned into a valid one, which it says.
- The slug is the repository name lowercased, with `.` and `_` turned into `-`. It must be at most 64 characters of letters and digits joined by single `-`, so `my__app` is rejected. It names the directory, the Python and npm projects, and the default telemetry service name.
- The image is `ghcr.io/<owner>/<repo>`, lowercased.

From a template clone, `task init` in a terminal asks for anything it cannot work out, then whether to create the repository on GitHub; in a clone of the project's own repository it asks nothing. Nothing is written until every check passes.

## Maintainer note

The repository's **Template repository** setting must be enabled, which needs admin permission.

## Continuous integration

`.github/workflows/template-ci.yml` runs on every pull request and on every push to `main`. Its jobs are `initializer` (`task test`), `baseline` (`task verify`) and `image` (`task verify:image`), each on Ubuntu 26.04 on amd64. The jobs run only in a repository whose **Template repository** setting is on (see the Maintainer note), so enable that setting before the required checks can report.

Required checks: add a ruleset on `main` that requires exactly `initializer`, `baseline` and `image`. Dependabot's pull requests in this repository run the same checks. Once all three pass, the workflow's `auto-merge` job squash-merges a pull request whose every update is a patch or minor update, then starts `template-ci` on `main`, because a merge made with the workflow's token starts no workflow. Any other update stays open for a maintainer.

Dependencies: `.github/dependabot.yml` updates `initializer/`, `template/backend/`, `template/frontend/`, `template/Dockerfile`, and the action pins, which live in this repository's `setup` and `auto-merge` actions and in the composite actions under `template/.github/actions/`; the workflow files hold none. So new projects start from current dependencies and actions.

## Licence

MIT, in `LICENSE`. Each application carries the notice in `THIRD-PARTY-NOTICES` and chooses its own licence.
