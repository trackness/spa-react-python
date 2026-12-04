# SP8 — CI, release and dependency automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every change to the template and to a generated project is checked by GitHub Actions on macOS and Linux, and its image on amd64 and arm64, by running the tasks contributors run; each merge to a generated project's `main` publishes exactly the tested images as `ghcr.io/<owner>/<repo>:latest` with `mode=min` provenance and a per-platform SPDX SBOM; Dependabot's patch and minor updates merge themselves only after every required check passes; and all of it is proven end to end in disposable public repositories.

**Architecture:** Three workflows ship in `template/.github/workflows/` and become each generated project's own: `ci.yml` (pull requests: `checks` per operating system, `image` per architecture), `release.yml` (push to `main`: each architecture builds natively, pushes by digest and runs `task image:check` against that digest, then one serialized `publish` job tags `latest` only from the head of `main`), and `dependabot-auto-merge.yml` (a GitHub App token, a standard-library eligibility script, a merge-state gate and the `enablePullRequestAutoMerge` mutation). `template/.github/dependabot.yml` groups routine updates per ecosystem. The template repository's own root `.github/workflows/template-ci.yml` runs `task test`, `task verify` and SP4's `task verify:image` per operating system and architecture, and its root `.github/dependabot.yml` keeps the dependencies new projects start from current, the action pins inside `template/` included. In each repository one composite action, `.github/actions/setup`, holds the shared setup steps; after it, every workflow step is a `task` invocation (D8-01).

**Tech Stack:** GitHub Actions on `ubuntu-26.04`, `ubuntu-26.04-arm` and `macos-26`; `actions/checkout`, `go-task/setup-task`, `astral-sh/setup-uv`, `actions/setup-node`, `pnpm/action-setup`, `docker/login-action`, `docker/setup-buildx-action`, `docker/metadata-action`, `docker/build-push-action`, `actions/upload-artifact`, `actions/download-artifact`, `dependabot/fetch-metadata` and `actions/create-github-app-token`; Docker Buildx and BuildKit attestations; GitHub Container Registry; Dependabot version updates; GitHub rulesets, auto-merge and Apps; the `gh` CLI; CPython 3.15's standard library and pytest for the scripts and template checks; Task; and every SP1–SP7 task.

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp8-ci-release-and-dependency-automation-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs, and the "Interfaces for later sub-projects" sections of the SP1–SP7 plans, before starting; this plan implements what the designs decide and cites their decisions and evidence by ID.

**Prerequisite:** SP7 (Authentication) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → SP4 → SP5 → SP6 → SP7 → SP8). This plan starts from SP7's finished state, in which all of the following pass: `task test` (`2 deselected`), `task verify`, `task verify:image` (Playwright `packaged` 6, the contract tests, pytest `packaged` 11, Playwright `auth` 4), `task --dir template check` and `task --dir template image:check`.

**Amended 2026-12-03, by the owner's decision during implementation.** SP7 (Authentication) is omitted from this project; this plan was executed from SP6's finished state, and every step that mentions SP7, D7-06, the `auth` Playwright project or Authlib is void. Task 4's `dependabot-auto-merge.yml`, the App and secrets it needs, and Task 6's `### Dependabot auto-merge` and required-checks setup were built, then replaced before release by a design that needs no repository configuration (an `auto-merge` job in `ci.yml` using the built-in token, and every action pin in a composite action under `.github/actions/` so that no Dependabot update touches a workflow file). Task 7's Steps 6 and 12–15 were replaced by a proof of that design in the same disposable repositories. Task 8 landed by pull request, not by `git push origin main`. CI and release run on one platform, Linux on amd64: macOS and arm64 were removed by the owner's decision on 2026-12-04, and the matrices and check names in the body are superseded. The pull request that carried SP8 records what was run and observed.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP8 owns CI-01, CI-02, CI-04, CI-05, CI-06, CI-07, CI-08, CI-15, CI-16, CI-17, CI-18, CI-19, CI-20, CI-21, PC-25, PC-26, PC-27, PC-28, PC-29, PC-30, PC-34, PC-36 and PC-37. CI-03 is withdrawn by the user's feature-removal decision (D0-06: never design around removal; no removal verification) and is not implemented: no task, test or job verifies feature removal, and the SP8 design's §8 keeps its row only as a record (D8-08). Earlier handoffs left the CI parts of IC-01, BE-01, BT-02, FE-01, FE-02, FE-04, FE-19, FE-23, FE-29, FE-48 and FE-56 to SP8; the task that finishes each carries its row again (D0-11), and the unit stays its owner's.
- D0-02: SP8 is last. It starts from SP7's finished state and keeps every earlier check green: `task test`, `task verify` and `task --dir template check` pass at the end of every task, and `task verify:image` and `task --dir template image:check` at the end of every task that changes what they run.
- D0-11: acceptance runs through the application's own tasks in output the template materializes, and from this sub-project on also in CI on both operating systems and both architectures. The end-to-end proof (Task 7, D8-09) is the acceptance of the workflows themselves. The handoff lists the checks run, their results, and any verification not completed with its consequence (IC-05).
- D0-12: runner labels are the explicit images `ubuntu-26.04`, `ubuntu-26.04-arm` and `macos-26`, never a `-latest` label. Every action is pinned to its exact current release tag, selected when the task that adds it runs: the tags written below are the releases on 2026-11-27 (E8-21), and the implementer re-reads each with `gh api repos/<owner>/<action>/releases/latest --jq .tag_name` when adding it and writes what that prints. This plan adds no Python or npm dependency.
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

- **Prerequisites for the implementer:** SP7's (git, Task, uv, pnpm, Docker with Compose 2.24.0 or later, ports 8000, 9400 and 9401 free during `image:check`), plus the `gh` CLI signed in as `trackness` for Tasks 7 and 8 only.
- **Commands:** every command in this plan is one command, run from the repository root unless a step names another directory. Application tasks use `task --dir template …`, backend commands `uv run --directory template/backend …`. Commit messages follow Conventional Commits 1.0.0.
- **The shared setup steps (D8-01)** live in one composite action, `.github/actions/setup/action.yml`, which every job that runs a task calls right after `actions/checkout` as `uses: $/.github/actions/setup`: `$/` is GitHub's self-repository reference, which reads the action from the workflow's own repository at the running commit and is the form GitHub recommends for an action in the same repository (IC-02, IC-03, E8-35). The checkout still comes first, because the action's steps read the backend directory and the frontend's `package.json` from the workspace. Its steps, in this order: `go-task/setup-task`; `astral-sh/setup-uv`; `uv python install` in the backend directory, which honours `backend/.python-version` (E8-11); `actions/setup-node` with `node-version-file` set to the frontend's `package.json`, which reads `devEngines.runtime` (FE-02, E8-11); `pnpm/action-setup` with `package_json_file` and no `version`, which reads `devEngines.packageManager` (E8-11). Each workflow that runs tasks sets `UV_LOCKED: 1` in its top-level `env`, so no `uv` command in CI can relock (BT-02, E2-07). The generated repository's action, `template/.github/actions/setup/action.yml`, uses `backend` and `frontend/package.json`; the template repository's own, the root `.github/actions/setup/action.yml`, uses `template/backend` and `template/frontend/package.json`. Each repository's `dependabot.yml` lists the action's directory, so Dependabot updates its pins with the workflows' (D8-05, E8-35).
- **Tasks, not copies (CI-15, D8-01):** after the shared setup, every step is a `task` invocation. The only other steps are the Linux browser-dependency step (D8-01, E3-14), the release's Docker and digest steps (D8-03) and the auto-merge workflow's GitHub steps (D8-06).
- **No sentinel in workflows (D0-04):** workflow files derive the image name from `github.repository` at run time and contain no `spa-template` or `SPA Template` text, so `task test` keeps passing.
- **Outward-facing work:** Tasks 1–6 create, push or change nothing on GitHub or any registry. Task 7 (the disposable proof) and Task 8 (the real `trackness/spa-react-python`) each begin by stopping for the user's explicit confirmation, separately (D8-09).
- **Markdown** is never hard-wrapped: each paragraph, list item and table row is one line.
- **Commits:** each task ends green, as D0-02 above says, before its commit.

## Review Focus

Inputs and conditions the designs imply that the units' own checks do not exercise and that are most likely to bite a person using these workflows. Each line names the test or proof step that pins it.

- **A Dependabot pull request that arrives while no required checks are configured,** or while the ruleset is switched off: once its checks pass, GitHub reports it `CLEAN` or `UNSTABLE`, and `gh pr merge --auto` would merge it at once (E8-10). The workflow must leave it open with a notice and never request auto-merge. Pinned by Task 7 Step 13.
- **Two merges to `main` minutes apart:** both release runs build and test, but only the run whose commit is still the head of `main` tags `latest`, so `latest` never moves back to an older commit (D8-03). Pinned by Task 7 Step 11.
- **A repository name with capital letters:** every image reference must be lowercase (PC-28), in the release workflow (`${GITHUB_REPOSITORY,,}`) and in `compose.yaml` (the initializer, D1-02). Pinned by Task 7's mixed-case application repository, from its first release through the operator's download-and-run (Steps 4, 5, 10 and 16).
- **Dependabot metadata the workflow cannot read:** an unset, empty, non-JSON or non-list `updated-dependencies-json` must keep the pull request open. Pinned by `test_missing_or_malformed_metadata_keeps_the_pull_request_open` (Task 1).

## File structure

Paths beginning `template/` are application files; every other path is template-only (D0-03).

| Path | Responsibility | Task |
|---|---|---|
| `template/.github/scripts/dependabot_eligible.py` | Standard-library eligibility check over fetch-metadata's `updated-dependencies-json` (D8-06) | 1 |
| `template/backend/tests/repo/test_dependabot_eligible.py` | The script's tests, run by `backend:test` and so by `task check` | 1 |
| `template/.github/actions/setup/action.yml` | The shared setup steps every job calls right after `actions/checkout` (D8-01) | 2 |
| `template/.github/workflows/ci.yml` | Pull-request checks: `checks` per operating system, `image` per architecture (D8-02) | 2 |
| `template/.github/workflows/release.yml` | Build, test and publish `latest` on push to `main` (D8-03) | 3 |
| `template/.github/dependabot.yml` | Weekly grouped updates for uv, npm (pnpm), Docker and GitHub Actions (D8-05) | 4 |
| `template/.github/workflows/dependabot-auto-merge.yml` | Enables auto-merge on eligible, blocked Dependabot pull requests with an App token (D8-06) | 4 |
| `initializer/tests/test_action_pins.py` | Exact-tag pins in every workflow and setup action of both repositories (D8-05) | 2 |
| `.github/workflows/template-ci.yml` | Template CI: `initializer`, `baseline`, `image` (D8-08) | 5 |
| `.github/actions/setup/action.yml` | The template repository's own setup action, with `template/` paths (D8-01) | 5 |
| `.github/dependabot.yml` | The template repository's own updates, including the action pins in `template/.github/` (D8-05) | 5 |
| `template/README.md` | `## Publishing`, `## Repository setup`, the Dependabot paragraph in `## Updating toolchain versions` (D8-04, D8-05, D8-07) | 6, 7 |
| `README.md`, `AGENTS.md` | Template CI, its required checks and the maintenance tasks (D8-07, D8-08) | 6 |

---

### Task 1: The Dependabot eligibility script

**Decisions:** D8-06 (the script, its environment input, its exit codes and rules, never the single `update-type` output; its tests run by `task check`), D2-14 (`backend:test` runs every backend test outside the `workflow` and `packaged` markers), D0-05 (`.github/` sits at the application root).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| CI-17 | Dependencies | Dependabot | Eligibility | Ship a workflow that enables GitHub auto-merge for patch and minor updates, including both on 0.x. Keep major updates and updates the workflow cannot classify open for review. Evaluate every update in a grouped PR and enable auto-merge only when every update qualifies. Classify each update from `dependabot/fetch-metadata`'s `updated-dependencies-json` output, not its `update-type` output, which reports only the highest classified level and ignores updates without one; an update whose `updateType` is empty cannot be classified. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |

**Files:**

- Create: `template/.github/scripts/dependabot_eligible.py`, `template/backend/tests/repo/test_dependabot_eligible.py`

**Interfaces:**

- Consumes: SP2's pytest configuration (`--import-mode=importlib`, run by `backend:test`), and `fetch-metadata`'s `updated-dependencies-json`: a JSON list of objects with `dependencyName` and `updateType`, where `updateType` is `""` when neither Dependabot's metadata nor `calculateUpdateType` gives one (E8-23).
- Produces:
  - `python3 .github/scripts/dependabot_eligible.py`, run from the application root, reading `UPDATED_DEPENDENCIES_JSON`. It exits 0 only when the pull request is eligible. Otherwise it prints one line per reason to stdout and exits 1, which Task 4's workflow treats as "leave open".
  - In the script: `ELIGIBLE = frozenset({"version-update:semver-patch", "version-update:semver-minor"})`, `reasons(updates: object) -> list[str]` (empty means eligible) and `main() -> int`, guarded by `if __name__ == "__main__": sys.exit(main())`.
  - Standard library only, and no syntax newer than Python 3.14, because the workflow runs it on the runner's own `python3` (3.14.4 on `ubuntu-26.04`, E8-22) while the tests run it under CPython 3.15.

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/repo/test_dependabot_eligible.py`

```python
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / ".github/scripts/dependabot_eligible.py"
PATCH = "version-update:semver-patch"
MINOR = "version-update:semver-minor"
MAJOR = "version-update:semver-major"


