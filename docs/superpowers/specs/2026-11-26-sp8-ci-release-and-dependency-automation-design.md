# SP8 — CI, release and dependency automation: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** CI-01–CI-08, CI-15–CI-21, PC-25–PC-30, PC-34, PC-36, PC-37.
- **Depends on:**
  - SP1: `task test` and `task verify`.
  - SP2 and SP3: `task setup` and `task check`.
  - SP4: `task image:check` with `CHECK_IMAGE`, and the template task `verify:image`.
  - SP7: the authentication-enabled packaged run inside `task image:check` (D7-06).
  - Every public task named in D0-09.
- **Delivers:**
  - Template-repository CI.
  - The generated repository's pull-request workflow, release workflow, Dependabot configuration and auto-merge workflow.
  - Merge-requirement documentation for both repositories.
  - The end-to-end proof in a disposable repository.

**Amended 2026-12-03, by the owner's decision during implementation.** Authentication (SP7) is omitted from this project, so everything here that depends on it is void. The auto-merge design in D8-06, the repository setup in D8-07 and the "Token that enables auto-merge" row in §4 are superseded: the owner required that nothing on GitHub needs configuring after `task init`, and the App design needed an App, two secrets, the "Allow auto-merge" setting and a ruleset in every generated repository. What shipped instead: an `auto-merge` job in `ci.yml` that runs only after the `checks` and `image` jobs of the same run, merges with the workflow's built-in token and starts `release.yml` itself, with no App, secret or repository setting; `task init` does the GitHub work itself: from a clone of the template it asks only what it cannot work out and whether to create the repository, public or private, then creates it with `gh`, commits and pushes the application, and applies the ruleset requiring the project's checks from `.github/required-checks.json`; in a clone of the project's own repository it asks nothing, applies that ruleset, commits and pushes the initialization, and closes the Dependabot pull requests the template's configuration opened. Where `gh` is not used (an `origin` that is an SSH alias, or the answer "no") or a step fails, it prints the commands that remain. D8-01's "calls it right after `actions/checkout`" is superseded too: the built-in token cannot merge a change to a file under `.github/workflows/`, so every action pin lives in a composite action under `.github/actions/` (`setup`, which now does the checkout, `push-image`, `publish`, `auto-merge`) and the workflow files hold none. CI and release run on one platform, Linux on amd64: macOS and arm64 were removed by the owner's decision on 2026-12-04, and the matrices and check names in the body are superseded. CI-18's "never merge directly" no longer describes the implementation; its purpose, merging only after the checks pass, is kept by the job's `needs`. The application README's "Repository setup" section describes what shipped.

## 1. Intent

Every change to the template or to a generated project is checked on macOS and Linux, and its image on amd64 and arm64, by running the same tasks a contributor runs locally. Merging to `main` publishes exactly the images that passed those checks, as `latest`, with provenance and an SBOM. Routine dependency updates merge themselves only when they are patch or minor updates and every required check has passed. All of this is shown working end to end before the sub-project is called done.

## 2. Goals, non-goals, anti-goals

- **Goals:** the units in §8, except CI-03, which the user's feature-removal decision withdraws (D8-08).
- **Non-goals:**
  - Version tags or GitHub Releases (PC-27).
  - Merge queues: the built-in `GITHUB_TOKEN` cannot add pull requests to them (E8-09).
  - Auto-merge in the template repository itself, which the requirements ask only of generated repositories.
- **Anti-goals:**
  - Workflow steps that duplicate what a task already does.
  - Publishing an image that was not the one tested.
  - `gh pr merge --auto` merging immediately.
  - Floating `-latest` runner labels.
  - Running a backend or frontend suite again per architecture (IC-01, PC-36).

## 3. Constraints

The units in §8 except the withdrawn CI-03 (D8-08), plus IN-01, IC-01–IC-07 and CI-14. Runner and action versions follow IC-02 (D0-12).

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| Multi-platform release | (a) Individual actions. On native per-architecture runners, `docker/build-push-action` pushes each platform by digest with `provenance: mode=min` and `sbom: true`. The job then tests that digest with `task image:check`, and a final job creates the `latest` index with `docker buildx imagetools create`. (b) Docker's recommended reusable `docker/github-builder` workflow. | **(a).** Docker now recommends (b), but (b) fails two requirements (E8-02). It hard-codes `mode=max` provenance for public repositories, against PC-25, and Docker's docs say to use individual actions to override that level. It also has no step between the per-platform builds and the tagged publish, so it cannot publish only tested images (PC-27). These are concrete project reasons to depart from it (IC-03). The individual-action pattern is Docker's previously documented recipe, built from current primitives, and buildx keeps attestation manifests when merging (E8-03). |
| CI tool setup | (a) Shared setup steps, in one composite action (D8-01): Task through `go-task/setup-task`, uv through `astral-sh/setup-uv`, Node through `actions/setup-node` reading `frontend/package.json`, pnpm through `pnpm/action-setup` reading `devEngines.packageManager`. (b) `pnpm/setup`, which pnpm's CI page recommends and which also installs Node. | **(a).** FE-02 requires CI to get Node from `actions/setup-node`, which reads `devEngines.runtime` (E8-11). `pnpm/action-setup` supports running alongside it and reads the exact pnpm version from `devEngines.packageManager` when `version` is omitted (E8-11). |
| Pinning | (a) Exact runner images and exact action release tags, updated by Dependabot. (b) `-latest` runner labels and floating action majors. | **(a).** `ubuntu-latest` is mid-migration between images (E8-01). `astral-sh/setup-uv` publishes no floating major tag (E8-11). |
| Token that enables auto-merge | (a) A GitHub App installation token, minted on each run from Dependabot secrets. (b) A fine-grained personal access token. (c) No secret, plus an hourly catch-up release. | **(a), the user's decision (2026-11-27).** Events caused by `GITHUB_TOKEN` start no workflows (E8-16), so an auto-merge enabled with it would skip the release that PC-27 requires for each merge. An App token is GitHub's documented alternative. Unlike (b), it is not tied to a person and needs no rotation. (c) would bend PC-27's "each merge". |

## 5. Design

**D8-01 Runners and shared setup.**
- **Runners:**
  - `ubuntu-26.04` for Linux x64.
  - `ubuntu-26.04-arm` for Linux arm64. Free on public repositories; billed on private ones (E8-01).
  - `macos-26`, which is arm64.
- **Actions:** every action is pinned to its exact current release tag (E8-12).
- **Shared setup steps:** one composite action, `.github/actions/setup/action.yml`, holds them, in the template repository and in `template/.github/` for every generated repository. Every job that runs a task calls it right after `actions/checkout`. Each repository's `dependabot.yml` lists the action's directory, so Dependabot updates its pins with the workflows' (D8-05, E8-35). The steps:
  1. Installs Task (`go-task/setup-task`).
  2. Installs uv (`astral-sh/setup-uv`) and runs `uv python install`, which honours `backend/.python-version` (E8-11).
  3. Installs Node (`actions/setup-node`, `node-version-file: frontend/package.json`).
  4. Installs pnpm (`pnpm/action-setup`, `package_json_file: frontend/package.json`, no `version`). An explicit `version` would silently override `devEngines.packageManager` (E8-11).
- **`UV_LOCKED=1`:** each workflow that runs tasks sets it in its top-level `env`, so no `uv run` in CI can relock (BT-02, E2-07).
- **Linux browsers:** Linux jobs also install Playwright's system dependencies for Chromium, as Vitest's CI guidance shows (E3-14).
- **Same tasks everywhere:** every workflow step after setup is a `task …` invocation, so CI runs exactly what contributors run (CI-15).

**D8-02 Generated repository pull-request workflow (`template/.github/workflows/ci.yml`).** It triggers on `pull_request`, including Dependabot's, and needs no secrets.

| Job | Runs on | Steps | Serves |
|---|---|---|---|
| `checks` | matrix `os: [ubuntu-26.04, macos-26]` | `task setup`, then `task check` | CI-06, CI-20, IC-01, PC-36 |
| `image` | matrix `arch: [amd64, arm64]`, mapped to `ubuntu-26.04` and `ubuntu-26.04-arm` | `task setup`, then `task image:check` | FE-19, CI-06, CI-07, PC-34, PC-37 |