def run(metadata: str | None) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "UPDATED_DEPENDENCIES_JSON"}
    if metadata is not None:
        env["UPDATED_DEPENDENCIES_JSON"] = metadata
    return subprocess.run([sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True, check=False)


def update(name: str, update_type: str | None, prev: str = "1.4.2", new: str = "1.4.3") -> dict[str, str]:
    entry = {"dependencyName": name, "prevVersion": prev, "newVersion": new}
    if update_type is not None:
        entry["updateType"] = update_type
    return entry


@pytest.mark.parametrize("updates", [
    [update("fastapi", PATCH)],
    [update("vite", MINOR, "8.3.8", "8.4.0")],
    [update("@opentelemetry/browser-sdk", MINOR, "0.9.1", "0.10.0")],
    [update("fastapi", PATCH), update("vite", MINOR, "8.3.8", "8.4.0")],
], ids=["patch", "minor", "minor-on-0.x", "group-of-patch-and-minor"])
def test_patch_and_minor_updates_are_eligible(updates):
    result = run(json.dumps(updates))
    assert (result.returncode, result.stdout) == (0, "")


@pytest.mark.parametrize(("updates", "reason"), [
    ([update("fastapi", MAJOR, "1.4.2", "2.0.0")], "fastapi"),
    ([update("left-pad", "")], "left-pad"),
    ([update("left-pad", None)], "left-pad"),
    ([update("fastapi", PATCH), update("react", MAJOR, "19.3.1", "20.0.0")], "react"),
    ([update("fastapi", PATCH), update("left-pad", "")], "left-pad"),
    ([], "no updates"),
], ids=["major", "empty-update-type", "missing-update-type", "group-with-a-major", "group-with-an-unclassified-update", "empty-list"])
def test_any_other_update_keeps_the_pull_request_open(updates, reason):
    result = run(json.dumps(updates))
    assert result.returncode == 1
    assert reason in result.stdout


@pytest.mark.parametrize("metadata", [None, "", "not json", json.dumps({"updateType": PATCH})], ids=["unset", "empty", "not-json", "not-a-list"])
def test_missing_or_malformed_metadata_keeps_the_pull_request_open(metadata):
    assert run(metadata).returncode == 1
```

`parents[3]` is the application root (`tests/repo` → `tests` → `backend` → root), as SP3's `test_dev.py` computes it. The test runs the script as a subprocess, so it tests exactly what the workflow runs and never imports a module from outside `backend/`.

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory template/backend pytest tests/repo -v`

Expected: every case FAILS. Python exits with status 2 and `can't open file '…/.github/scripts/dependabot_eligible.py'`, which matches neither 0 nor 1.

- [ ] **Step 3: Implement `reasons` and `main` in `template/.github/scripts/dependabot_eligible.py`**

A module docstring states the rule and cites CI-17. `reasons(updates)`:

- not a list: `["the metadata is not a list of updates"]`; an empty list: `["no updates in the metadata"]`;
- for each entry (`name` is its `dependencyName`, or `"an update"` when missing): an entry that is not an object, or whose `updateType` is missing or empty, gives `f"{name}: no update type, so it cannot be classified"`; any other `updateType` not in `ELIGIBLE` gives `f"{name}: {update_type} is not a patch or minor update"`.

`main()` reads `os.environ.get("UPDATED_DEPENDENCIES_JSON")`. When it is unset or empty, or `json.loads` raises `ValueError`, the reason says so. It prints each reason on its own line and returns 0 when there are none, otherwise 1. It never reads `update-type`.

- [ ] **Step 4: Run the tests and the checks to see them pass**

Run: `uv run --directory template/backend pytest tests/repo -v`

Expected: all 14 cases pass.

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; `backend:test` now includes `tests/repo/`.

Run: `task test`

Expected: all pass, `2 deselected`. The initializer renders `.github/scripts/` with the application and finds no sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add template/.github/scripts/dependabot_eligible.py template/backend/tests/repo/test_dependabot_eligible.py
```

```bash
git commit -m "feat(ci): classify every update in a Dependabot pull request for auto-merge"
```

---

### Task 2: The pull-request workflow

**Decisions:** D8-01 (runners, the shared setup steps in one composite action, `UV_LOCKED=1`, the Linux browser step, tasks after setup), D8-02 (`ci.yml`: trigger, no secrets, the `checks` and `image` jobs and their names), D0-12 (explicit runner images, exact action tags selected now), D2-14 (`backend:setup` is `uv sync --locked`), D3-01 (`devEngines.runtime` and `devEngines.packageManager` are the only Node.js and pnpm declarations), D3-14 (`task setup` installs Chromium; `task check`'s composition), D4-08 (`task image:check` builds natively and pushes nothing when `CHECK_IMAGE` is unset), D7-06 (the authentication-enabled packaged run inside `image:check`), D0-14 (the `owners` example carries the packaged contract checks).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| IC-01 |  |  |  | Support project creation and local development on macOS and Linux. Verify dependency setup, development server startup and shutdown, and project checks on both operating systems. Run each backend and frontend suite once per supported development operating system; do not repeat those suites for production-image architecture smoke tests. Cross-platform verification runs in the project's CI (Continuous integration › Checks); a contributor verifies locally on their own operating system. |  |
| BE-01 | Runtime | Python |  | Use standard CPython 3.15 for local development, CI and the production image. | [Python 3.15 documentation](https://docs.python.org/3.15/) |
| BT-02 | Dependencies | Python | Lockfile verification | CI and image builds must fail if the lockfile is stale. | [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| FE-01 | Toolchain | Node.js | Runtime | Use Node.js 26 LTS for local frontend development, CI and the frontend image build stage. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-02 | Toolchain | Node.js | Version pin | Declare one exact Node.js version in `devEngines.runtime` in `frontend/package.json`, pnpm's documented runtime declaration, which pnpm records in its lockfile. Local development and the frontend image build stage get Node from it through pnpm (a full, non-production install), and CI gets it through `actions/setup-node`, which reads `devEngines.runtime`. Change the version everywhere by updating that one declaration. | [Node.js release schedule](https://github.com/nodejs/Release#release-schedule) · [Node.js releases](https://nodejs.org/en/about/previous-releases) |
| FE-04 | Dependencies | pnpm |  | Use pnpm and commit `pnpm-lock.yaml`. Use `pnpm install --frozen-lockfile` in CI and the production image build. Declare one exact pnpm version in `devEngines.packageManager` in `frontend/package.json` with `"onFail": "ignore"`, so `pnpm-lock.yaml` stays a single YAML document: with any other `onFail` value pnpm writes a leading boot document, GitHub's dependency graph then does not detect the dependencies in `pnpm-lock.yaml`, and Dependabot alerts and security updates are not created for them. | [pnpm install](https://pnpm.io/cli/install) · [pnpm version declaration](https://pnpm.io/package_json#devenginespackagemanager) · [pnpm lockfile documents](https://pnpm.io/lockfile#when-a-lockfile-has-two-documents) · [Dependabot pnpm support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories#pnpm) |
| FE-19 | Testing | Playwright | Packaged application smoke test | In CI, run a small smoke test against the built release image to verify that it serves the React UI and FastAPI API together. Extend the packaged-app smoke test with the SPA delivery direct-link/reload and backend/static-path separation checks. | [Playwright base URL and web server](https://playwright.dev/docs/test-webserver) |
| FE-23 | Quality | Type checking | Build and check integration | Include type checking in local project checks and CI, and require it to pass before accepting the production frontend build. Verify the workflow from a clean checkout. | [Vite TypeScript guidance](https://vite.dev/guide/features.html#typescript) · [TypeScript project references](https://www.typescriptlang.org/docs/handbook/project-references.html) · [TypeScript strict mode](https://www.typescriptlang.org/tsconfig/strict.html) · [TanStack Vite integration](https://tanstack.com/router/latest/docs/installation/with-vite) |
| FE-29 | Testing | Vitest | Local and CI execution | Include the required browser installation and headless execution in documented local setup and CI, and run both test projects through the agreed project checks and coverage command. | [Vitest Browser Mode setup](https://vitest.dev/guide/browser/) · [React component testing](https://vitest.dev/guide/browser/component-testing) · [Playwright provider configuration](https://vitest.dev/config/browser/playwright) · [Vitest test projects](https://vitest.dev/guide/projects) |
| PC-34 | Deployment | Compose | Published image verification | Pull-request workflows perform the agreed checks without publishing images. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| PC-36 | Deployment | Platforms | Test suite execution | On generated-project PRs, run the backend (pytest) and frontend (Vitest) suites once per supported development operating system, without repeating them for production-image architecture smoke tests. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| PC-37 | Deployment | Platforms | Architecture checks | Build and smoke-test the finished production application image as shipped on both `linux/amd64` and `linux/arm64`, including web startup. Require both architecture checks to pass before merge, including for Dependabot PRs. Verify non-root execution, successful migration and application writes with the default named volume. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| CI-06 | Checks | API | Required contract checks | Require generated-repository PR checks to fail on a stale committed OpenAPI schema or TypeScript client, a failure of the Frontend type checking command against the current client, or failed client contract or packaged-app smoke tests. | [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [Playwright](https://playwright.dev/docs/test-webserver) |
| CI-07 | Checks | API | Packaged contract verification | Exercise a typed success and a nested validation failure through the generated client against an application endpoint whose request body is nested, and verify that the packaged SPA reaches the API. | [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [Playwright](https://playwright.dev/docs/test-webserver) |
| CI-15 | Development | Taskfile | CI reuse | For checks shared with local development, GitHub Actions invokes the same tasks. | [Task guide](https://taskfile.dev/docs/guide/) · [Task in GitHub Actions](https://github.com/go-task/setup-task) |
| CI-20 | Automation | GitHub Actions | Pull-request checks | Ship a working generated-repository PR workflow invoking the same local project-check tasks listed under Baseline project checks, together with the agreed packaged-image checks. Coverage remains informational. | [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Task in GitHub Actions](https://github.com/go-task/setup-task) |

**Files:**

- Create: `template/.github/actions/setup/action.yml`, `template/.github/workflows/ci.yml`, `initializer/tests/test_action_pins.py`

**Interfaces:**

- Consumes: `task setup` and `task check` (SP2–SP7: backend checks, ESLint, Prettier, the TypeScript 7 type check, both Vitest projects with the contract tests, `check:api`, `check:dev`); `task image:check` (SP4 and SP7, with `CHECK_IMAGE` unset it builds `<image>:check` locally and pushes nothing); `frontend/package.json`'s `devEngines`; `backend/.python-version`; the `playwright` binary in `frontend/node_modules` (SP3); `support.REPO_ROOT` (SP1).
- Produces:
  - Workflow `ci` whose four jobs report exactly `checks (ubuntu-26.04)`, `checks (macos-26)`, `image (amd64)` and `image (arm64)`: the generated repository's required checks (D8-07). The names are set with `name:` from the matrix value, so they do not depend on GitHub's default naming of matrix jobs (E8-28).
  - `template/.github/actions/setup/action.yml`: the composite action that every application job running a task calls right after `actions/checkout`, as `$/.github/actions/setup`.
  - In `initializer/tests/test_action_pins.py`: `DIRECTORIES`, the `.github/workflows` and `.github/actions/setup` directories of the application (`template/`) and of the template repository; `pins(directory: Path) -> dict[str, set[str]]` (each `owner/repo` used in a `uses:` line of a `*.yml` file in `directory`, mapped to the tags pinned; empty when the directory does not exist); and `test_workflow_pins_are_exact_release_tags`, which `task test` runs over `DIRECTORIES`.

- [ ] **Step 1: Write the failing offline pin test** in `initializer/tests/test_action_pins.py`

```python
import re
from pathlib import Path

from support import REPO_ROOT

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*([\w.-]+/[\w.-]+)@(\S+)", re.MULTILINE)
EXACT_TAG = re.compile(r"v\d+\.\d+\.\d+")
DIRECTORIES = (
    REPO_ROOT / "template/.github/workflows",
    REPO_ROOT / "template/.github/actions/setup",
    REPO_ROOT / ".github/workflows",
    REPO_ROOT / ".github/actions/setup",
)


def pins(directory: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for workflow in sorted(directory.glob("*.yml")):
        for action, tag in USES.findall(workflow.read_text(encoding="utf-8")):
            found.setdefault(action, set()).add(tag)
    return found


def test_workflow_pins_are_exact_release_tags():
    found = [(action, tag) for directory in DIRECTORIES for action, tags in pins(directory).items() for tag in tags]
    assert found, "no action pins found"
    assert [f"{action}@{tag}" for action, tag in found if not EXACT_TAG.fullmatch(tag)] == []
    floating = [str(path.relative_to(REPO_ROOT)) for directory in DIRECTORIES for path in sorted(directory.glob("*.yml")) if "-latest" in path.read_text(encoding="utf-8")]
    assert floating == [], "runner labels and tags must name explicit images and releases (D0-12)"
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run --directory initializer pytest tests/test_action_pins.py -v`

Expected: FAIL with `AssertionError: no action pins found`.

- [ ] **Step 3: Re-select the action tags**

For each action this workflow and its setup action use, run `gh api repos/<owner>/<action>/releases/latest --jq .tag_name`, for example `gh api repos/actions/checkout/releases/latest --jq .tag_name`. On 2026-11-27 they were `actions/checkout` v7.0.1, `go-task/setup-task` v2.2.0, `astral-sh/setup-uv` v10.4.0, `actions/setup-node` v7.1.0 and `pnpm/action-setup` v6.1.1 (E8-21). Use what the commands print, and read each release's `action.yml` for the inputs below if a major version changed (E8-25).

- [ ] **Step 4: Write `template/.github/actions/setup/action.yml` and `template/.github/workflows/ci.yml`**

`template/.github/actions/setup/action.yml`, the shared setup steps (D8-01):

```yaml
name: setup
description: The shared setup steps every job runs after actions/checkout (D8-01)

runs:
  using: composite
  steps:
    - uses: go-task/setup-task@v2.2.0
    - uses: astral-sh/setup-uv@v10.4.0
    - run: uv python install
      shell: bash
      working-directory: backend
    - uses: actions/setup-node@v7.1.0
      with:
        node-version-file: frontend/package.json
    - uses: pnpm/action-setup@v6.1.1
      with:
        package_json_file: frontend/package.json
```

`template/.github/workflows/ci.yml`:

```yaml
name: ci

on:
  pull_request:

permissions:
  contents: read

env:
  UV_LOCKED: 1 # no uv command in CI may relock (BT-02)

jobs:
  checks:
    name: checks (${{ matrix.os }})
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-26.04, macos-26]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - run: task setup
      - if: runner.os == 'Linux'
        run: pnpm --dir frontend exec playwright install-deps chromium
      - run: task check

  image:
    name: image (${{ matrix.arch }})
    strategy:
      fail-fast: false
      matrix:
        include:
          - arch: amd64
            runner: ubuntu-26.04
          - arch: arm64
            runner: ubuntu-26.04-arm
    runs-on: ${{ matrix.runner }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - run: task setup
      - run: pnpm --dir frontend exec playwright install-deps chromium
      - run: task image:check
```

- **The setup action:** D8-01's shared steps live once, in `.github/actions/setup/action.yml`. Every job calls it as `$/.github/actions/setup`, the self-repository reference GitHub recommends for an action in the same repository, which reads the action at the running commit and takes no `@` tag (E8-35); the call comes right after `actions/checkout` because the action's steps read `backend/.python-version` and `frontend/package.json` from the workspace. Its `run` step names `shell: bash`, which a composite action's `run` step requires (E8-35). `dependabot.yml` lists its directory, so Dependabot keeps its pins current with the workflows' (Task 4, E8-35).
- **What each job covers:** `checks` runs every backend and frontend suite once per operating system, including the API freshness check, the type check, the contract tests and `check:dev`; coverage is printed, never enforced (CI-06, CI-20, PC-36). `image` builds the image natively on each architecture, pushes nothing, and runs only the packaged suites: Playwright `packaged`, the Vitest contract tests against the container, pytest `packaged` (non-root user, migrations, writes on the named volume, health, one service) and SP7's `auth` project (FE-19, CI-07, PC-34, PC-37). Neither repeats the other's suites (IC-01).
- **The Linux browser step** runs after `task setup`, because the `playwright` binary arrives with `pnpm install`. Ubuntu 26.04 is a platform Playwright supports officially, on x64 and arm64 (E8-33); the runner's passwordless `sudo` serves `install-deps`. macOS needs no system libraries.
- **`fail-fast: false`:** a failure on one operating system or architecture does not cancel the other, so every required check reports its own result.
- **No secrets, `contents: read` only:** Dependabot's pull requests run this workflow like any other (E8-28).

- [ ] **Step 5: Run the pin test and the template checks to see them pass**

Run: `uv run --directory initializer pytest tests/test_action_pins.py -v`

Expected: PASS.

Run: `task test`

Expected: all pass, `2 deselected`. The rendered application now contains `.github/workflows/ci.yml`, with no sentinel text.

- [ ] **Step 6: Run the jobs' tasks locally, in initialized output**

The workflow runs nothing but tasks, so the same tasks in an initialized application are its local check.

Run: `task verify`

Expected: `1 passed`: the `checks` job's `task setup` and `task check`.

Run: `task verify:image`

Expected: `1 passed`: the `image` job's `task setup` and `task image:check`, with Playwright `packaged` 6, the contract tests, pytest `packaged` 11 and Playwright `auth` 4.

- [ ] **Step 7: Review the workflow against D8-01 and D8-02**

Read `ci.yml` once against D8-02's table and D8-01's list: trigger `pull_request` only; `permissions: contents: read`; no `secrets` reference; `actions/checkout` then `$/.github/actions/setup` in both jobs, and the setup action's five steps in D8-01's order; `UV_LOCKED: 1`; job names exactly the four required checks; runner labels exactly `ubuntu-26.04`, `macos-26`, `ubuntu-26.04-arm`; every step after setup a `task` invocation except the Linux browser step.

- [ ] **Step 8: Commit**

```bash
git add template/.github/actions/setup/action.yml template/.github/workflows/ci.yml initializer/tests/test_action_pins.py
```

```bash
git commit -m "ci: run the generated project's checks and image checks on pull requests"
```

---

### Task 3: The release workflow

**Decisions:** D8-03 (push to `main`; the `build` matrix with `contents: read` and `packages: write`; metadata, push by digest, `mode=min` provenance, SBOM; `task image:check` against the pushed digest; the digest artifact; the serialized `publish` job that tags `latest` only from the head of `main`), D8-01 (runners and shared setup), D0-04 (the image name comes from `github.repository`, so the workflow holds no sentinel), D4-01 (the Dockerfile is built unchanged; its final stage is the runtime image the SBOM inventories), D4-08 (`CHECK_IMAGE` makes `image:check` test the given image instead of building one), D7-06 (the authentication-enabled packaged run tests the same `CHECK_IMAGE`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-25 | Release | Image | Provenance | Attach BuildKit provenance in `mode=min` when publishing generated application images to GHCR. | [Docker provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/) |
| PC-26 | Release | Image | SBOM | Attach an SPDX software bill of materials to each published platform image on GHCR. Generate the inventory from that platform’s final runtime image and associate it with the exact image digest. | [Docker SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/) |
| PC-27 | Release | Workflow | Merge to main | Each merge to `main` builds and tests the production image for both supported platforms and publishes the tested images to GHCR as `ghcr.io/<owner>/<repo>:latest`, replacing the image previously under that tag. Publish no other tag: no version numbers, release tags or GitHub Releases. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) · [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-28 | Release | Image | Registry destination | Publish each generated application’s tested images to GitHub Container Registry (`ghcr.io/<owner>/<repo>`) by default. Lowercase `<owner>/<repo>` in every image reference, including `compose.yaml`’s `image:`, as OCI repository names require. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-29 | Release | Image | Publishing authentication | Grant the publishing job `packages: write` and authenticate with its `GITHUB_TOKEN`. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |

**Files:**

- Create: `template/.github/workflows/release.yml`

**Interfaces:**

- Consumes: the setup action `$/.github/actions/setup` and the Linux browser step (Task 2); `task setup`; `task image:check` with `CHECK_IMAGE` (SP4), which skips `image:build`, lets Compose pull the given reference, and passes the same reference to SP7's `idp` service.
- Produces: workflow `release` with jobs `build (amd64)`, `build (arm64)` and `publish`; the build job output `image` (`ghcr.io/<owner>/<repo>`, lowercased); artifacts `digest-amd64` and `digest-arm64`, each one empty file named by the platform push's digest; the job-level concurrency group `publish`; and exactly one tag, `<image>:latest`.

- [ ] **Step 1: Re-select the release's action tags**

As in Task 2 Step 3, for `docker/login-action`, `docker/setup-buildx-action`, `docker/metadata-action`, `docker/build-push-action`, `actions/upload-artifact` and `actions/download-artifact`. On 2026-11-27 they were v4.8.0, v4.4.1, v6.2.0, v7.4.0, v7.0.2 and v8.0.2 (E8-21).

- [ ] **Step 2: Write `template/.github/workflows/release.yml`**

```yaml
name: release

on:
  push:
    branches: [main]

env:
  UV_LOCKED: 1 # no uv command in CI may relock (BT-02)

jobs:
  build:
    name: build (${{ matrix.arch }})
    strategy:
      matrix:
        include:
          - arch: amd64
            runner: ubuntu-26.04
          - arch: arm64
            runner: ubuntu-26.04-arm
    runs-on: ${{ matrix.runner }}
    permissions:
      contents: read
      packages: write
    outputs:
      image: ${{ steps.image.outputs.name }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - run: task setup
      - run: pnpm --dir frontend exec playwright install-deps chromium
      # OCI repository names are lowercase; github.repository keeps the owner's and repository's case (PC-28).
      - id: image
        run: echo "name=ghcr.io/${GITHUB_REPOSITORY,,}" >> "$GITHUB_OUTPUT"
      - uses: docker/login-action@v4.8.0
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/setup-buildx-action@v4.4.1
      - id: meta
        uses: docker/metadata-action@v6.2.0
        with:
          images: ghcr.io/${{ github.repository }}
      - id: build
        uses: docker/build-push-action@v7.4.0
        with:
          context: .
          platforms: linux/${{ matrix.arch }}
          outputs: type=image,push-by-digest=true,name-canonical=true,push=true
          tags: ${{ steps.image.outputs.name }}
          provenance: mode=min
          sbom: true
          labels: ${{ steps.meta.outputs.labels }}
      # The "tests" of "builds and tests": the packaged checks against the digest just pushed (PC-27).
      - run: task image:check
        env:
          CHECK_IMAGE: ${{ steps.image.outputs.name }}@${{ steps.build.outputs.digest }}
      - env:
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          mkdir -p "$RUNNER_TEMP/digests"
          touch "$RUNNER_TEMP/digests/${DIGEST#sha256:}"
      - uses: actions/upload-artifact@v7.0.2
        with:
          name: digest-${{ matrix.arch }}
          path: ${{ runner.temp }}/digests/*
          if-no-files-found: error
          retention-days: 1

  publish:
    needs: build
    runs-on: ubuntu-26.04
    permissions:
      contents: read
      packages: write
    concurrency:
      group: publish
      cancel-in-progress: false
    env:
      IMAGE: ${{ needs.build.outputs.image }}
    steps:
      # latest only moves forward: a run whose commit is no longer the head of main leaves tagging to the newer run.
      - id: head
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          head=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)
          if [ "$head" = "$GITHUB_SHA" ]; then
            echo "current=true" >> "$GITHUB_OUTPUT"
          else
            echo "::notice::main has moved on to $head, whose own release run publishes latest; $GITHUB_SHA was built and tested but is not tagged."
          fi
      - if: steps.head.outputs.current == 'true'
        uses: actions/download-artifact@v8.0.2
        with:
          path: ${{ runner.temp }}/digests
          pattern: digest-*
          merge-multiple: true
      - if: steps.head.outputs.current == 'true'
        uses: docker/login-action@v4.8.0
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - if: steps.head.outputs.current == 'true'
        working-directory: ${{ runner.temp }}/digests
        run: docker buildx imagetools create --tag "$IMAGE:latest" $(printf "$IMAGE@sha256:%s " *)
      - if: steps.head.outputs.current == 'true'
        run: docker buildx imagetools inspect "$IMAGE:latest"
```

- **Why each mechanism:**
  - **`docker/setup-buildx-action`:** the runner's default `docker` driver refuses attestations ("Attestation is not supported for the docker driver"); the action's default `docker-container` driver supports them (E8-26). Docker's per-runner recipe uses it the same way (E8-27).
  - **`context: .`:** without it the action builds from the Git context. With the checkout present, the path context builds exactly the tree that `task setup` prepared; SP4's `.dockerignore` keeps `.venv`, `node_modules`, `.task` and `backend/data` out of it (E8-26).
  - **`tags`:** the bare lowercase name, because BuildKit refuses to push a tagged reference by digest (E8-03); the per-platform pushes stay untagged (PC-27).
  - **`metadata-action`:** used only for its labels, which include `org.opencontainers.image.source` (E8-05). Its generated tags are never used.
  - **The SBOM** is generated by BuildKit from the final stage of the platform's build, the runtime image, and attached to that platform's digest (E8-04, Step 3 shows its contents). `mode=min` provenance omits the LLB definition and build arguments that `mode=max` records (E8-26).
  - **`publish`:** its job-level concurrency group serializes publishes without cancelling a running one (E8-14). The head check reads `refs/heads/main` through the REST API with the job's own `contents: read` (E8-30). `imagetools create` merges the two per-platform indexes, attestation manifests included, into the new `latest` (E8-03, E8-27). It needs no `setup-buildx-action`, because the runner image ships Buildx (E8-22).
  - **No workflow-level concurrency:** every merge is built and tested (D8-03).

- [ ] **Step 3: Check the attestation options against the real Dockerfile, locally**

This uses a throwaway builder and writes only to a scratch directory outside the repository, `<scratch>`, which must not exist yet.

Run: `docker buildx create --name sp8-release-check --driver docker-container`

Run: `docker buildx build --builder sp8-release-check --provenance=mode=min --sbom=true --output type=local,dest=<scratch>/release-check template`

Expected: the build succeeds and `<scratch>/release-check` holds the runtime image's filesystem plus `provenance.json` and `sbom.spdx.json` (E8-26).

Run: `grep -c '"spdxVersion": "SPDX-2.3"' <scratch>/release-check/sbom.spdx.json`

Expected: `1`.

Run: `grep -c '"name": "fastapi"' <scratch>/release-check/sbom.spdx.json`

Expected: at least `1`: the runtime image's Python packages are inventoried.

Run: `grep -c '"name": "vite"' <scratch>/release-check/sbom.spdx.json`

Expected: `0` (exit status 1): the frontend stage's packages are not, because the inventory comes from the final runtime image (PC-26).

Run: `grep -c llbDefinition <scratch>/release-check/provenance.json`

Expected: `0` (exit status 1): `mode=min` (PC-25).

Run: `docker buildx rm sp8-release-check`

Run: `rm -r <scratch>/release-check`

If `docker image ls moby/buildkit` now lists an image that was not there before Step 3, remove it with `docker image rm moby/buildkit:buildx-stable-1`. Record the four outputs for the handoff.

- [ ] **Step 4: Run the pin test and the template checks**

Run: `uv run --directory initializer pytest tests/test_action_pins.py -v`

Expected: PASS, with the release's actions included.

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 5: Review the workflow against D8-03**

Read `release.yml` once against D8-03: trigger `push` to `main` only; both jobs `contents: read` and `packages: write` and nothing else (PC-29); login with `GITHUB_TOKEN` (PC-29); `platforms`, `outputs`, `tags`, `provenance: mode=min`, `sbom: true` and the labels exactly as D8-03 lists them; `CHECK_IMAGE=<image>@<digest> task image:check` after the push; the digest artifact; `publish` needs both builds, holds the `publish` concurrency group with `cancel-in-progress: false`, tags only `latest` and only from the head of `main`, then inspects. No other tag, version number or GitHub Release appears anywhere (PC-27).

- [ ] **Step 6: Commit**

```bash
git add template/.github/workflows/release.yml
```

```bash
git commit -m "feat(release): publish the tested images to GHCR as latest on each merge to main"
```

---

### Task 4: Dependabot configuration and the auto-merge workflow

**Decisions:** D8-05 (the four ecosystems and directories, one weekly minor-and-patch group each, the `python` and `node` ignore rules, the manual toolchain procedure), D8-06 (the trigger and guard, `GITHUB_TOKEN` read-only, the App token from Dependabot secrets, the missing-secret notice, fetch-metadata, the eligibility script, the `BLOCKED` gate polled while `UNKNOWN`, the GraphQL mutation with `MERGE`, never `gh pr merge --auto`), D4-01 (uv's binaries come from the named `uv` stage, so the `docker` ecosystem updates them), D5-08 (the browser telemetry packages arrive in the frontend's single npm group, gated by the frontend tests and the packaged checks), D3-01 (the `devEngines` declarations and the `typescript7` alias stay manual).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-48 | Telemetry | Logs | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Console and error instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| FE-56 | Telemetry | Traces | Dependency updates | Follow upstream versioning guidance and verify compatibility through frontend tests and packaged-app checks when updating dependencies. | [Browser SDK](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/sdk) · [Fetch instrumentation](https://github.com/open-telemetry/opentelemetry-browser/tree/main/packages/instrumentation) · [Browser OTLP export](https://opentelemetry.io/docs/languages/js/exporters/#usage-in-the-browser) · [Browser package versioning](https://github.com/open-telemetry/opentelemetry-browser/blob/main/VERSIONING.md) |
| CI-16 | Dependencies | Dependabot | Update groups | Group routine version updates by ecosystem. | [Dependabot groups](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#groups--) |
| CI-17 | Dependencies | Dependabot | Eligibility | Ship a workflow that enables GitHub auto-merge for patch and minor updates, including both on 0.x. Keep major updates and updates the workflow cannot classify open for review. Evaluate every update in a grouped PR and enable auto-merge only when every update qualifies. Classify each update from `dependabot/fetch-metadata`'s `updated-dependencies-json` output, not its `update-type` output, which reports only the highest classified level and ignores updates without one; an update whose `updateType` is empty cannot be classified. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |
| CI-18 | Dependencies | Dependabot | Repository and merge requirements | Document enabling repository auto-merge and configuring required CI checks. Merge only after those checks pass and any required approvals are satisfied. Never merge directly: `gh pr merge --auto` merges at once when GitHub reports the PR as already mergeable (`mergeStateStatus` `CLEAN`, `HAS_HOOKS` or `UNSTABLE`), for example before required checks are configured, so enable auto-merge only on a PR GitHub cannot merge immediately and otherwise leave it open for review. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |
| CI-19 | Dependencies | Dependabot | Updates | Ship `.github/dependabot.yml` for version-update pull requests covering uv, pnpm, Docker image references and GitHub Actions. In Dockerfiles, Dependabot’s `docker` ecosystem updates only `FROM` lines, so bring any image used by `COPY --from`, such as uv’s, in through a named `FROM` stage. Dependabot does not update `devEngines.runtime`, `devEngines.packageManager` or npm aliases, so the README gives the manual update procedure for the Node.js and pnpm versions and the TypeScript aliases. | [Dependabot ecosystem support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories) |

**Files:**

- Create: `template/.github/dependabot.yml`, `template/.github/workflows/dependabot-auto-merge.yml`

**Interfaces:**

- Consumes: `.github/scripts/dependabot_eligible.py` and its exit codes (Task 1); the four required checks from `ci.yml` (Task 2), whose pending or failing state is what makes a pull request `BLOCKED`.
- Produces:
  - Dependabot groups `uv`, `npm`, `docker` and `github-actions`, each `patterns: ["*"]` and `update-types: [minor, patch]`, weekly.
  - The Dependabot secret names `AUTOMERGE_APP_CLIENT_ID` and `AUTOMERGE_APP_PRIVATE_KEY`, which Task 6 documents.
  - Workflow `dependabot-auto-merge` with one job, `auto-merge`, which is not a required check. Its notices: missing secrets, ineligible updates, and a merge state other than `BLOCKED`.

- [ ] **Step 1: Re-select the two new action tags**

As in Task 2 Step 3, for `dependabot/fetch-metadata` and `actions/create-github-app-token`. On 2026-11-27 they were v3.1.0 and v3.4.0 (E8-21). Confirm in the selected releases' `action.yml` that fetch-metadata still outputs `updated-dependencies-json`, and that the token action still takes `client-id` and `private-key` and outputs `token` (E8-23, E8-24).

- [ ] **Step 2: Write `template/.github/dependabot.yml`**

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /backend
    schedule:
      interval: weekly
    groups:
      uv:
        patterns: ["*"]
        update-types: [minor, patch]
  - package-ecosystem: npm # pnpm's ecosystem value
    directory: /frontend
    schedule:
      interval: weekly
    groups:
      npm:
        patterns: ["*"]
        update-types: [minor, patch]
  - package-ecosystem: docker # the Dockerfile's FROM lines, including the named uv stage
    directory: /
    schedule:
      interval: weekly
    groups:
      docker:
        patterns: ["*"]
        update-types: [minor, patch]
    ignore:
      # This project stays on CPython 3.15 and Node.js 26; moving to a new line is a deliberate manual change.
      - dependency-name: python
        update-types: [version-update:semver-major, version-update:semver-minor]
      - dependency-name: node
        update-types: [version-update:semver-major]
  - package-ecosystem: github-actions
    directories: ["/", "/.github/actions/*"] # the workflows and every composite action, such as setup (E8-35)
    schedule:
      interval: weekly
    groups:
      github-actions:
        patterns: ["*"]
        update-types: [minor, patch]
```

A major update falls outside its group and arrives as its own pull request, which the eligibility script keeps open (E8-08). Dependabot's grouping compares the version segments numerically, so a 0.x minor update such as 0.9.1 → 0.10.0 joins the minor-and-patch group, and fetch-metadata classifies it `version-update:semver-minor` (E8-23, E8-29). Dependabot supports pnpm 12, and its uv updater runs uv 0.13 (E8-29).

- [ ] **Step 3: Write `template/.github/workflows/dependabot-auto-merge.yml`**

```yaml
name: dependabot-auto-merge

on: pull_request

permissions:
  contents: read
  pull-requests: read

jobs:
  auto-merge:
    if: github.event.pull_request.user.login == 'dependabot[bot]'
    runs-on: ubuntu-26.04
    steps:
      # Dependabot-triggered runs see only Dependabot secrets (E8-19); without them the pull request waits for a manual merge.
      - id: app
        env:
          CLIENT_ID: ${{ secrets.AUTOMERGE_APP_CLIENT_ID }}
          PRIVATE_KEY: ${{ secrets.AUTOMERGE_APP_PRIVATE_KEY }}
        run: |
          if [ -n "$CLIENT_ID" ] && [ -n "$PRIVATE_KEY" ]; then
            echo "configured=true" >> "$GITHUB_OUTPUT"
          else
            echo "::notice::The Dependabot secrets AUTOMERGE_APP_CLIENT_ID and AUTOMERGE_APP_PRIVATE_KEY are not both set, so this pull request stays open for a manual merge (README: Repository setup)."
          fi
      # An App token, not GITHUB_TOKEN, so the merge GitHub performs later triggers release.yml (E8-16).
      - id: token
        if: steps.app.outputs.configured == 'true'
        uses: actions/create-github-app-token@v3.4.0
        with:
          client-id: ${{ secrets.AUTOMERGE_APP_CLIENT_ID }}
          private-key: ${{ secrets.AUTOMERGE_APP_PRIVATE_KEY }}
      - if: steps.app.outputs.configured == 'true'
        uses: actions/checkout@v7.0.1
      - id: metadata
        if: steps.app.outputs.configured == 'true'
        uses: dependabot/fetch-metadata@v3.1.0
      - id: eligible
        if: steps.app.outputs.configured == 'true'
        env:
          UPDATED_DEPENDENCIES_JSON: ${{ steps.metadata.outputs.updated-dependencies-json }}
        run: |
          if python3 .github/scripts/dependabot_eligible.py; then
            echo "eligible=true" >> "$GITHUB_OUTPUT"
          else
            echo "::notice::Not every update is a patch or minor update, so this pull request stays open for review."
          fi
      # gh pr merge --auto would merge at once when GitHub reports CLEAN, HAS_HOOKS or UNSTABLE (E8-10); continue only on BLOCKED.
      - id: state
        if: steps.eligible.outputs.eligible == 'true'
        env:
          GH_TOKEN: ${{ steps.token.outputs.token }}
          PR_URL: ${{ github.event.pull_request.html_url }}
        run: |
          for attempt in $(seq 12); do
            state=$(gh pr view "$PR_URL" --json mergeStateStatus --jq .mergeStateStatus)
            if [ "$state" != UNKNOWN ]; then break; fi
            sleep 5
          done
          echo "state=$state" >> "$GITHUB_OUTPUT"
          if [ "$state" != BLOCKED ]; then
            echo "::notice::mergeStateStatus is $state, not BLOCKED, so auto-merge is not enabled and this pull request stays open for review."
          fi
      - if: steps.state.outputs.state == 'BLOCKED'
        env:
          GH_TOKEN: ${{ steps.token.outputs.token }}
          PR_ID: ${{ github.event.pull_request.node_id }}
        run: gh api graphql -f query='mutation($id: ID!) { enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: MERGE}) { pullRequest { autoMergeRequest { enabledAt } } } }' -f id="$PR_ID"
```

- **The missing-secret check** reads the secrets through a step's `env`, because the `secrets` context is not available in `if:` (E8-28). Everything after it is conditional on it, so nothing is skipped silently: the run ends with a notice.
- **The script's exit status 1** covers every "leave open" case, including a crash, so it fails closed; the step itself succeeds and adds a notice, so a major update does not show as a failed run.
- **The poll** waits up to a minute (12 × 5 s) while GitHub still computes the state (`UNKNOWN`).
- **The mutation** takes the pull request's node ID from the event and `MERGE`, its documented default and GitHub's example (E8-15, E8-30). If GitHub rejects it because the pull request has become mergeable meanwhile, the step fails visibly and the pull request stays open (D8-06).
- **Permissions:** `GITHUB_TOKEN` gets only `contents: read` and `pull-requests: read`, which `checkout` and fetch-metadata need; every write uses the App token, which is scoped to this repository and revoked when the job ends (E8-18).

- [ ] **Step 4: Run the checks**

Run: `uv run --directory initializer pytest tests/test_action_pins.py -v`

Expected: PASS, with fetch-metadata and the token action included.

Run: `uv run --directory template/backend pytest tests/repo -v`

Expected: PASS.

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 5: Review both files against D8-05 and D8-06**

Read `dependabot.yml` against D8-05's table and ignore rules, and the workflow against D8-06's trigger, guard, permissions, token, missing-secret behaviour and four steps. Confirm the workflow contains neither `gh pr merge` nor fetch-metadata's `update-type` output.

- [ ] **Step 6: Commit**

```bash
git add template/.github/dependabot.yml template/.github/workflows/dependabot-auto-merge.yml
```

```bash
git commit -m "ci: group Dependabot updates and auto-merge eligible ones once required checks pass"
```

---

### Task 5: Template CI and its Dependabot configuration

**Decisions:** D8-08 (the template workflow's triggers, its three jobs, runners and names), D8-01 (the template repository's own setup action, which every job calls), D8-05 (the template's own Dependabot directories, which include `template/.github/workflows` and both repositories' setup actions), D0-03 (root `.github/` is template-only), D1-08 (`task verify`), D4-08 (SP4's `verify:image` is consumed here, not redefined).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| IC-01 |  |  |  | Support project creation and local development on macOS and Linux. Verify dependency setup, development server startup and shutdown, and project checks on both operating systems. Run each backend and frontend suite once per supported development operating system; do not repeat those suites for production-image architecture smoke tests. Cross-platform verification runs in the project's CI (Continuous integration › Checks); a contributor verifies locally on their own operating system. |  |
| CI-01 | Checks | Template | Initializer checks | Run the initializer behaviour tests specified in Project creation. | [pytest](https://docs.pytest.org/en/stable/getting-started.html) |
| CI-02 | Checks | Template | Baseline project checks | Run the shared checks against an initialized application on each supported development operating system: Ruff lint and formatting checks, ty, pytest, Alembic schema-drift checking, ESLint, Prettier verification, TypeScript checking, Vitest, and generated API freshness and contract checks. Include the agreed Authlib and APScheduler integration tests. Run each suite once per supported development operating system; retain the separate packaged-image architecture checks. | [Task in GitHub Actions](https://github.com/go-task/setup-task) |
| CI-04 | Checks | Template | Architecture smoke tests | In separate native Linux x64 and ARM64 jobs, build and smoke-test the initialized application’s production image as shipped, opening `/` and checking the project name and successful API connection. | [GitHub Actions matrix jobs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations) |
| CI-05 | Checks | Template | Container scope verification | Verify that the shipped Compose configuration defines exactly one application service. | [Compose validation](https://docs.docker.com/reference/cli/docker/compose/config/) |
| CI-15 | Development | Taskfile | CI reuse | For checks shared with local development, GitHub Actions invokes the same tasks. | [Task guide](https://taskfile.dev/docs/guide/) · [Task in GitHub Actions](https://github.com/go-task/setup-task) |

**Files:**

- Create: `.github/actions/setup/action.yml`, `.github/workflows/template-ci.yml`, `.github/dependabot.yml`

**Interfaces:**

- Consumes: `task test`, `task verify` and `task verify:image` (SP4); the offline pin test, whose `DIRECTORIES` already include `.github/workflows` and `.github/actions/setup` (Task 2); `task --dir template frontend:setup` (SP3).
- Produces:
  - The template repository's own setup action, `.github/actions/setup/action.yml`, which every `template-ci` job calls right after `actions/checkout`.
  - Workflow `template-ci` whose jobs report exactly `initializer (ubuntu-26.04)`, `initializer (macos-26)`, `baseline (ubuntu-26.04)`, `baseline (macos-26)`, `image (amd64)` and `image (arm64)`: the template repository's required checks (D8-08).

- [ ] **Step 1: Write `.github/actions/setup/action.yml` and `.github/workflows/template-ci.yml`**

`.github/actions/setup/action.yml` is Task 2's setup action with the template repository's paths:

```yaml
name: setup
description: The shared setup steps every template CI job runs after actions/checkout (D8-01)

runs:
  using: composite
  steps:
    - uses: go-task/setup-task@v2.2.0
    - uses: astral-sh/setup-uv@v10.4.0
    - run: uv python install
      shell: bash
      working-directory: template/backend
    - uses: actions/setup-node@v7.1.0
      with:
        node-version-file: template/frontend/package.json
    - uses: pnpm/action-setup@v6.1.1
      with:
        package_json_file: template/frontend/package.json
```

`.github/workflows/template-ci.yml`:

```yaml
name: template-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

env:
  UV_LOCKED: 1 # no uv command in CI may relock (BT-02)

jobs:
  initializer:
    name: initializer (${{ matrix.os }})
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-26.04, macos-26]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - run: task test

  baseline:
    name: baseline (${{ matrix.os }})
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-26.04, macos-26]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - if: runner.os == 'Linux'
        run: task --dir template frontend:setup
      - if: runner.os == 'Linux'
        run: pnpm --dir template/frontend exec playwright install-deps chromium
      - run: task verify

  image:
    name: image (${{ matrix.arch }})
    strategy:
      fail-fast: false
      matrix:
        include:
          - arch: amd64
            runner: ubuntu-26.04
          - arch: arm64
            runner: ubuntu-26.04-arm
    runs-on: ${{ matrix.runner }}
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: $/.github/actions/setup
      - run: task --dir template frontend:setup
      - run: pnpm --dir template/frontend exec playwright install-deps chromium
      - run: task verify:image
```

- **The Linux browser step** needs the `playwright` binary before `task verify` or `task verify:image` materializes an application, so it first installs the template's own frontend with `task --dir template frontend:setup`. That uses the version the lockfile pins, and `template/.gitignore` keeps `node_modules/` out of every copy the initializer makes (SP3).
- **What each job serves:** `initializer` runs the initializer behaviour tests and the offline pin check (CI-01); `baseline` runs `task verify`, every suite once per operating system, Authlib and APScheduler integration tests included (CI-02, IC-01); `image` builds and smoke-tests the initialized application's image as shipped on each native architecture, which also proves `/` shows the name and "API connected" and that `compose.yaml` defines one service (CI-04, CI-05).
- **Each task's copies** get their own `origin`, so the checks behave the same in any repository holding the template (D1-08).

- [ ] **Step 2: Write `.github/dependabot.yml`**

The same shape as Task 4's file, with these entries, each with one `patterns: ["*"]`, `update-types: [minor, patch]` group and a weekly schedule:

- `uv` with `directories: [/initializer, /template/backend]`;
- `npm` with `directory: /template/frontend`;
- `docker` with `directory: /template`, and the same two `ignore` rules for `python` and `node`;
- `github-actions` with `directories: [/, /.github/actions/*, /template/.github/workflows, /template/.github/actions/*]`: Dependabot reads every `.yml` file in a listed directory other than `/`, and `directories` accepts globs, so it updates the pins in both repositories' workflows and setup actions (E8-29, E8-35).

- [ ] **Step 3: Run the template checks**

Run: `task test`

Expected: all pass, `2 deselected`. The offline pin test now also reads `template-ci.yml` and the template repository's setup action.

Run: `task --list`

Expected: `init`, `test`, `verify` and `verify:image`, each with its description.

- [ ] **Step 4: Review the workflow against D8-08**

Read `template-ci.yml` once against D8-08's table: the two triggers; `permissions: contents: read`; the six job names; `image` on `ubuntu-26.04` and `ubuntu-26.04-arm` as separate jobs; `actions/checkout`, then `$/.github/actions/setup`, in each job; every step after them a task, apart from the Linux browser step.

- [ ] **Step 5: Commit**

```bash
git add .github/actions/setup/action.yml .github/workflows/template-ci.yml .github/dependabot.yml
```

```bash
git commit -m "ci: run the template's checks on both platforms and keep its dependencies and action pins current"
```

---

### Task 6: Repository, publishing and update documentation

**Decisions:** D8-07 (the application README's "Repository setup", the App's creation steps, the required checks, no merge queue; the template README's required checks), D8-04 (the application README's "Publishing"), D8-05 (the Dependabot paragraph and the manual toolchain procedure ending in `task check` and `task image:check`), D8-08 (the template's six required checks), D3-15 (the README's structure; SP3's `## Updating toolchain versions` is extended, not replaced), D4-07 (`## Deployment` stays as SP4 wrote it).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PC-30 | Release | Image | Package visibility | Document the one-time package visibility setting for maintainers who want public, anonymous pulls. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-37 | Deployment | Platforms | Architecture checks | Build and smoke-test the finished production application image as shipped on both `linux/amd64` and `linux/arm64`, including web startup. Require both architecture checks to pass before merge, including for Dependabot PRs. Verify non-root execution, successful migration and application writes with the default named volume. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| CI-08 | Checks | Project | Merge requirements | Require all agreed PR checks before merge. Document the actual required status-check names and repository configuration for both template and generated repositories, including Dependabot PRs. | [Required status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) |
| CI-18 | Dependencies | Dependabot | Repository and merge requirements | Document enabling repository auto-merge and configuring required CI checks. Merge only after those checks pass and any required approvals are satisfied. Never merge directly: `gh pr merge --auto` merges at once when GitHub reports the PR as already mergeable (`mergeStateStatus` `CLEAN`, `HAS_HOOKS` or `UNSTABLE`), for example before required checks are configured, so enable auto-merge only on a PR GitHub cannot merge immediately and otherwise leave it open for review. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |
| CI-19 | Dependencies | Dependabot | Updates | Ship `.github/dependabot.yml` for version-update pull requests covering uv, pnpm, Docker image references and GitHub Actions. In Dockerfiles, Dependabot’s `docker` ecosystem updates only `FROM` lines, so bring any image used by `COPY --from`, such as uv’s, in through a named `FROM` stage. Dependabot does not update `devEngines.runtime`, `devEngines.packageManager` or npm aliases, so the README gives the manual update procedure for the Node.js and pnpm versions and the TypeScript aliases. | [Dependabot ecosystem support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories) |

**Files:**

- Modify: `template/README.md`, `README.md`, `AGENTS.md` (never hard-wrapped)

**Interfaces:**

- Consumes: the workflow, job and secret names from Tasks 2–5; SP4's `## Deployment` (which uses the image sentinel `ghcr.io/spa-template-owner/spa-template-app:latest`); SP3's `## Updating toolchain versions`; SP1's template `README.md` and `AGENTS.md`.
- Produces: the application README sections `## Publishing` (between `## Deployment` and `## Telemetry`) and `## Repository setup` (after `## Authentication` and before `## Updating toolchain versions`); the template README section `## Continuous integration`; the updated maintenance paragraph in the template `AGENTS.md`. None of this text contains any sentinel other than the image sentinel.

- [ ] **Step 1: Write `## Publishing` in `template/README.md`** (D8-04, PC-30)

- Each merge to `main` runs `.github/workflows/release.yml`: it builds the image natively for `linux/amd64` and `linux/arm64`, runs `task image:check` against each pushed image, and only then publishes both as `ghcr.io/spa-template-owner/spa-template-app:latest`, replacing the previous `latest`. No other tag, version or GitHub Release is published, and pull requests publish nothing.
- Each platform image carries BuildKit provenance (`mode=min`) and an SPDX SBOM of its runtime image. Show `docker buildx imagetools inspect ghcr.io/spa-template-owner/spa-template-app:latest --format '{{json .Provenance}}'` and the same with `'{{json .SBOM}}'`, each of which prints one entry per platform.
- When several merges land close together, each is built and tested, and `latest` moves to the newest commit; a merge overtaken by a newer one is not tagged.
- The workflow authenticates with `GITHUB_TOKEN` and `packages: write`, and publishing from the workflow links the package to the repository (E8-06).
- **Package visibility (one-time):** public, anonymous pulls, which the Deployment section's `docker compose up -d` relies on, need the package to be public. An admin of the package sets it in the package's settings (Package settings → Danger Zone → Change visibility → Public); public Container registry packages can be pulled without signing in (E8-07). GitHub's documentation disagrees on whether a package published from a workflow starts with the repository's visibility, so check the package's visibility after the first release. Task 7 adds the behaviour it observed.

- [ ] **Step 2: Write `## Repository setup` in `template/README.md`** (D8-07, CI-08, CI-18, PC-37)

1. **What runs:** `.github/workflows/ci.yml` checks every pull request with the same tasks contributors run: `checks` runs `task setup` and `task check` on Ubuntu 26.04 and macOS 26, and `image` runs `task setup` and `task image:check` natively on amd64 and arm64. `release.yml` publishes (see Publishing). `.github/dependabot.yml` opens weekly update pull requests, and `dependabot-auto-merge.yml` handles them.
2. **`### Required checks`:** on `main`, add a branch ruleset (or branch protection) that requires exactly `checks (ubuntu-26.04)`, `checks (macos-26)`, `image (amd64)` and `image (arm64)`, plus any approvals the project wants. Dependabot's pull requests run the same four checks and GitHub merges them only after the checks pass and required approvals are given. Leave "require branches to be up to date" off: a Dependabot pull request behind `main` reports `BEHIND`, and the workflow then leaves it open for review.
3. **`### Dependabot auto-merge`:**
   - Settings → General → Pull Requests → select **Allow auto-merge** (E8-34).
   - Create the auto-merge GitHub App once per account or organisation: Settings → Developer settings → GitHub Apps → New GitHub App; give it a name and a Homepage URL (the repository's URL will do, E8-34); deselect the webhook's **Active** box; grant the repository permissions Contents, Pull requests and Workflows, each **Read and write**; choose **Only on this account**; create it. Under **Credentials → Key pairs**, choose **New key** and keep the downloaded private key. Install the App on this repository.
   - Add the App's client ID and the private key's contents as the **Dependabot** secrets `AUTOMERGE_APP_CLIENT_ID` and `AUTOMERGE_APP_PRIVATE_KEY`: Settings → Secrets and variables → Dependabot → New repository secret, or at organisation level for selected repositories. Without them, Dependabot pull requests stay open for a manual merge and the workflow says so.
   - What it does: for a Dependabot pull request whose every update is a patch or minor update (0.x minor updates included), and only while GitHub reports it `BLOCKED` because required checks or reviews are outstanding, it enables auto-merge with the App's token; GitHub then merges once everything required has passed, and that merge triggers `release.yml`. Major updates, updates it cannot classify, and pull requests GitHub could merge immediately stay open for review. It never merges directly.
   - Do not use a merge queue with this workflow (E8-09).

- [ ] **Step 3: Extend `## Updating toolchain versions` in `template/README.md`** (D8-05, CI-19)

- Open the section with one paragraph: Dependabot (`.github/dependabot.yml`) opens one weekly pull request per ecosystem for routine minor and patch updates: uv in `backend/`, pnpm in `frontend/` (Dependabot's `npm` ecosystem), the Dockerfile's `FROM` lines, including the named `uv` stage that `COPY --from` reads, and the GitHub Actions in `.github/workflows/` and in the setup action, `.github/actions/setup/`. Major updates arrive as separate pull requests for review. The Python image stays on 3.15 and the Node.js image on 26; moving to a new line is a manual change. Dependabot does not update `devEngines.runtime`, `devEngines.packageManager` or the `typescript7` alias, so those follow the procedure below.
- In SP3's three bullets, every "then `task check`" becomes "then `task check` and `task image:check`", because the image build uses the same declarations (FE-02).

- [ ] **Step 4: Write `## Continuous integration` in the template's `README.md`** (D8-07, D8-08, CI-08)

- `.github/workflows/template-ci.yml` runs on every pull request and on every push to `main`. Its jobs: `initializer` (`task test` on Ubuntu 26.04 and macOS 26), `baseline` (`task verify`, both operating systems), and `image` (`task verify:image`, natively on amd64 and arm64).
- **Required checks:** add a ruleset on `main` that requires exactly `initializer (ubuntu-26.04)`, `initializer (macos-26)`, `baseline (ubuntu-26.04)`, `baseline (macos-26)`, `image (amd64)` and `image (arm64)`. Dependabot's pull requests in this repository run the same six checks; a maintainer merges them after the checks pass. The template does not auto-merge.
- **Dependencies:** `.github/dependabot.yml` updates `initializer/`, `template/backend/`, `template/frontend/`, `template/Dockerfile`, and the action pins in this repository's workflows and setup action and in `template/.github/`'s, so new projects start from current dependencies and actions.

- [ ] **Step 5: Update the template's `AGENTS.md`**

Keep SP4's sentence about `task --list`, which names `init`, `test`, `verify` and `verify:image`, and add after it: template CI runs exactly these tasks; a workflow step after setup is always a task; action pins are exact release tags and runner labels explicit images, never `-latest`, which `task test` checks.

- [ ] **Step 6: Review and run the checks**

Read each section once against Steps 1–5, D8-04, D8-05 and D8-07; every item must be present, with each paragraph and list item on one line.

Run: `task test`

Expected: all pass, `2 deselected`. The rendered README shows the substituted image name, and no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 7: Commit**

```bash
git add template/README.md README.md AGENTS.md
```

```bash
git commit -m "docs: document repository setup, publishing, Dependabot and the template's required checks"
```

---

### Task 7: The end-to-end proof in disposable repositories

**Decisions:** D8-09 (the proof, its steps, the stop for confirmation, deletion afterwards), D8-02 (the four checks observed), D8-03 (the release observed), D8-04 (the visibility behaviour, set and recorded right after the first publish, before Step 10 inspects the published image, then written into the README), D8-06 (auto-merge observed, including the App's permissions), D8-07 (configured exactly as the README says), D8-08 (template CI observed in a disposable copy of the template), D8-05 (Dependabot observed updating a pin in every directory each `dependabot.yml`'s `github-actions` entry lists).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| CI-21 | Verification | Generated repository | End-to-end proof | When the generated repository's workflows are implemented, prove the PR checks, image publication on merge to `main`, Dependabot auto-merge and the operator's download-and-run flow in a disposable public repository under the template owner's account, created from `template/`. Delete the repository and its packages afterwards. This happens during implementation, not during design. |  |

This task also observes, in GitHub itself, CI-01, CI-02, CI-04, CI-05, CI-06, CI-07, CI-15, CI-16, CI-17, CI-18, CI-20, PC-25, PC-26, PC-27, PC-28, PC-29, PC-30, PC-34, PC-36 and PC-37 (design §7). Every observation goes into the handoff with its command and output (IC-05).

**Names used below:** `<DATE>` is the day's date as `yyyymmdd`; `<APP_REPO>` is `SP8-Proof-App-<DATE>`, deliberately mixed-case (Review Focus); `<APP_SLUG>` is `sp8-proof-app-<DATE>`, the slug and image name the initializer derives from it; `<APP>` is `../<APP_SLUG>`, the adjacent destination; `<TEMPLATE_PROOF>` is `sp8-proof-template-<DATE>`; `<SCRATCH>` is a new, empty directory outside both repositories. "A branch from `main`" in `<APP>` means: `git -C <APP> switch main`, then `git -C <APP> pull`, then `git -C <APP> switch -c <branch>`, each run on its own; changes are then committed with `git -C <APP> commit -am "<message>"` (or `--allow-empty`), pushed with `git -C <APP> push origin <branch>`, and proposed with `gh pr create` as in Step 7.

**Interfaces:**

- Consumes: everything from Tasks 1–6; `task init` (SP1); the application's `task setup` and the Playwright `packaged` project (SP4).
- Produces: the observations for the handoff, and one sentence in `## Publishing` recording the package visibility observed.

- [ ] **Step 1: STOP for the user's explicit confirmation**

Do not run anything in this task before the user explicitly confirms it. Tell the user that this task, under the `trackness` account:

- creates two public repositories, `trackness/<TEMPLATE_PROOF>` and `trackness/<APP_REPO>`, and the container package `ghcr.io/trackness/<APP_SLUG>`;
- opens and merges pull requests there, enables auto-merge, adds a ruleset and two Dependabot secrets;
- needs them to: add the `read:packages` and `delete:packages` scopes to `gh` (a browser flow); register and install a GitHub App (a web flow); press **Check for updates** in the Dependabot views when Steps 3, 13 and 15 ask; and set the package public if it starts private;
- deletes both repositories and the package at the end. The App registration stays, because the README makes it once per account; the user may delete it.

Pushing to or configuring `trackness/spa-react-python` is not part of this task (Task 8 asks separately). If the user declines, skip to Task 9 and record CI-21, and every unit above that only this proof observes, as not verified, with the consequence (IC-05).

- [ ] **Step 2: Check the credentials**

Run: `gh auth status`

Expected: the active account is `trackness`, with token scopes including `repo`, `workflow` and `delete_repo`. If `read:packages` or `delete:packages` is missing, the user runs `gh auth refresh --scopes read:packages,delete:packages` and completes the browser flow (E8-34).

- [ ] **Step 3: Prove template CI, and Dependabot's coverage of its directories, in a disposable copy of the template** (D8-09, D8-05; CI-01, CI-02, CI-04, CI-05, CI-15, IC-01)

Run: `gh repo create trackness/<TEMPLATE_PROOF> --public --source . --remote proof --push`

Run: `git switch -c chore/prove-template-ci`

Run: `git commit --allow-empty -m "chore: prove template CI"`

Run: `git push proof chore/prove-template-ci`

Run: `gh pr create --repo trackness/<TEMPLATE_PROOF> --base main --head chore/prove-template-ci --title "chore: prove template CI" --body "Disposable proof for SP8 (D8-09)."`

Run: `gh pr checks <pull request URL> --watch`

Expected: exactly the six checks `initializer (ubuntu-26.04)`, `initializer (macos-26)`, `baseline (ubuntu-26.04)`, `baseline (macos-26)`, `image (amd64)` and `image (arm64)`, all `pass`. `baseline (ubuntu-26.04)` passing includes SP2's IPv6 proxy case on Linux, which no earlier sub-project could run and which fails rather than skips when `::1` is missing (SP2 Task 3). Each `task verify` copy reports its own `origin`, so the checks behave as they will in `trackness/spa-react-python` (D1-08).

Run: `gh pr close <pull request URL>`

Run: `git switch main`

Run: `git branch -D chore/prove-template-ci`

Then prove that Dependabot covers every directory the template repository's `github-actions` entry lists; that coverage rests on Dependabot's source, not its documentation (D8-05, E8-35).

Run: `git switch -c chore/prove-template-dependabot`

In `.github/workflows/template-ci.yml`, `.github/actions/setup/action.yml`, `template/.github/workflows/ci.yml` and `template/.github/actions/setup/action.yml`, one file in each listed directory, change one action pin each to its previous patch release (choose actions whose current release is not `.0`, from `gh api repos/<owner>/<action>/releases --jq '.[].tag_name'`).

Run: `git commit -am "chore: prove Dependabot's coverage of every github-actions directory"`

Run: `git push proof chore/prove-template-dependabot:main`

The user presses **Check for updates** beside each GitHub Actions entry in the Dependabot view of `trackness/<TEMPLATE_PROOF>` (E8-29). Expected: Dependabot's `github-actions` pull requests raise the downgraded pin in each of the four files back to the current release. Record which pull request changes which file. A file that none changes lies in a directory Dependabot does not cover: the handoff reports it with its consequence (IC-06). Close those pull requests unmerged with `gh pr close`.

Run: `git switch main`

Run: `git branch -D chore/prove-template-dependabot`

Run: `git remote remove proof`

- [ ] **Step 4: Create the application and its repository** (D8-09 step 1)

Run: `task init -- --name "SP8 Proof App" --owner trackness --repo <APP_REPO>`

Expected: the application appears at `<APP>`, and its `compose.yaml` says `image: ghcr.io/trackness/<APP_SLUG>:latest`, lowercased.

Run: `git -C <APP> add -A`

Run: `git -C <APP> commit -m "feat: initial application"`

Run: `gh repo create trackness/<APP_REPO> --public --source <APP> --push`

The push to `main` starts `release.yml` (the first publish), and Dependabot may open its first pull requests at once. Their `auto-merge` runs have no App secrets yet: record the notice they log (`… are not both set, so this pull request stays open for a manual merge`) and leave them open. If one of them is the `uv` group's, Steps 13 and 14 work with it once Dependabot refreshes it.

- [ ] **Step 5: Watch the first release and record the package's visibility** (D8-04, PC-27, PC-28, PC-29)

Run: `gh run list --repo trackness/<APP_REPO> --workflow release.yml --limit 1`

Run: `gh run watch <run ID> --repo trackness/<APP_REPO> --exit-status`

Expected: `build (amd64)` and `build (arm64)` pass, each including `task image:check` against `ghcr.io/trackness/<APP_SLUG>@sha256:…`, and `publish` creates `ghcr.io/trackness/<APP_SLUG>:latest`.

Run: `gh api user/packages/container/<APP_SLUG> --jq .visibility`

Record what it prints: this is the behaviour D8-04 asks the README to record. If it prints `private`, the user sets the package public in its settings (E8-07), and this command then prints `public`. This happens here, right after the first publish (D8-03), rather than at D8-09's step 6, because Step 10's `docker buildx imagetools inspect` of a private package would need a registry login.

- [ ] **Step 6: Configure the repository exactly as the README says** (D8-09 step 2, D8-07)

Run: `gh api -X PATCH repos/trackness/<APP_REPO> -F allow_auto_merge=true`

Write `<SCRATCH>/ruleset.json`:

```json
{
  "name": "main",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [
          { "context": "checks (ubuntu-26.04)" },
          { "context": "checks (macos-26)" },
          { "context": "image (amd64)" },
          { "context": "image (arm64)" }
        ]
      }
    }
  ]
}
```

Write `<SCRATCH>/ruleset-disabled.json`, identical except `"enforcement": "disabled"`.

Run: `gh api repos/trackness/<APP_REPO>/rulesets --input <SCRATCH>/ruleset.json`

Record the ruleset `id` it returns as `<RULESET_ID>`.

The user registers the App as the README's `### Dependabot auto-merge` describes, installs it on `trackness/<APP_REPO>`, and passes back its client ID and the downloaded key file's path.

Run: `gh secret set AUTOMERGE_APP_CLIENT_ID --app dependabot --repo trackness/<APP_REPO> --body <client ID>`

Run: `gh secret set AUTOMERGE_APP_PRIVATE_KEY --app dependabot --repo trackness/<APP_REPO> < <path to the private key file>`

- [ ] **Step 7: Observe the four pull-request checks** (D8-09 step 3; CI-06, CI-07, CI-20, PC-34, PC-36, PC-37)

Run: `gh api user/packages/container/<APP_SLUG>/versions --jq length`

Record the count.

Run: `git -C <APP> switch -c chore/prove-checks`

Run: `git -C <APP> commit --allow-empty -m "chore: prove the pull-request checks"`

Run: `git -C <APP> push origin chore/prove-checks`

Run: `gh pr create --repo trackness/<APP_REPO> --base main --head chore/prove-checks --title "chore: prove the pull-request checks" --body "Disposable proof for SP8 (D8-09)."`

Run: `gh pr checks <pull request URL> --watch`

Expected: `checks (ubuntu-26.04)`, `checks (macos-26)`, `image (amd64)` and `image (arm64)` pass. The `auto-merge` job is skipped, because the author is not Dependabot.

Run: `gh api user/packages/container/<APP_SLUG>/versions --jq length`

Expected: the same count as before: the pull request published nothing (PC-34).

- [ ] **Step 8: Prove the checks fail when they should** (BT-02, CI-06)

On a branch from `main`, run `uv add --directory <APP>/backend --frozen idna`, commit, push, and open a pull request. Expected: both `checks` jobs fail at `task setup` with ``The lockfile at `uv.lock` needs to be updated, but `--locked` was provided`` (BT-02 in CI). Close it.

On another branch from `main`, add a docstring to `healthz` in `<APP>/backend/app/health.py` without running `task api:generate`, commit, push, and open a pull request. Expected: both `checks` jobs fail at `check:api` with a diff of `frontend/openapi.json` (CI-06). Close it.

Give each git command on its own, as in Step 7.

- [ ] **Step 9: Merge and observe the release** (D8-09 step 4; PC-25, PC-26, PC-27, PC-28, PC-29)

Run: `gh pr merge <the Step 7 pull request URL> --merge`

Run: `gh run list --repo trackness/<APP_REPO> --workflow release.yml --limit 1`

Run: `gh run watch <run ID> --repo trackness/<APP_REPO> --exit-status`

Expected: both builds pass with `task image:check` against their digests, and `publish` replaces `latest`.

- [ ] **Step 10: Inspect what was published** (PC-25, PC-26, PC-27, PC-28)

Run: `docker buildx imagetools inspect --raw ghcr.io/trackness/<APP_SLUG>:latest`

Expected: an OCI index with a `linux/amd64` and a `linux/arm64` manifest, and two `unknown/unknown` attestation manifests whose `vnd.docker.reference.digest` annotations are those two manifests' digests (E8-27).

Run: `docker buildx imagetools inspect ghcr.io/trackness/<APP_SLUG>:latest --format '{{json .Provenance}}'`

Expected: an SLSA provenance for each of `linux/amd64` and `linux/arm64`, with no `llbDefinition` or `buildConfig` anywhere, which only `mode=max` records (E8-26). `.Provenance` is used whole, because the documented per-platform selection with `index` covers `.Image`, `.SLSA` and `.SBOM` (E8-27).

Run: `docker buildx imagetools inspect ghcr.io/trackness/<APP_SLUG>:latest --format '{{json .SBOM}}'`

Expected: an SPDX document for each of `linux/amd64` and `linux/arm64`, listing the runtime image's Python packages.

Run: `gh api user/packages/container/<APP_SLUG>/versions --jq '[.[].metadata.container.tags]'`

Expected: exactly one version tagged, and its tags are `["latest"]`; every other version is untagged (PC-27).

- [ ] **Step 11: Two merges in quick succession** (Review Focus, D8-03)

Open two pull requests with empty commits, as in Step 7, wait until both have passed their checks, then merge both within a few seconds of each other with `gh pr merge … --merge`.

Expected: both release runs build and test. One `publish` job tags `latest`; the other logs `main has moved on to …` and creates nothing. Then:

Run: `docker buildx imagetools inspect ghcr.io/trackness/<APP_SLUG>:latest --format '{{json (index .Image "linux/amd64").Config.Labels}}'`

Expected: `org.opencontainers.image.revision` is the second merge commit's SHA.

- [ ] **Step 12: Pin one dependency to an older patch release** (D8-09 step 5)

Choose a direct backend dependency that has a newer patch release on PyPI today, and its previous patch release `<older>` (design §10 leaves the choice to the builder). On a branch from `main`, run `uv add --directory <APP>/backend "<name>==<older>"`, commit, push, open a pull request, and merge it after its checks pass.

- [ ] **Step 13: A Dependabot pull request while required checks are off stays open** (Review Focus, CI-18)

Run: `gh api -X PUT repos/trackness/<APP_REPO>/rulesets/<RULESET_ID> --input <SCRATCH>/ruleset-disabled.json`

The user opens Insights → Dependency graph → Dependabot, and presses **Check for updates** beside `backend/uv.lock` (E8-29). Dependabot opens the `uv` group's pull request.

Expected: its `auto-merge` run passes eligibility and logs `mergeStateStatus is …, not BLOCKED, so auto-merge is not enabled and this pull request stays open for review`. After its four checks pass:

Run: `gh pr view <Dependabot pull request URL> --json state,autoMergeRequest`

Expected: `"state": "OPEN"` and `"autoMergeRequest": null`. Nothing was merged directly.

- [ ] **Step 14: The same pull request auto-merges once the checks are required** (D8-09 step 5; CI-16, CI-17, CI-18, PC-27, PC-37)

Run: `gh api -X PUT repos/trackness/<APP_REPO>/rulesets/<RULESET_ID> --input <SCRATCH>/ruleset.json`

Run: `gh pr comment <Dependabot pull request URL> --body "@dependabot recreate"`

Expected: Dependabot recreates the branch, the four checks run again, and the new `auto-merge` run logs the eligible updates, the state `BLOCKED` and a successful mutation.

Run: `gh pr view <Dependabot pull request URL> --json autoMergeRequest,mergedAt,statusCheckRollup`

Expected: `autoMergeRequest.enabledAt` is set, the pull request merged, and `mergedAt` is later than every required check's completion. Then `gh run list --repo trackness/<APP_REPO> --workflow release.yml --limit 1` shows a run for the merge commit, started by the merge, and `latest` changes to it (E8-16).

If Dependabot's job fails for `uv`, record its log from the Dependabot view, repeat Steps 12–14 with a direct frontend dependency (`frontend/package.json`, the `npm` group), and report the `uv` failure (IC-06).

- [ ] **Step 15: A GitHub Actions update auto-merges too, in the workflows and the setup action** (D8-09 step 5; D8-05; the App's Workflows permission, E8-20)

On a branch from `main`, change one action in `<APP>/.github/workflows/ci.yml` and one in `<APP>/.github/actions/setup/action.yml` to its previous patch release (choose actions whose current release is not `.0`, from `gh api repos/<owner>/<action>/releases --jq '.[].tag_name'`), commit, push, and merge after its checks pass. The user presses **Check for updates** beside each GitHub Actions entry in the Dependabot view. Expected: the `github-actions` group's pull requests raise both pins back to the current releases, which shows Dependabot covers `/.github/actions/*` as well as the workflows (E8-35); each is auto-merged after its four checks pass, and its merge triggers `release.yml`. A pin left unchanged is reported with its consequence (IC-06).

- [ ] **Step 16: The operator's download-and-run** (D8-09 step 6; PC-28, PC-30)

Run: `mkdir <SCRATCH>/operator`

Run: `curl -fsSL -o <SCRATCH>/operator/compose.yaml https://raw.githubusercontent.com/trackness/<APP_REPO>/main/compose.yaml`

Run: `docker compose -f <SCRATCH>/operator/compose.yaml up -d --wait`

Expected: Compose pulls `ghcr.io/trackness/<APP_SLUG>:latest` anonymously, creates the named volume, and the service reports healthy. With `-f`, the project directory is the file's own directory, as when the operator runs `docker compose up -d` there (PC-35).

Run: `task --dir <APP> setup`

Run: `env BASE_URL=http://localhost:8000 pnpm --dir <APP>/frontend run e2e --project packaged`

Expected: `6 passed`, including `/` showing `SP8 Proof App` and "API connected".

Run: `docker compose -f <SCRATCH>/operator/compose.yaml down --volumes`

Run: `docker image rm ghcr.io/trackness/<APP_SLUG>:latest`

- [ ] **Step 17: Record the visibility in the template's README** (D8-04)

In `template/README.md`'s `## Publishing`, add one sentence after the visibility paragraph stating what Step 5 observed on the date of the proof: for example, "When this template was proven on <date>, a package first published by the workflow in a public repository was <public|private>." Keep it on one line.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `git add template/README.md`

Run: `git commit -m "docs: record the package visibility observed on the first publish"`

- [ ] **Step 18: Delete everything the proof created** (D8-09 step 7)

Run: `gh repo delete trackness/<APP_REPO> --yes`

Run: `gh repo delete trackness/<TEMPLATE_PROOF> --yes`

Run: `gh api -X DELETE user/packages/container/<APP_SLUG>`

Run: `gh api user/packages/container/<APP_SLUG>`

Expected: HTTP 404, as for `gh repo view trackness/<APP_REPO>` and `gh repo view trackness/<TEMPLATE_PROOF>`.

Run: `rm -rf <APP>`

Run: `rm -r <SCRATCH>`

Remove any image the proof pulled (`docker image ls ghcr.io/trackness/<APP_SLUG>` prints nothing). Record in the handoff that the App registration remains under the account.

---

### Task 8: The real template repository

**Decisions:** D8-09 (pushing to or configuring `trackness/spa-react-python` is a separate step that waits for the user's explicit confirmation), D8-08 and D8-07 (the template's six required checks), and SP1's maintainer note that the repository must be a template repository (E1-06).

- [ ] **Step 1: STOP for the user's explicit confirmation**

Do not run anything in this task before the user explicitly confirms, separately from Task 7, that the template's `main` may be pushed to `trackness/spa-react-python` and that the repository may be configured as below. On 2026-11-27 that repository existed, public and empty, with `is_template` false (E8-34). If the user declines, record that the template repository's required checks and template setting are documented but not configured, with that consequence, and go to Task 9.

- [ ] **Step 2: Push and watch template CI**

Run: `git remote get-url origin`

Expected: `https://github.com/trackness/spa-react-python.git`.

Run: `git push origin main`

Run: `gh run list --repo trackness/spa-react-python --workflow template-ci.yml --limit 1`

Run: `gh run watch <run ID> --repo trackness/spa-react-python --exit-status`

Expected: the six jobs pass.

- [ ] **Step 3: Configure the repository**

Run: `gh api -X PATCH repos/trackness/spa-react-python -F is_template=true`

In a new, empty directory `<SCRATCH>` outside the repository, write `<SCRATCH>/template-ruleset.json`, shaped like Task 7's `ruleset.json` but requiring the six template checks from Task 6 Step 4.

Run: `gh api repos/trackness/spa-react-python/rulesets --input <SCRATCH>/template-ruleset.json`

Run: `gh api repos/trackness/spa-react-python --jq '{is_template, allow_auto_merge}'`

Expected: `{"allow_auto_merge":false,"is_template":true}`. Auto-merge stays off in the template repository (design §2).

Run: `rm -r <SCRATCH>`

---

### Task 9: SP8 acceptance and handoff

**Decisions:** D0-11 (acceptance, the units completed from earlier handoffs, and the handoff).

- [ ] **Step 1: Run the template's checks**

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task verify:image`

Expected: `1 passed`.

- [ ] **Step 2: Check discovery**

Run: `task --list`

Expected: `init`, `test`, `verify` and `verify:image`, each with its description.

Run: `task --dir template --list`

Expected: exactly SP7's list; SP8 adds no application task (CI-14).

- [ ] **Step 3: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1 and 2 and Task 3 Step 3, with its observed result line, the operating system, and the Docker engine and CPU architecture; and every Task 7 and Task 8 observation with its command and output, or the user's decision not to run them.
  - **The action tags and runner labels actually pinned,** with the date they were selected.
  - **Completed from earlier handoffs:** IC-01 on Linux and macOS and both architectures (SP1–SP7); BE-01 and BT-02 in CI (SP2), and SP2's IPv6 proxy case on Linux; FE-01, FE-02, FE-04, FE-23 and FE-29 in CI (SP3); FE-19 in CI on both architectures (SP4); FE-48 and FE-56, the Dependabot gate (SP5); BE-59's timing tests on both operating systems (SP6); SP7's timing tests on both operating systems and architectures.
  - **Outstanding verification, each with its consequence,** including anything Task 7 or Task 8 could not run.

## Evidence

The designs' evidence entries E8-01 to E8-20 (E8-13 included), and the earlier documents' E1-06, E1-11, E1-13, E2-07, E3-14 and E3-32, are cited above without re-verification. The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS (arm64) with uv 0.13.1, Task 3.54.0, `gh` 2.102.0 and Docker Engine 29.8.2, against the primary source named. Versions and tags are observations the implementer re-checks when adding each action, not pins (D0-12).

**E8-21** Current action releases (`gh api repos/<owner>/<action>/releases/latest --jq '[.tag_name, .published_at, .prerelease]'`, each `prerelease` false):

- `actions/checkout` v7.0.1 (2026-07-20); `go-task/setup-task` v2.2.0 (2026-08-09); `astral-sh/setup-uv` v10.4.0 (2026-11-20); `actions/setup-node` v7.1.0 (2026-10-08); `pnpm/action-setup` v6.1.1 (2026-11-03).
- `docker/build-push-action` v7.4.0 (2026-09-15); `docker/metadata-action` v6.2.0 (2026-07-02); `docker/login-action` v4.8.0 (2026-11-05); `docker/setup-buildx-action` v4.4.1 (2026-09-16).
- `actions/upload-artifact` v7.0.2 (2026-10-07); `actions/download-artifact` v8.0.2 (2026-10-07); `dependabot/fetch-metadata` v3.1.0 (2026-04-20); `actions/create-github-app-token` v3.4.0 (2026-11-18).

**E8-22** Runner labels and images (github.com/actions/runner-images `README.md` and the image readmes on `main`).

- Available Images table: "Ubuntu 26.04 | x64 | `ubuntu-latest` or `ubuntu-26.04`"; "Ubuntu 26.04 Arm64 | arm64 | `ubuntu-26.04-arm`"; "macOS 26 Arm64 | arm64 | `macos-latest`, `macos-26` or `macos-26-xlarge`". `ubuntu-latest` has moved to 26.04 since E8-01, so the explicit label matters.
- `Ubuntu2604-Readme.md`: "OS Version: 26.04.1 LTS", "Image Version: 20261116.202.1"; "Docker Compose 5.1.3", "Docker-Buildx 0.39.0", "Docker Client 29.4.2", "Docker Server 29.4.2"; "Python 3.14.4"; "GitHub CLI 2.104.0"; "jq 1.8.1". `Ubuntu2604-Arm64-Readme.md`: "Image Version: 20261116.190.1", the same Docker, Compose, Buildx, Python, GitHub CLI and jq versions.
- `macos-26-arm64-Readme.md`: "OS Version: macOS 26.7.2 (25G332)", "Python3 3.15.2", "GitHub CLI 2.104.0"; Docker is not listed, which is why no Docker job runs on macOS.

**E8-23** `dependabot/fetch-metadata` v3.1.0 (`action.yml`, `src/main.ts`, `src/dependabot/update_metadata.ts`, `src/dependabot/output.ts`).

- Outputs: `updated-dependencies-json`, "A JSON string containing the full information about each updated Dependency."; `update-type`, "The highest semver change being made by this PR".
- Each entry has `dependencyName` and `updateType`, where `const updateType = dependency['update-type'] || calculateUpdateType(lastVersion, nextVersion)`; `calculateUpdateType` returns `''` when either version is missing or they are equal, `version-update:semver-major` when the first segments differ, and `version-update:semver-minor` when the second differ, so 0.9.1 → 0.10.0 is a minor update.
- `core.setOutput('updated-dependencies-json', updatedDependencies)`; `maxSemver` ignores entries without a level. With no metadata the action fails: `core.setFailed('PR does not contain metadata, nothing to do.')`. Its `github-token` input defaults to `${{ github.token }}`.

**E8-24** `actions/create-github-app-token` v3.4.0 (`action.yml`): inputs `client-id` ("GitHub App Client ID"), `private-key` (`required: true`), `owner`, `repositories`, `skip-token-revoke` (default `"false"`); output `token`, "GitHub installation access token"; `post: "dist/post.cjs"`.

**E8-25** The setup actions' inputs (each release's `action.yml`).

- `pnpm/action-setup` v6.1.1: `package_json_file`, "File path to the package.json to read "packageManager" configuration. This path must be relative to the repository root"; `version` not required; `standalone`: "pnpm v12 uses the plain pnpm package's native executable."
- `actions/setup-node` v7.1.0: `node-version-file`, "File containing the version Spec of the version to use. Examples: package.json, …"; `package-manager-cache` caches only when the declared package manager is npm.
- `astral-sh/setup-uv` v10.4.0: `enable-cache` default `"auto"`, "enables caching on GitHub-hosted runners except for release, tag push, pull_request_target, and workflow_run events"; `version` "Defaults to the version in pyproject.toml or `latest`".
- `go-task/setup-task` v2.2.0: `version` default `"3.x"`, `repo-token` default `${{ github.token }}`.

**E8-26** Building with attestations.

- `docker/build-push-action` v7.4.0 README: "By default, this action uses the Git context", so "you don't need to use the actions/checkout action"; the Path context is used "alongside the actions/checkout action" with `context: .`; `docker/setup-buildx-action` is "not required but recommended using it to be able to build multi-platform images, export cache, etc." Inputs include `context`, `outputs`, `platforms`, `provenance` ("shorthand for `--attest=type=provenance`"), `sbom`, `tags` and `labels`; outputs include `digest`.
- `docker/setup-buildx-action` v4.4.1 `action.yml`: no required input; `driver` defaults to `docker-container`.
- **Probe, the default driver:** `docker buildx build --provenance=mode=min --sbom=true --output type=local,…` on the `docker` driver failed with "ERROR: failed to build: Attestation is not supported for the docker driver. Switch to a different driver, or turn on the containerd image store, and try again."
- **Probe, min against max:** on a throwaway `docker-container` builder (BuildKit v0.33.1), a two-line Dockerfile built with `--provenance=mode=min --sbom=true --output type=local` wrote `provenance.json` (`"predicateType": "https://slsa.dev/provenance/v1"`, `internalParameters` holding only `builderPlatform`, `dockerfileVersion` and `targetPlatform`, and `"buildkit_metadata": {}`) and `sbom.spdx.json` (`"predicateType": "https://spdx.dev/Document"`, `"spdxVersion": "SPDX-2.3"`). With `mode=max`, the provenance also held `buildConfig` with `llbDefinition`, and `buildkit_metadata` held `source`. The builder, its container and the BuildKit image it pulled were removed afterwards.
- https://docs.docker.com/build/metadata/attestations/slsa-provenance/: "Values of build arguments, the identities of secrets, and rich layer metadata are not included in `mode=min`"; "All provenance-related data is available under the `.Provenance` attribute", with `--format "{{ json .Provenance.SLSA }}"`.

**E8-27** Distributing a build across runners, and `imagetools`.

- docker/docs at `70d0c07c` (`multi-platform.md`), the recipe E8-03 cites: each matrix job runs `docker/login-action`, `docker/setup-buildx-action` and `docker/build-push-action` with `tags: ${{ env.REGISTRY_IMAGE }}` and `outputs: type=image,push-by-digest=true,name-canonical=true,push=true`, writes `touch "${{ runner.temp }}/digests/${digest#sha256:}"`, and uploads it with `retention-days: 1`; the merge job downloads with `pattern: digests-*` and `merge-multiple: true`, then runs `docker buildx imagetools create … $(printf '${{ env.REGISTRY_IMAGE }}@sha256:%s ' *)` and `imagetools inspect`. The page on `main` now points to the reusable `docker/github-builder` workflow instead, which D8-03 rejected (E8-02).
- https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/: "Create a new manifest list based on source manifests"; `-t`, `--tag`: "Set reference for new image"; "A source can be a manifest digest, manifest reference, or a JSON of OCI descriptor object."
- https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/: `--format` "Format the output using the given Go template"; `--raw` "Show original, unformatted JSON manifest"; "Multi-platform images are supported for `.Image`, `.SLSA` and `.SBOM` fields", selected with `index`, as in `{{json (index .Image "linux/s390x")}}`.
- https://docs.docker.com/build/metadata/attestations/attestation-storage/: the attestation manifest's descriptor has `"vnd.docker.reference.type": "attestation-manifest"`, `vnd.docker.reference.digest` "will contain the digest of the object in the image index that the attestation manifest refers to", and platform `unknown/unknown`.
- `actions/upload-artifact` v7.0.2 and `actions/download-artifact` v8.0.2 `action.yml`: `if-no-files-found` (`error` fails the action), `retention-days`; `pattern`, "A glob pattern matching the artifacts that should be downloaded", and `merge-multiple`, "If true, the downloaded artifacts will be in the same directory specified by path."

**E8-28** Workflow syntax, contexts and events (docs.github.com, Actions reference).

- `jobs.<job_id>.name`: "Use `jobs.<job_id>.name` to set a name for the job, which is displayed in the GitHub UI." Context availability: "`jobs.<job_id>.name` | `github, needs, strategy, matrix, vars, inputs`"; `jobs.<job_id>.runs-on` takes the same contexts; "`jobs.<job_id>.steps.if` | `github, needs, strategy, matrix, job, runner, env, vars, steps, inputs`" (no `secrets`); "`jobs.<job_id>.steps.env` | `github, needs, strategy, matrix, job, runner, env, vars, secrets, steps, inputs`". The pages consulted do not state how a matrix job is named by default, which is why every job sets `name:`.
- `runner.os`: "Possible values are `Linux`, `Windows`, or `macOS`." `runner.temp`: "This directory is emptied at the beginning and end of each job."
- Shells: an unspecified shell on Linux and macOS runs `bash -e {0}`, with `sh` only as the fallback "if no shell is provided and `bash` is not found in the path"; `Ubuntu2604-Readme.md` lists "Bash 5.3.9(1)-release". **Probe:** in a throwaway `python:3.15-slim-trixie` container (removed with `--rm`), `bash -c 'echo "$BASH_VERSION ghcr.io/${GITHUB_REPOSITORY,,}"'` with `GITHUB_REPOSITORY=Trackness/SP8-Proof-App` printed `5.2.37(1)-release ghcr.io/trackness/sp8-proof-app`; macOS's own `/bin/bash` rejects the expansion ("bad substitution"), which does not matter because only Linux jobs use it. Matrix outputs: "When using a matrix, job outputs will be combined from all jobs inside the matrix"; both `build` jobs set the same `image` value.
- Permissions: "If you specify the access for any of these permissions, all of those that are not specified are set to `none`."
- Events: push `GITHUB_SHA` is the "Tip commit pushed to the ref"; `pull_request` runs by default on `opened`, `synchronize` and `reopened`. "Workflows triggered by Dependabot pull requests are treated as though they are from a forked repository".

**E8-29** Dependabot.

- Supported ecosystems (https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories): pnpm, `npm`, "v7, v8, v9, v10, v11, v12", version and security updates supported; GitHub Actions, `github-actions`; the uv row reads "uv | `uv` | v0.11"; "Dependabot will ignore actions or reusable workflows referenced locally".
- dependabot-core `uv/helpers/requirements.txt` on `main` installs `uv==0.13.7`, so the updater runs a uv 0.13 release like the project's.
- Options reference: `schedule.interval` takes `daily`, `weekly`, …; "The `directories` key supports globbing"; groups' `update-types` "Limit the group to one or more semantic versioning levels. Supported values: `minor`, `patch`, and `major`", and `applies-to` "When undefined, defaults to version updates".
- dependabot-core `updater/lib/dependabot/updater/semver_grouping_rules.rb`: a dependency joins a group with `update-types` according to the first of the major, minor and patch segments that increases (`return update_types.include?("minor") if T.must(latest[:minor]) > T.must(current[:minor])`), so a 0.x minor update joins a minor-and-patch group.
- Re-running jobs (https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/manage-your-dependency-security/re-run-dependabot-jobs): Insights → Dependency graph → Dependabot → Recent update jobs → "To the right of the affected manifest file, click **Check for updates**". Comment commands: "`@dependabot recreate`: Recreates the pull request, overwriting any edits that have been made to the pull request."

**E8-30** GitHub API shapes.

- GraphQL introspection (`gh api graphql`, read-only): `EnablePullRequestAutoMergeInput` has `pullRequestId: ID!` and optional `mergeMethod: PullRequestMergeMethod` (`MERGE`, `SQUASH`, `REBASE`), among others; `EnablePullRequestAutoMergePayload` has `pullRequest`.
- `gh api --help` (2.102.0): "For GraphQL requests, all fields other than `query` and `operationName` are interpreted as GraphQL variables." `gh pr view --help` lists the JSON fields `autoMergeRequest`, `mergeStateStatus`, `mergedAt` and `statusCheckRollup`.
- Probes: `gh api repos/actions/checkout/pulls/1 --jq '{node_id, login: .user.login}'` printed a `node_id` (`MDExOlB1bGxSZXF1ZXN0MzAwMzI2NDA0`); `gh api repos/actions/checkout/git/ref/heads/main --jq …` printed `{"ref":"refs/heads/main","sha":"f548e57e…","type":"commit"}`.
- REST: `GET /repos/{owner}/{repo}/releases/latest`, "The latest release is the most recent non-prerelease, non-draft release, sorted by the created_at attribute."

**E8-31** A probe in a throwaway uv project (uv 0.13.1).

- `uv lock --upgrade-package "idna==3.10"` against a declared `idna>=3.20` failed with "your project's requirements are unsatisfiable", which is why Task 7 Step 12 lowers the declared requirement with `uv add` instead.

**E8-33** Playwright v1.65.1 (`packages/utils/hostPlatform.ts`, the latest release on 2026-11-27): `'ubuntu26.04-x64' | 'ubuntu26.04-arm64'` are host platforms, and Ubuntu 26.04 returns `isOfficiallySupportedPlatform: isUbuntu && version === '26.04'`.

**E8-34** Repository configuration for the proof and the template.

- REST rulesets: `POST /repos/{owner}/{repo}/rulesets` (`name` and `enforcement` required; `enforcement` one of `disabled`, `active`, `evaluate`; `ref_name.include` "Also accepts ~DEFAULT_BRANCH"; rule `required_status_checks` with `required_status_checks` items `{context, integration_id?}` and `strict_required_status_checks_policy`); `PUT /repos/{owner}/{repo}/rulesets/{ruleset_id}`; `GET /repos/{owner}/{repo}/rulesets`.
- `PATCH /repos/{owner}/{repo}`: `allow_auto_merge`, "Either true to allow auto-merge on pull requests"; `is_template`, "Either true to make this repo available as a template repository".
- Packages: `DELETE /user/packages/{package_type}/{package_name}`; "OAuth app tokens and personal access tokens (classic) need the read:packages and delete:packages scopes"; "You cannot delete a public package if any version of the package has more than 5,000 downloads."
- `gh` 2.102.0 help: `gh secret set`, `-a, --app string  Set the application for a secret: {actions|agents|codespaces|dependabot}`, with "reads from standard input if not specified" for `--body`; `gh repo create`, `--public`, `--source`, `--remote`, `--push`; `gh repo delete`, `--yes  Confirm deletion without prompting` and "Deletion requires authorization with the `delete_repo` scope"; `gh auth refresh`, `-s, --scopes strings  Additional authentication scopes for gh to have`; `gh pr create`, `--base`, `--head`, `--title`, `--body`, `--repo`; `gh pr checks`, `--watch  Watch checks until they finish`; `gh run watch`, `--exit-status  Exit with non-zero status if run fails`; `gh pr merge`, `-m, --merge  Merge the commits with the base branch`.
- Compose (https://docs.docker.com/reference/cli/docker/compose/): `--project-directory` "Specify an alternate working directory (default: the path of the, first specified, Compose file)", and "all paths in the files are relative to the first configuration file specified with `-f`", so `docker compose -f <dir>/compose.yaml` behaves as `docker compose` run in `<dir>`.
- Allowing auto-merge (https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-auto-merge-for-pull-requests-in-your-repository): Settings, then "General", then "under "Pull Requests", select or deselect **Allow auto-merge**".
- Package visibility (https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility): "On your package's landing page, on the right-hand side, click … Package settings."; "At the bottom of the page, under "Danger Zone", click Change visibility."; "To make the package visible to anyone, select Public."
- Registering an App (https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app): "Under "Homepage URL", type the full URL to your app's website. If you don't have a dedicated URL and your app's code is stored in a public repository, you can use that repository URL."
- `gh api repos/trackness/spa-react-python --jq …` (read-only) printed `{"allow_auto_merge":false,"default_branch":"main","is_template":false,"size":0,"visibility":"public"}`.

**E8-35** Composite actions, and which files Dependabot's GitHub Actions updater reads.

- Metadata syntax (https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax): `name` "**Required** The name of your action."; `description` "**Required** A short description of the action."; `runs` "**Required**"; for a composite action, `runs.using` "You must set this value to `'composite'`."; `runs.steps[*].shell` "Required if `run` is set."
- Workflow syntax (https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), `jobs.<job_id>.steps[*].uses`, "Example: Using an action in the same repository as the workflow at the running commit (recommended)": "The `$/` prefix is the self repository reference. It references an action stored in the same repository as the workflow or action that is currently running, and resolves to that repository at the running commit (the same SHA as the running workflow or action). You do not need to check out the repository first, so it is the recommended way to reference an action within its own repository." "The `$/` syntax is not available in GitHub Enterprise Server." "A `$/` reference must not include an `@{ref}` suffix." The page's comparison table recommends `$/path/to/action` for "Actions in the same repository" and `./path/to/action` for "Edge cases only". Under `./path/to/dir`: "The path to the directory that contains the action in your workflow's repository. You must check out your repository before using the action, and the `./` path resolves against the runner's workspace rather than the repository of the running workflow. For most cases, use the `$/` syntax shown above instead." This template targets github.com and GHCR, so the Enterprise Server limit does not apply.
- dependabot-core on `main`, `github_actions/lib/dependabot/github_actions/file_fetcher.rb` and `constants.rb`: for the directory `/`, `workflow_files` fetches `action.yml` or `action.yaml` and lists `WORKFLOW_DIRECTORY = ".github/workflows"`; for any other directory it lists that directory itself (`workflows_dir = "."`); either way it keeps every file that matches `MANIFEST_FILE_PATTERN = /\.ya?ml$/`. With `directories` globbing (E8-29), `directories: ["/", "/.github/actions/*"]` therefore covers the workflows and each composite action's `action.yml`. In `file_parser.rb`, `dependency_for_declarations` runs `return if string.start_with?(".", "docker://")` and `return unless string.match?(GITHUB_REPO_REFERENCE)`, whose pattern needs `owner/repo` and an `@ref`, so a `uses: $/.github/actions/setup` step is skipped, not reported as a dependency, while the action's own pins are read from its `action.yml`.