- **`checks`:** each backend and frontend suite runs once per operating system. `task check` includes the API freshness check, the type check, the contract tests and the dev-workflow check. Coverage is printed, never enforced.
- **`image`:** builds the image natively, with no push, and runs only the packaged suites (SP4, plus SP7's `auth` project). That covers non-root execution, migration, writes on the named volume, web startup and the packaged contract.

The required status checks are `checks (ubuntu-26.04)`, `checks (macos-26)`, `image (amd64)` and `image (arm64)` (CI-08, D8-07).

**D8-03 Release workflow (`template/.github/workflows/release.yml`).** It triggers on `push` to `main`. There is no workflow-level concurrency limit, so every merge is built and tested.
- **Job `build`:** a matrix over the two native runners, with `permissions: contents: read, packages: write` (PC-29). Each run:
  1. Checks out, runs the shared setup steps and `task setup`, then logs in to `ghcr.io` with `GITHUB_TOKEN`.
  2. Runs `docker/metadata-action` with `images: ghcr.io/${{ github.repository }}`, which lowercases the name and emits the `org.opencontainers.image.source` label (E8-05, PC-28).
  3. Runs `docker/build-push-action` with:
     - `platforms: linux/<arch>`;
     - `outputs: type=image,push-by-digest=true,name-canonical=true,push=true`;
     - `tags:` set to the bare lowercase repository, because a push by digest needs a name without a tag (E8-03);
     - `provenance: mode=min` (PC-25);
     - `sbom: true`, so BuildKit generates an SPDX inventory from that platform's final runtime image and attaches it to that digest (PC-26, E8-04);
     - the metadata labels.
  4. Runs `CHECK_IMAGE=ghcr.io/<owner>/<repo>@<digest> task image:check` against the pushed digest. This is the "tests" in "builds and tests" (PC-27).
  5. Uploads the digest as an artifact.
- **Job `publish`:** needs every `build` run to succeed and has the same permissions.
  - It uses job-level `concurrency: {group: publish, cancel-in-progress: false}`, so publishes never overlap (E8-14).
  - It tags only if its commit is still the head of `main`. If a newer merge has landed, that newer run publishes instead. `latest` therefore only ever moves forward, to the newest tested commit; a merge superseded in a burst is built and tested but not tagged.
  - It runs `docker buildx imagetools create -t ghcr.io/<owner>/<repo>:latest <amd64 digest> <arm64 digest>`, then `imagetools inspect`.
  - No other tag is created. The per-platform pushes are untagged (PC-27).
  - The `latest` index carries each platform's provenance and SBOM attestation manifests (E8-03).

**D8-04 Package visibility documentation (PC-30).** The application README's "Publishing" section says the following:
- Images are published by the release workflow to `ghcr.io/<owner>/<repo>`, authenticated by `GITHUB_TOKEN` with `packages: write`. The workflow links the package to the repository automatically (E8-06).
- Public, anonymous pulls need the package to be public. An admin of the package can set it to public in the package's settings, and public Container registry packages can be pulled without authentication (E8-07).
- GitHub's documentation is inconsistent about whether a package published from a workflow inherits the repository's visibility (E8-07). The README therefore tells maintainers to check the package's visibility after the first release, and records the behaviour observed during the end-to-end proof (D8-09).

**D8-05 Dependabot configuration (`template/.github/dependabot.yml`).**

| Ecosystem | Directory | Covers |
|---|---|---|
| `uv` | `/backend` | Python dependencies |
| `npm` | `/frontend` | pnpm dependencies; pnpm's ecosystem value is `npm` (E8-08) |
| `docker` | `/` | the Dockerfile's `FROM` lines, including the named uv stage that the binary is copied from (CI-19) |
| `github-actions` | `directories: ["/", "/.github/actions/*"]` | the workflows and the setup action (E8-08, E8-35) |

- **Grouping:** each ecosystem has one group with `patterns: ["*"]` and `update-types: ["minor", "patch"]`, on a weekly schedule, so routine updates arrive as one pull request per ecosystem (CI-16). Major updates arrive as individual pull requests, which CI-17 keeps open for review. One major update therefore never blocks the routine group (E8-08).
- **Version lines the requirements fix:** `ignore` rules keep Docker updates within them (E8-08). Moving to a new line is a deliberate manual change.
  - `python` ignores `version-update:semver-major` and `version-update:semver-minor`, because `dependabot/fetch-metadata` would classify 3.15 → 3.16 as a minor update (BE-01, PC-06; fetch-metadata's `calculateUpdateType`).
  - `node` ignores `version-update:semver-major` (FE-01).
- **Manual updates:** Dependabot does not update `devEngines.runtime`, `devEngines.packageManager` or the `typescript7` alias. The README's "Updating toolchain versions" section gives the manual procedure: edit the declaration, run `pnpm install`, and run `task check` and `task image:check` (CI-19).

The template repository's own `.github/dependabot.yml` covers:
- `uv` at `/initializer` and `/template/backend`;
- `npm` at `/template/frontend`;
- `docker` at `/template`;
- `github-actions` with `directories: ["/", "/.github/actions/*", "/template/.github/workflows", "/template/.github/actions/*"]`.

New projects therefore start from current dependencies (IC-02).
- **Every pin is covered:** Dependabot's GitHub Actions fetcher reads every `.yml`/`.yaml` file in a configured directory other than `/`, and `directories:` accepts globs (E8-29, E8-35). Dependabot therefore updates every pin, including those in the application's workflows and setup action inside `template/`, so no custom network pin check is needed.
- **Pin check:** an offline template check, `initializer/tests/test_action_pins.py`, run by `task test`, asserts that every pin in both repositories' workflows and setup actions is an exact release tag (D8-01).
- **Proof:** that coverage rests on Dependabot's source, not its documentation, so SP8's end-to-end proof confirms that Dependabot covers these directories (D8-09).
- **After creation:** each generated project's own Dependabot keeps its workflows and setup action current.

**D8-06 Auto-merge workflow (`template/.github/workflows/dependabot-auto-merge.yml`).**
- **Trigger and scope:** `on: pull_request`, guarded by `if: github.event.pull_request.user.login == 'dependabot[bot]'`, as GitHub documents (E8-09). `GITHUB_TOKEN` gets only `contents: read` and `pull-requests: read`; every write uses the App token.
- **Token (the user's decision, 2026-11-27):**
  - A first step runs `actions/create-github-app-token` with `client-id: ${{ secrets.AUTOMERGE_APP_CLIENT_ID }}` and `private-key: ${{ secrets.AUTOMERGE_APP_PRIVATE_KEY }}`. These are Dependabot secrets, the only kind a Dependabot-triggered run can read (E8-19).
  - The token is scoped to the current repository by default, expires after 1 hour, and is revoked when the job ends (E8-18). Steps 3 and 4 use it.
  - Auto-merge is therefore enabled by the App, not `GITHUB_TOKEN`, so the merge GitHub later performs triggers `release.yml` like any other merge (E8-16, PC-27).
  - If either secret is missing, the workflow logs a notice and stops, leaving the pull request open for a manual merge. Nothing is skipped silently.
- **App permissions:**
  - Contents (read and write), which merging requires (E8-20).
  - Pull requests (read and write), as GitHub's auto-merge example grants (E8-09).
  - Workflows (read and write), because Dependabot's GitHub Actions updates edit files in `.github/workflows` (E8-20).

  GitHub does not document the exact permission the auto-merge mutation needs. The end-to-end proof confirms this set works (D8-09).
- **Steps:**
  1. `dependabot/fetch-metadata`.
  2. `.github/scripts/dependabot_eligible.py`, a standard-library script that reads `updated-dependencies-json` from the environment (CI-17). It exits 0 only when:
     - the list is non-empty;
     - every entry's `updateType` is `version-update:semver-patch` or `version-update:semver-minor`, which includes 0.x minor updates;
     - no entry's `updateType` is empty or missing.

     Otherwise it exits 1 and the pull request stays open for review. It never uses the single `update-type` output.
  3. `gh pr view "$PR_URL" --json mergeStateStatus`, polled for up to a minute while the status is `UNKNOWN`. The workflow continues only on `BLOCKED`, meaning required checks or reviews are outstanding. Any other state leaves the pull request open for review.
  4. Enable auto-merge with the GraphQL `enablePullRequestAutoMerge` mutation (`gh api graphql`), using the merge method `MERGE` as in GitHub's documented example (E8-09, E8-15). `gh pr merge --auto` is not used, because its client merges at once when the pull request is already mergeable (E8-10). The mutation only enables auto-merge. If GitHub rejects it because the pull request became mergeable in the meantime, the pull request stays open.
- **Script tests:** `backend/tests/repo/test_dependabot_eligible.py`, run by `task check`, covers patch, minor, 0.x minor, major, empty `updateType`, a mixed group and an empty list.

**D8-07 Merge-requirement documentation (CI-08, CI-18).**
- **Application README, "Repository setup":**
  - Enable "Allow auto-merge".
  - Create the auto-merge GitHub App once per account or organisation (E8-17):
    1. Settings → Developer settings → GitHub Apps → New GitHub App.
    2. Deselect the webhook's **Active** box.
    3. Grant the repository permissions Contents, Pull requests and Workflows, each read and write, and choose **Only on this account**.
    4. Under **Credentials → Key pairs**, choose **New key**.
    5. Install the App on the repository.
    6. Add its client ID and private key as the Dependabot secrets `AUTOMERGE_APP_CLIENT_ID` and `AUTOMERGE_APP_PRIVATE_KEY`, at repository level or at organisation level for selected repositories (E8-19). Without them, Dependabot pull requests stay open for a manual merge.
  - Add a branch ruleset or branch protection on `main` that requires the four status checks named in D8-02, plus any approvals the project wants.
  - Dependabot pull requests run the same required checks and are merged by GitHub only after they pass.
  - Do not use a merge queue with this workflow (E8-09).
- **Template README:** lists the template repository's required checks from D8-08.

**D8-08 Template repository CI (root `.github/workflows/template-ci.yml`, template-only).** It triggers on `pull_request` and on `push` to `main`. Every job uses the same shared setup (D8-01, implemented in the template's own `.github/actions/setup`).

| Job | Runs on | Runs | Serves |
|---|---|---|---|
| `initializer` | `ubuntu-26.04` and `macos-26` | `task test`, which includes the offline action-pin check (D8-05) | CI-01, IC-01 |
| `baseline` | `ubuntu-26.04` and `macos-26` | `task verify`: initialize an application, then run its `task setup` and `task check` | CI-02, IC-01 |
| `image` | `ubuntu-26.04` (x64) and `ubuntu-26.04-arm` (arm64), as separate jobs | SP4's `task verify:image` (D4-08) | CI-04, CI-05 |

- **`baseline`:** each suite runs once per operating system. The checks include Ruff, ty, pytest (with the Authlib and APScheduler integration tests), Alembic drift, ESLint, Prettier, TypeScript, Vitest, API freshness and the contract tests.
- **`image`:** initializes an application and runs its `task image:check`. This builds and smoke-tests the image as shipped, opening `/` and checking the project name and "API connected". It also covers the single-service Compose check (SP4 step 8).
- **CI-03 is withdrawn and not implemented.** The user's feature-removal decision of 2026-11-27 (D0-06: never design around removal; no removal verification) withdraws it. There is no `verify:removal` task, removal test or removal job, and §8 keeps CI-03's row only as a record.

The template README lists the required checks: `initializer (ubuntu-26.04)`, `initializer (macos-26)`, `baseline (ubuntu-26.04)`, `baseline (macos-26)`, `image (amd64)` and `image (arm64)` (CI-08).

**D8-09 End-to-end proof (CI-21), during SP8's implementation.** This is outward-facing: it creates public repositories and packages under the `trackness` account. The plan therefore stops for the user's explicit confirmation before the first step.
- **Template CI proof:** template CI is proven the same way, in a second disposable public repository holding the template itself. `task verify` gives its temporary copies their own `origin` (D1-08), so the checks behave as they would in `trackness/spa-react-python`. The same repository confirms that Dependabot covers every directory the template's `github-actions` entry lists, because that coverage rests on Dependabot's source, not its documentation (D8-05, E8-35).
- **The real repository:** pushing to or configuring `trackness/spa-react-python` itself is a separate step, which also waits for the user's explicit confirmation.

The application proof's steps are:
1. Run `task init` (adjacent) from the template, then create a disposable public repository under `trackness` and push the application to it. That push to `main` first publishes the package (D8-03). Just after that first release, set the package to public if needed and record its visibility behaviour (D8-04), before step 4 inspects the image: a private package would need a registry login for `docker buildx imagetools inspect`.
2. Enable auto-merge and the required checks through `gh api`. Create and install the auto-merge App and add its Dependabot secrets, as part of the same confirmed setup. App registration is a web flow, so this step may need the user.
3. Open a pull request and observe all four checks pass.
4. Merge it and observe the release publish `latest`. Inspect the provenance (`mode=min`) and the per-platform SBOMs with `docker buildx imagetools inspect`. Confirm `latest` is the only tag.
5. Pin one dependency to an older patch version so Dependabot opens an update, then observe it auto-merge only after the checks pass. Observe that the merge triggers `release.yml`, which publishes a new `latest`. Repeat with GitHub Actions updates, one in a workflow file and one in the setup action, to confirm the App's permissions suffice and that Dependabot covers `/.github/actions/*` (D8-05).
6. In an empty directory, download `compose.yaml` and run `docker compose up -d`. Observe `/` showing the name and "API connected".
7. Delete the repository and its container package.

Each observation, with its command and output, goes into SP8's handoff (IC-05).

## 6. Interfaces

- **Produces:**
  - The workflows and Dependabot files listed above.
  - The setup composite action, `.github/actions/setup/action.yml`, in both repositories (D8-01).
  - The offline action-pin check, `initializer/tests/test_action_pins.py` (D8-05).
  - The `.github/scripts/dependabot_eligible.py` script and its tests.
  - The README sections "Repository setup", "Publishing" and "Updating toolchain versions".
- **Consumes:** every public task from SP1–SP7 (D0-09), SP4's `CHECK_IMAGE` contract, and SP4's template task `verify:image`.

## 7. Verification

| Check | Proves |
|---|---|
| Template CI green on a pull request in the disposable template repository (D8-09) | CI-01, CI-02, CI-04, CI-05, CI-15, IC-01 |
| The four application checks green in the disposable repository's pull request (D8-09) | CI-06, CI-07, CI-20, PC-34, PC-36, PC-37 |
| A merge in the disposable repository publishes `latest` only, with `mode=min` provenance and an SPDX SBOM for each platform digest | PC-25–PC-29 |
| A Dependabot pull request auto-merges after its checks pass, and its merge triggers the release. The eligibility tests pass. | CI-16–CI-18, PC-27 |
| A downloaded `compose.yaml` runs the published image | PC-30, CI-21 |
| Review: Dependabot ecosystems and the manual toolchain procedure | CI-19 |
| Review: README merge-requirement sections | CI-08 |

CI-03 has no check: it is withdrawn by the user's feature-removal decision and not implemented (D8-08).

## 8. Requirements

CI-03's row is kept as a record only: the user's feature-removal decision withdraws it, and it is not implemented (D8-08).

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| CI-01 | Checks | Template | Initializer checks | Run the initializer behaviour tests specified in Project creation. | [pytest](https://docs.pytest.org/en/stable/getting-started.html) |
| CI-02 | Checks | Template | Baseline project checks | Run the shared checks against an initialized application on each supported development operating system: Ruff lint and formatting checks, ty, pytest, Alembic schema-drift checking, ESLint, Prettier verification, TypeScript checking, Vitest, and generated API freshness and contract checks. Include the agreed Authlib and APScheduler integration tests. Run each suite once per supported development operating system; retain the separate packaged-image architecture checks. | [Task in GitHub Actions](https://github.com/go-task/setup-task) |
| CI-03 | Checks | Template | Feature removal verification | Verify removal of authentication and scheduled jobs independently in disposable generated projects, checking that the remaining application starts and its affected checks pass. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-04 | Checks | Template | Architecture smoke tests | In separate native Linux x64 and ARM64 jobs, build and smoke-test the initialized application’s production image as shipped, opening `/` and checking the project name and successful API connection. | [GitHub Actions matrix jobs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations) |
| CI-05 | Checks | Template | Container scope verification | Verify that the shipped Compose configuration defines exactly one application service. | [Compose validation](https://docs.docker.com/reference/cli/docker/compose/config/) |
| CI-06 | Checks | API | Required contract checks | Require generated-repository PR checks to fail on a stale committed OpenAPI schema or TypeScript client, a failure of the Frontend type checking command against the current client, or failed client contract or packaged-app smoke tests. | [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [Playwright](https://playwright.dev/docs/test-webserver) |
| CI-07 | Checks | API | Packaged contract verification | Exercise a typed success and a nested validation failure through the generated client against an application endpoint whose request body is nested, and verify that the packaged SPA reaches the API. | [Hey API](https://heyapi.dev/docs/openapi/typescript/get-started) · [Playwright](https://playwright.dev/docs/test-webserver) |
| CI-08 | Checks | Project | Merge requirements | Require all agreed PR checks before merge. Document the actual required status-check names and repository configuration for both template and generated repositories, including Dependabot PRs. | [Required status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) |
| CI-15 | Development | Taskfile | CI reuse | For checks shared with local development, GitHub Actions invokes the same tasks. | [Task guide](https://taskfile.dev/docs/guide/) · [Task in GitHub Actions](https://github.com/go-task/setup-task) |
| CI-16 | Dependencies | Dependabot | Update groups | Group routine version updates by ecosystem. | [Dependabot groups](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#groups--) |
| CI-17 | Dependencies | Dependabot | Eligibility | Ship a workflow that enables GitHub auto-merge for patch and minor updates, including both on 0.x. Keep major updates and updates the workflow cannot classify open for review. Evaluate every update in a grouped PR and enable auto-merge only when every update qualifies. Classify each update from `dependabot/fetch-metadata`'s `updated-dependencies-json` output, not its `update-type` output, which reports only the highest classified level and ignores updates without one; an update whose `updateType` is empty cannot be classified. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |
| CI-18 | Dependencies | Dependabot | Repository and merge requirements | Document enabling repository auto-merge and configuring required CI checks. Merge only after those checks pass and any required approvals are satisfied. Never merge directly: `gh pr merge --auto` merges at once when GitHub reports the PR as already mergeable (`mergeStateStatus` `CLEAN`, `HAS_HOOKS` or `UNSTABLE`), for example before required checks are configured, so enable auto-merge only on a PR GitHub cannot merge immediately and otherwise leave it open for review. | [Dependabot workflow metadata and auto-merge](https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions) · [GitHub auto-merge requirements](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request) |
| CI-19 | Dependencies | Dependabot | Updates | Ship `.github/dependabot.yml` for version-update pull requests covering uv, pnpm, Docker image references and GitHub Actions. In Dockerfiles, Dependabot’s `docker` ecosystem updates only `FROM` lines, so bring any image used by `COPY --from`, such as uv’s, in through a named `FROM` stage. Dependabot does not update `devEngines.runtime`, `devEngines.packageManager` or npm aliases, so the README gives the manual update procedure for the Node.js and pnpm versions and the TypeScript aliases. | [Dependabot ecosystem support](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories) |
| CI-20 | Automation | GitHub Actions | Pull-request checks | Ship a working generated-repository PR workflow invoking the same local project-check tasks listed under Baseline project checks, together with the agreed packaged-image checks. Coverage remains informational. | [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Task in GitHub Actions](https://github.com/go-task/setup-task) |
| CI-21 | Verification | Generated repository | End-to-end proof | When the generated repository's workflows are implemented, prove the PR checks, image publication on merge to `main`, Dependabot auto-merge and the operator's download-and-run flow in a disposable public repository under the template owner's account, created from `template/`. Delete the repository and its packages afterwards. This happens during implementation, not during design. |  |
| PC-25 | Release | Image | Provenance | Attach BuildKit provenance in `mode=min` when publishing generated application images to GHCR. | [Docker provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/) |
| PC-26 | Release | Image | SBOM | Attach an SPDX software bill of materials to each published platform image on GHCR. Generate the inventory from that platform’s final runtime image and associate it with the exact image digest. | [Docker SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/) |
| PC-27 | Release | Workflow | Merge to main | Each merge to `main` builds and tests the production image for both supported platforms and publishes the tested images to GHCR as `ghcr.io/<owner>/<repo>:latest`, replacing the image previously under that tag. Publish no other tag: no version numbers, release tags or GitHub Releases. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) · [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-28 | Release | Image | Registry destination | Publish each generated application’s tested images to GitHub Container Registry (`ghcr.io/<owner>/<repo>`) by default. Lowercase `<owner>/<repo>` in every image reference, including `compose.yaml`’s `image:`, as OCI repository names require. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-29 | Release | Image | Publishing authentication | Grant the publishing job `packages: write` and authenticate with its `GITHUB_TOKEN`. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-30 | Release | Image | Package visibility | Document the one-time package visibility setting for maintainers who want public, anonymous pulls. | [GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) |
| PC-34 | Deployment | Compose | Published image verification | Pull-request workflows perform the agreed checks without publishing images. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| PC-36 | Deployment | Platforms | Test suite execution | On generated-project PRs, run the backend (pytest) and frontend (Vitest) suites once per supported development operating system, without repeating them for production-image architecture smoke tests. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |
| PC-37 | Deployment | Platforms | Architecture checks | Build and smoke-test the finished production application image as shipped on both `linux/amd64` and `linux/arm64`, including web startup. Require both architecture checks to pass before merge, including for Dependabot PRs. Verify non-root execution, successful migration and application writes with the default named volume. | [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) |

## 9. Evidence

Each claim was checked on 2026-11-26 against the primary source named in its entry.

- **E8-01** GitHub-hosted runners (https://docs.github.com/en/actions/reference/runners/github-hosted-runners; github.com/actions/runner-images README and issues #14747, #14748).
  - Arm64 labels: `ubuntu-24.04-arm, ubuntu-22.04-arm, ubuntu-26.04-arm`. Public repositories: "Use of the standard GitHub-hosted runners is free and unlimited on public repositories." Private repositories: "These runners draw from your GitHub account's included compute usage, and are then charged at the per-minute rates."
  - `ubuntu-26.04`: "Ubuntu 26.04 and Ubuntu 26.04 Arm64 are now generally available".
  - The `ubuntu-latest` migration "will be rolled out over a period of several weeks beginning October 19, 2026. We plan to complete the migration by November 19, 2026". docs.github.com still links `ubuntu-latest` to the 24.04 image.
  - macOS: `macos-latest`, `macos-15`, `macos-26` are arm64. The runner-images README maps `macos-latest` to macOS 26 Arm64.
- **E8-02** `docker/github-builder` v1.20.0 (`.github/workflows/build.yml`, README; https://docs.docker.com/build/ci/github-actions/attestations/).
  - Provenance is set by repository visibility: ``Build.resolveProvenanceAttrs(`mode=min,version=v1`)`` for private repositories, and `mode=max,version=v1` otherwise.
  - Docker's attestations page: "These levels aren't caller inputs. Use individual actions below if you need to override the provenance level for a private repository."
  - The `finalize` job depends only on `registry-identities`, `prepare` and `build`, so no caller step can run between build and tagged publish.
  - The multi-platform page: "Use individual actions when you need to configure the job's Docker Engine or run other steps alongside the build."
- **E8-03** Push by digest and merge (docker/docs at commit `70d0c07c`, `content/manuals/build/ci/github-actions/multi-platform.md`; buildx `tests/imagetools.go`; BuildKit `util/push/push.go`).
  - "The following workflow will build the image for each platform on a dedicated runner using a matrix strategy and push by digest. Then, the `merge` job will create manifest lists and push them".
  - The recipe used `outputs: type=image,push-by-digest=true,name-canonical=true,push=true`.
  - buildx's test is described in its source as `// testImagetoolsMergeSourcesWithAttestations verifies merged sources retain attestation manifests.`
  - BuildKit rejects a tagged reference: `if byDigest && !reference.IsNameOnly(parsed) { return errors.Errorf("can't push tagged ref %s by digest", …) }`.
  - Attestation survival is shown by source and tests, not stated in the docs.
- **E8-04** build-push-action v7.4.0 (README inputs; `src/context.ts`; https://docs.docker.com/build/ci/github-actions/attestations/).
  - "`provenance` | Bool/String | Generate provenance attestation for the build".
  - "`sbom` | Bool/String | Generate SBOM attestation for the build".
  - "If the GitHub repository is public, provenance attestations with `mode=max` are automatically added to the image."
  - "SBOM attestations aren't automatically added to the image. To add SBOM attestations, set the `sbom` input of the `docker/build-push-action` to true."
- **E8-05** metadata-action v6.2.0 (README; `src/meta.ts`).
  - "this action will automatically: Lowercase the image name".
  - `sanitizeImageName(name: string): string { return name.toLowerCase();`.
  - It emits `org.opencontainers.image.source=${this.repo.html_url}`.
- **E8-06** GHCR publishing (https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).
  - "`GITHUB_TOKEN` to publish packages associated with the workflow repository."
  - "The easiest way to connect a repository to a container package is to publish the package from a workflow using `${{secrets.GITHUB_TOKEN}}`, as the repository that contains the workflow is linked automatically."
  - Permissions table: "`packages: write` permits an action to upload and publish packages on GitHub Packages."
- **E8-07** Package visibility.
  - https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility: "anyone with admin permissions to the package can set the package to private or public"; "By default, if you publish a package that is linked to a repository, the package automatically inherits the access permissions (but not the visibility) of the linked repository."; "in the Container registry, public packages allow anonymous access and can be pulled without authentication or signing in via the CLI."
  - Conflict: https://docs.github.com/en/packages/managing-github-packages-using-github-actions-workflows/publishing-and-installing-a-package-with-github-actions states "The package inherits the visibility and permissions model of the repository where the workflow is run." The end-to-end proof records the observed behaviour (D8-04).
- **E8-08** Dependabot options (https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference; https://docs.github.com/en/code-security/dependabot/working-with-dependabot/keeping-your-actions-up-to-date-with-dependabot).
  - Ecosystem rows: "| pnpm | `npm` |", "| uv | `uv` |", "| Docker | `docker` |", "| GitHub Actions | `github-actions` |".
  - "Use `directories` to define a list of multiple directories of manifests."
  - Groups take `patterns`.
  - "The `directory` must be set to `"/"` to check for workflow files in `.github/workflows`."
  - Options reference: "For GitHub Actions, use the value `/`. Dependabot will search the `/.github/workflows` directory, as well as the `action.yml/action.yaml` file from the root directory." The supported-ecosystems page: "Dependabot will ignore actions or reusable workflows referenced locally (for example, `./.github/actions/foo.yml`)." The documentation describes only `/`; Dependabot's source reads every YAML file in any other directory it is given, which is how D8-05 covers the setup action (E8-35).
  - Groups: "`update-types` | Limit the group to one or more semantic versioning levels. Supported values: `minor`, `patch`, and `major`." and "By default, a group will include updates for all semantic versions (SemVer)." GitHub's Example 3 groups `update-types: ["minor", "patch"]`, with the result: "All major updates will continue to be raised as individual pull requests."
  - Ignore: "`update-types` | Ignore updates to one or more semantic versioning levels. Supported values: `version-update:semver-patch`, `version-update:semver-minor`, and `version-update:semver-major`." For a Docker image tag, the dependency name is "The full name of the repository".
- **E8-09** Automating Dependabot (https://docs.github.com/en/code-security/tutorials/secure-your-dependencies/automate-dependabot-with-actions; …/troubleshoot-dependabot/dependabot-on-actions).
  - The documented workflow uses `on: pull_request`, `permissions: contents: write / pull-requests: write`, `if: github.event.pull_request.user.login == 'dependabot[bot]'` and `run: gh pr merge --auto --merge "$PR_URL"`.
  - "If the target branch uses a merge queue, the built-in `GITHUB_TOKEN` cannot add pull requests to the queue."
  - "By default, GitHub Actions workflows triggered by Dependabot get a `GITHUB_TOKEN` with read-only permissions. You can use the `permissions` key in your workflow to increase the access for the token".
- **E8-10** `gh pr merge` (gh v2.106.0 `pkg/cmd/pr/merge/merge.go`; GraphQL `MergeStateStatus`).
  - `cmdutil.FlagErrorf("--merge, --rebase, or --squash required when not running interactively")`.
  - `autoMerge: opts.AutoMergeEnable && !isImmediatelyMergeable(pr.MergeStateStatus)`, where `isImmediatelyMergeable` is true for `CLEAN`, `HAS_HOOKS` and `UNSTABLE`.
  - The enum values are `BEHIND`, `BLOCKED`, `CLEAN`, `DIRTY`, `DRAFT`, `HAS_HOOKS`, `UNKNOWN` and `UNSTABLE`.
- **E8-11** Setup actions.
  - `pnpm/action-setup` v6.1.1 README: "Omit `version` input to use the version in the [`packageManager` or `devEngines.packageManager` field in the `package.json`]". `action.yml`: `package_json_file` "File path to the package.json to read "packageManager" configuration". `run.ts` throws only on a `packageManager` mismatch with an explicit `version`, and otherwise returns the explicit `version`.
  - `actions/setup-node` v7.1.0 `docs/advanced-usage.md`: "When using the `package.json` input, the action will look in the following fields … Then it checks `devEngines.runtime` for an entry with `"name": "node"`."
  - `astral-sh/setup-uv` v10.4.0: no floating `v10` tag. The v8.0.0 release notes say "No more major and minor tags".
  - uv's GitHub guide: "we recommend the official `astral-sh/setup-uv` action" and `uv python install` "will respect the Python version pinned in the project."
  - `go-task/setup-task` v2.2.0 `action.yml`: `version` default `"3.x"`.
- **E8-12** Current action releases: `actions/checkout` v7.0.1, `actions/upload-artifact` v7.0.2, `actions/download-artifact` v8.0.2, `docker/build-push-action` v7.4.0, `docker/metadata-action` v6.2.0, `pnpm/action-setup` v6.1.1, `actions/setup-node` v7.1.0, `astral-sh/setup-uv` v10.4.0 and `go-task/setup-task` v2.2.0. These were the releases on 2026-11-26; the plan re-selects current versions when it adds each action (D0-12).
- **E8-14** Concurrency (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).
  - "there can be at most one running job or workflow in a concurrency group at any time".
  - "By default, any existing `pending` job or workflow in the same concurrency group will be canceled and the new queued job or workflow will take its place."
  - "You can use `jobs.<job_id>.concurrency` to ensure that only a single job or workflow using the same concurrency group will run at a time."
- **E8-15** Enabling auto-merge (https://docs.github.com/en/graphql/reference/pulls). `enablePullRequestAutoMerge`: "Enable the default auto-merge on a pull request." Its input takes `pullRequestId` and `mergeMethod`, which "If omitted, defaults to MERGE".
  - GitHub's documentation does not say what the mutation does on an already-mergeable pull request. The auto-merge page says only that "The option to enable auto-merge is shown only on pull requests that cannot be merged immediately".
  - `gh`'s immediate merge happens on the client side (E8-10). The workflow therefore checks for `BLOCKED` first, and the end-to-end proof observes the outcome (D8-09).
- **E8-16** Events from `GITHUB_TOKEN` (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).
  - "When you use the repository's `GITHUB_TOKEN` to perform tasks, events triggered by the `GITHUB_TOKEN` will not create a new workflow run". The exceptions are: "`workflow_dispatch` and `repository_dispatch` events always create workflow runs", and `pull_request` opened, synchronize and reopened events, which create runs in an approval-required state.
  - "If you do want to trigger a workflow from within a workflow run, you can use a GitHub App installation access token or a personal access token instead of `GITHUB_TOKEN`".
  - GitHub's documentation does not say whether a merge that auto-merge performs, after being enabled with `GITHUB_TOKEN`, counts as such an event. The peter-evans/enable-pull-request-automerge README says: "Note that if you use the default `GITHUB_TOKEN`, as in the example, the merge will not trigger further workflow runs."
- **E8-17** Registering and installing a GitHub App (https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app; …/managing-private-keys-for-github-apps; https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app).
  - Registration path: "click **Settings**", "click **Developer settings**", "click **GitHub Apps**", "Click **New GitHub App**".
  - Webhook: "if you do not want your app to receive webhook events, deselect **Active**".
  - Install location: "select **Only on this account** or **Any account**".
  - Private key: "In the left sidebar, click **Credentials**, then click **Key pairs**." / "Click **New key**."
  - Installation: "If the app requires repository permissions, select **All repositories** or **Only select repositories**."
- **E8-18** `actions/create-github-app-token` v3.4.0 (`action.yml` and README).
  - `client-id` is "GitHub App Client ID". `app-id` carries `deprecationMessage: "Use 'client-id' instead."` `private-key` is required.
  - "If `owner` and `repositories` are empty, access will be scoped to only the current repository."
  - "An installation access token expires after 1 hour." "Unless the `skip-token-revoke` input is set to true, the token is revoked in the `post` step of the action".
- **E8-19** Dependabot secrets (https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshoot-dependabot/dependabot-on-actions; …/configure-access-to-private-registries).
  - "When a Dependabot event triggers a workflow, the only secrets available to the workflow are Dependabot secrets."
  - Repository level: "select **Secrets and variables**, then click **Dependabot**", then "Click **New repository secret**".
  - Organisation level: "From the **Repository access** dropdown list, choose an access policy."
- **E8-20** App permissions (https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request; https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app).
  - Merging a pull request works with "GitHub App installation access tokens", and "The fine-grained token must have the following permission set: "Contents" repository permissions (write)".
  - "If your app specifically needs to access or edit Actions files in the `.github/workflows` directory, request the "Workflows" repository permission."
  - "For GraphQL requests, you should test your app to ensure that it has the required permissions".
- **E8-13** `docker compose config --services` (https://docs.docker.com/reference/cli/docker/compose/config/): "Print the service names, one per line."

E8-29 and E8-35 are the SP8 plan's entries, checked on 2026-11-27, and are carried here because D8-01 and D8-05 cite them.

- **E8-29** Dependabot.
  - Supported ecosystems (https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories): GitHub Actions, `github-actions`; "Dependabot will ignore actions or reusable workflows referenced locally".
  - Options reference: "The `directories` key supports globbing".
- **E8-35** Composite actions, and which files Dependabot's GitHub Actions updater reads.
  - Metadata syntax (https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax): for a composite action, `runs.using` "You must set this value to `'composite'`."; `runs.steps[*].shell` "Required if `run` is set."
  - dependabot-core on `main`, `github_actions/lib/dependabot/github_actions/file_fetcher.rb` and `constants.rb`: for the directory `/`, `workflow_files` fetches `action.yml` or `action.yaml` and lists `WORKFLOW_DIRECTORY = ".github/workflows"`; for any other directory it lists that directory itself (`workflows_dir = "."`); either way it keeps every file that matches `MANIFEST_FILE_PATTERN = /\.ya?ml$/`. With `directories` globbing (E8-29), `directories: ["/", "/.github/actions/*"]` therefore covers the workflows and each composite action's `action.yml`.
  - In `file_parser.rb`, `dependency_for_declarations` runs `return if string.start_with?(".", "docker://")` and `return unless string.match?(GITHUB_REPO_REFERENCE)`, whose pattern needs `owner/repo` and an `@ref`, so a step that calls the local setup action is skipped, not reported as a dependency, while the action's own pins are read from its `action.yml`.

## 10. Left to the builder

- **Action versions:** the exact releases current at implementation time (D0-12).
- **Workflow YAML:** layout, dependency caching and job timeouts. `setup-uv`'s `enable-cache` defaults to `auto`, which enables caching on GitHub-hosted runners for most events (setup-uv v10.4.0 `action.yml`). Any other caching is chosen from the documentation of the selected action versions.
- **Proof mechanics (D8-09):** how the dependency pinned for the auto-merge proof is chosen. It must be a real patch-level update available on the day.
