# SP1 — Template repository and initializer: design

- **Umbrella design:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) — read it first; this document uses its decisions (D0-xx) and conventions.
- **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** PJ-01, PJ-02, PJ-03, PJ-04, PJ-05, PJ-06, LI-01, RI-01, RI-02.
- **Depends on:** nothing; this is the first sub-project (D0-02).
- **Delivers to later sub-projects:** the `template/` application root with its sentinel identifiers (D0-03, D0-04), `task init`, `template/THIRD-PARTY-NOTICES`, and the template's `task verify`, which every later sub-project uses to check its work against initialized application output (D0-11).

## 1. Intent

A developer who wants a new React + FastAPI application gets one with a single `task init`. They can start from a clone of the template, or from a GitHub repository created from it, and both routes produce the same application files. The initializer comes first because the template's own rule (RI-02) is that scaffold changes are verified against initialized output: from SP2 onwards every sub-project is checked through it.

## 2. Goals, non-goals, anti-goals

- **Goals:** PJ-01–PJ-06 exactly as specified; MIT licensing with the notice carried into every application (LI-01); the template README and AGENTS.md (RI-01, RI-02); a maintainer command that materializes an application and runs its checks.
- **Non-goals:** committing, pushing, creating GitHub repositories or adding remotes in the new application; updating an already-initialized application from a newer template; a templating language or engine; collecting anything beyond the identifiers the application needs.
- **Anti-goals (failure even if it "works"):** writing anything before every validation has passed; in-place initialization touching `.git` (a failed run's rollback may refresh only the index's cached stat data, D1-06), ignored local files or anything outside the application's paths; inferring the template identity from a directory name or the current remote; a sentinel value surviving into an application; adjacent and in-place output differing for the same inputs.

## 3. Constraints

The units in §8, plus the umbrella's cross-cutting units (IN-01, IC-01–IC-07, CI-14): macOS and Linux, current stable tools, verified claims, removable features, discoverable tasks.

## 4. Approaches

| Approach | Trade-off | Verdict |
|---|---|---|
| **A. One stdlib Python script plus the git CLI.** It renders `template/` into memory, validates everything, then writes. | Needs no dependencies, so it runs before anything is installed. It is easy to unit-test with pytest and `tmp_path`. | **Picked** (my call). |
| B. Copier or cookiecutter with Jinja placeholders. | Adds a dependency. PJ-01 requires one Python initialization script that uses the checked-out source. Placeholder syntax would also stop `template/` from being a valid, lockable project (D0-04). | Rejected. |
| C. Shell commands in the Taskfile. | PJ-01 requires Python. URL parsing and validation in sh would be fragile, and PJ-06's behaviour tests would be awkward. | Rejected. |

## 5. Design

**D1-01 Initializer location and runtime.** The initializer lives in `initializer/`, which is template-only material (D0-03), as its own uv project:
- `initializer/pyproject.toml` has no runtime dependencies and a `dev` dependency group with pytest, plus `initializer/uv.lock`.
- The one initialization script is `initializer/init_project.py`, standard library only.
- Its tests live in `initializer/tests/`.

The root `Taskfile.yml` task `init` runs `uv run --no-project --python 3.15 initializer/init_project.py {{.CLI_ARGS}}`. That runs the standard-library script on a uv-managed CPython 3.15 without creating `initializer/.venv` or installing the `dev` group (E1-09). Neither destination therefore gains template-only material (PJ-03, PJ-05). `test` and `verify` run through the uv project, which brings pytest. The prerequisites for initialization are git, Task and uv. Python needs no separate install, because uv downloads a managed interpreter when one is needed (E1-07). Serves PJ-01, RI-01.

**D1-02 Inputs, validation and derived identifiers.** The script takes `--name`, `--owner` and `--repo`. When stdin is a terminal it prompts for any missing required value; otherwise a missing value is an error.

| Mode | Required inputs | Source of owner and repo |
|---|---|---|
| Adjacent (template checkout) | `--name`, `--owner`, `--repo` | the inputs |
| In place (application checkout) | `--name` | `origin`; an `--owner` or `--repo` that differs from `origin` is rejected |

Validation happens before any file is touched:
- **`name`:** 1–64 characters, matching `^\w[\w .-]*$` with no trailing space. That is Unicode letters, digits and underscore, plus space, period and hyphen. The value is substituted unescaped into HTML, JSON, Python, TypeScript, YAML and Markdown, so quotes, `<`, `&`, `$`, `#`, `:` and braces are excluded.
- **`owner` and `repo`:** must have the shapes accepted from a GitHub remote (D1-03). Their lowercase forms must also each match the OCI repository-name component grammar `[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*`, so the derived image reference is valid (E1-04).
- **slug:** derived as `repo` lowercased, with `.` and `_` replaced by `-`. It must match `^[a-z0-9]+(-[a-z0-9]+)*$` and be at most 64 characters, so every line carrying it stays formatter-stable (D0-04).
- **No sentinel text:** a name, owner or repository containing `spa-template` or `SPA Template` (case-insensitive) is rejected up front. Otherwise the absence check (D1-04) would fail after rendering, with a confusing error.
- **image:** `ghcr.io/<owner lowercased>/<repo lowercased>`, lowercased as PC-28 requires.

Derived values are computed once and reused:
- The slug names the adjacent destination directory, the Python and npm project names, and the default telemetry service name.
- The image is used for `compose.yaml`'s `image:` and in the documentation.

Serves PJ-01, PJ-03.

**D1-03 Origin parsing and mode selection.** The script reads `git remote get-url origin` at the checkout root and accepts three forms:
- HTTPS: `https://github.com/<owner>/<repo>[.git][/]`
- scp-like SSH: `[user@]<host>:<owner>/<repo>[.git]`
- URL SSH: `ssh://[user@]<host>[:port]/<owner>/<repo>[.git]`

An SSH host is accepted in three cases:
- it is `github.com`;
- it is `ssh.github.com`, GitHub's SSH-over-HTTPS-port host (E1-05);
- `ssh -G <host>` reports `hostname` as either of those. This lets SSH host aliases defined in `~/.ssh/config` work (E1-03).

The identity is normalized by stripping `.git` and any trailing slash, then lowercasing, and is compared with the fixed constant `trackness/spa-react-python`. A match selects adjacent creation; any other GitHub repository selects in-place initialization. A missing `origin`, an unparseable URL or a non-GitHub host stops the script before any change, with an error that shows the value found and the accepted forms. Serves PJ-02.

**D1-04 One transformation, two writers.** `render(checkout) -> dict[relative_path, (bytes, mode)]` is a pure function used by both destinations. It runs these steps in memory:
1. **List the sources** with `git ls-files -z --cached --others --exclude-standard -- template/`, which gives tracked files plus untracked files that are not ignored (E1-02). Content comes from the working tree, so a maintainer's uncommitted scaffold changes are included while ignored build output such as `.venv/`, `node_modules/` and `dist/` is not. Paths listed but missing from the working tree are skipped.
2. **Re-root:** strip the `template/` prefix and rename `AGENTS.md.tmpl` to `AGENTS.md`.
3. **Substitute** the sentinel values (D0-04) in every file that decodes as UTF-8. The image reference is replaced first, then the display name, then the slug. Other files are copied byte for byte, and the executable bit is preserved.
4. **Assert** that no sentinel string remains (case-insensitive) and that no two sources map to the same path.

The application's README, AGENTS file, Taskfile and workflows live at their application-root paths under `template/`, so re-rooting places them correctly. Template-only material is everything outside `template/` (D0-03), so it is absent by construction. The template's licence notice is preserved through `THIRD-PARTY-NOTICES` (D1-07). Serves PJ-01, PJ-05.

**D1-05 Adjacent creation (template checkout).**
1. The destination is `<parent of checkout root>/<slug>`. If any filesystem entry exists there, the run is rejected during validation.
2. The script creates the directory, runs `git init --initial-branch=main` in it and writes the rendered files. It makes no commit and adds no remote.
3. If a write fails, it deletes the destination it created, which did not exist before. It never writes inside the template checkout.

Serves PJ-03.

**D1-06 In-place initialization (application checkout).**
- **Preconditions, all checked during validation:**
  - `git --no-optional-locks status --porcelain --untracked-files=normal` prints nothing.
    - `--no-optional-locks` stops `status` from writing its refreshed index, which would change `.git` (E1-08).
    - The untracked-files mode is passed explicitly because a user's `status.showUntrackedFiles` setting can change the default (E1-01).
    - Ignored files are not listed and do not count as dirty.
  - `template/` exists, meaning the checkout has not already been initialized.
- **Changes:**
  - Delete every tracked path that is not an application path; this is the template-only material.
  - Write the rendered files, then remove directories left empty.
  - Never touch `.git` or ignored files, and leave every change uncommitted.
- **Repeated initialization is rejected before any change:**
  - A second in-place run fails because `template/` is gone and the working tree is dirty.
  - A second adjacent run fails because the destination exists.
- **On a write error,** roll back automatically by running `git restore --source=HEAD --staged --worktree -- .` and `git clean -fd`. The tree was clean beforehand, so this restores its files exactly, and `-fd` never touches ignored files. Only if the rollback itself fails does the script print those commands for the user to run.
  - A rollback runs only when the write phase fails after every validation has passed: a file error (disk full, permission denied, read-only filesystem), Ctrl-C, or an unexpected exception.
  - A failed in-place run may refresh the index's cached stat data, with its entries unchanged, because git rewrites `.git/index` when it restores files (E1-14). Nothing else in `.git` changes.

Serves PJ-04, PJ-06.

**D1-07 Licensing.**
- **Template:** a root `LICENSE` with the MIT licence text and the line `Copyright (c) 2026 trackness`. This file is template-only.
- **Application:** `template/THIRD-PARTY-NOTICES` opens with the template's copyright and permission notice, under a heading that names its source, `https://github.com/trackness/spa-react-python`. Later sub-projects append the notices for any third-party source they copy into the application (SP3: shadcn/ui components). SP4 copies the file into the production image.
- **No application licence:** the application ships no `LICENSE`, and its README says the consuming project chooses its own licence.

Serves LI-01.

**D1-08 Template Taskfile and `verify`.** The root `Taskfile.yml` is template-only and defines three public tasks, each with a `desc` (CI-14):
- **`init`:** D1-01.
- **`test`:** the initializer behaviour tests (PJ-06), run with pytest.
- **`verify`:** materializes an application and runs its own checks. It shares PJ-06's checkout-copy fixture:
  1. Copy the checkout's sources (same listing rule as D1-04, applied to the whole checkout) into `<tmp>/spa-react-python`, as a git repository whose `origin` is `https://github.com/trackness/spa-react-python.git`.
  2. Run `task init` there with fixed maximum-length identifiers: a 64-character display name containing non-ASCII letters, and a repository name giving a 64-character slug (D0-04). Adjacent mode puts the application in `<tmp>/<slug>`.
  3. Run that application's `task setup` and `task check`, and print its path.

  It is a pytest test selected by a marker. The default `task test` run deselects it. SP1 proves steps 1 and 2. The skeleton application has no `setup` or `check` until SP2, so SP1's handoff records step 3 as outstanding, and SP2's first task makes `verify` green (D0-11).

Template CI (SP8) invokes these same tasks (CI-15). Serves RI-02, PJ-06.

**D1-09 Template README and AGENTS.md.**
- **`README.md`** (RI-01) covers:
  - what the template provides, summarizing the application's features by area;
  - the initialization prerequisites (D1-01);
  - both creation paths, with commands: (1) clone the template and run `task init`; the application appears next to the clone, after which you `cd` into it, add a remote and commit; (2) create a repository from the template on GitHub ("Use this template"; the new repository starts from a single commit of the template's default branch, E1-06), clone it and run `task init` in place, then review and commit;
  - a maintainer note that the repository's **Template repository** setting must be enabled, which needs admin permission (E1-06);
  - the identifiers requested and what each derives (D1-02).
- **`AGENTS.md`** (RI-02):
  - names the root Taskfile as the entry point for maintenance and verification, discoverable through `task --list`;
  - says scaffold changes must be verified with `task verify` (initialized output), not only `task test`;
  - says application files use the sentinel identifiers (D0-04) and never a real project's names.

**D1-10 Initial application skeleton.** SP1 creates only what initialization needs: `template/README.md` (titled with the sentinel display name), `template/AGENTS.md.tmpl`, `template/Taskfile.yml`, `template/THIRD-PARTY-NOTICES` and `template/.gitignore`. Later sub-projects fill these in. The PJ-06 tests add their own fixture files under the copied `template/` to cover workflow placement and binary files, so SP1 ships no placeholder workflow.

## 6. Interfaces

- **Produces:**
  - `template/` as the application root;
  - the sentinel identifiers, which every later sub-project uses wherever the project's name, slug or image appears;
  - `task init -- --name <name> [--owner <owner> --repo <repo>]`;
  - `task verify`, the acceptance gate every later sub-project runs on initialized output;
  - `template/THIRD-PARTY-NOTICES`, which SP3 appends to and SP4 copies into the image.
- **Consumes:** nothing.

## 7. Verification

`initializer/tests/` (pytest with `tmp_path`) proves each owned unit. Every test runs against a copy of the checkout placed under `tmp_path`, whose `origin` the test sets.

| Check | Proves |
|---|---|
| Both paths with identical inputs produce identical file maps (paths, bytes, modes). The template origin and the application origin are each covered in HTTPS, scp-like SSH and `ssh://` forms. | PJ-02, PJ-05, PJ-06 |
| The adjacent destination is `<parent>/<slug>`. The in-place destination is the checkout root. | PJ-03, PJ-04, PJ-06 |
| After adjacent creation, the destination is a repository on `main` with no commits and no remote, and the checkout's `git status` and file hashes are unchanged. After in-place initialization, the whole `.git` directory is byte-identical, compared file by file, and the changes are uncommitted. | PJ-03, PJ-04, PJ-05 |
| A write failure or Ctrl-C forced during in-place initialization leaves the checkout as it was: clean, with identical file hashes and index entries (`git ls-files --stage`). In `.git`, only the index's cached stat data may differ (E1-14). | PJ-04, PJ-06 |
| Output paths are exactly the rendered set: no template-only paths, no `.tmpl` names, and no sentinel strings (case-insensitive). | PJ-05, PJ-06 |
| Each rejection leaves the tree unchanged (hashes compared): invalid name, owner and repo; missing, unparseable and non-GitHub `origin`; an existing adjacent destination; a dirty in-place checkout, separately for a modified tracked file and for an untracked file; and repeated initialization in both modes. | PJ-01, PJ-02, PJ-06 |
| An SSH host alias resolves through the `ssh -G` resolver (the resolver function is substituted in the test). | PJ-02 |
| `THIRD-PARTY-NOTICES` in the output contains the MIT copyright and permission notice, and `LICENSE` is absent from the output. SP4 checks the copy inside the image (D0-11). | LI-01 |
| The README and AGENTS.md cover every item RI-01 and RI-02 list (reviewed). `task --list` shows `init`, `test` and `verify` with their descriptions. | RI-01, RI-02, CI-14 |

Tests that run git isolate its configuration, so that a developer's global hooks and settings cannot change the result. They set `GIT_CONFIG_GLOBAL` to an empty file and `GIT_CONFIG_NOSYSTEM=1`, clear any `GIT_CONFIG_COUNT`/`GIT_CONFIG_PARAMETERS` entries, and set `user.name` and `user.email` locally.

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-01 | Initialization | Script and task | Entry point | Provide one Python initialization script, invoked by `task init` from the checkout root. Use the checked-out source. Collect only project identifiers required by the application, derive repeated values consistently and validate inputs before changing files. | [Task](https://taskfile.dev/docs/guide/) |
| PJ-02 | Initialization | Destination | Selection | Determine the GitHub owner and repository name from `origin`, supporting HTTPS and SSH forms. Compare the normalized identity against the fixed canonical template identity `trackness/spa-react-python`; do not infer the template identity from the current checkout’s directory name or its current remote. A match selects adjacent creation; a different GitHub repository selects in-place initialization. Stop with an actionable error if the identity cannot be determined. | [Git remote](https://git-scm.com/docs/git-remote) |
| PJ-03 | Initialization | Destination | Template checkout | Create `<checkout-parent>/<project-slug>`, rejecting an existing destination. Leave the template checkout unchanged. Initialise a fresh Git repository in the destination with `main` as its initial branch (`git init --initial-branch=main`). | [Git init](https://git-scm.com/docs/git-init) |
| PJ-04 | Initialization | Destination | Application checkout | Initialise in place without changing `.git`. Require a clean working tree before making changes. | [Git status](https://git-scm.com/docs/git-status) |
| PJ-05 | Initialization | Application files | Transformation | Use the same application-file transformation for both destinations. Substitute project identifiers and place the application’s README, AGENTS file, Taskfile and workflows at their required paths. Remove template-only maintenance and initialization material from the resulting application. Preserve licence notices. Leave changes uncommitted. Use `template/AGENTS.md.tmpl` as the source for the application’s root `AGENTS.md`, removing the `.tmpl` suffix. |  |
| PJ-06 | Verification | Initializer | Behaviour | Test both initialization paths with identical project inputs. Use `trackness/spa-react-python` as the template origin and a different GitHub repository as the application origin; cover HTTPS and SSH remote forms. Verify equivalent application files, correct destinations, the required Git behaviour and absence of template-only material. Verify rejection of invalid inputs, an existing adjacent destination, a dirty in-place checkout and repeated initialization before changing existing files. | [pytest temporary directories](https://docs.pytest.org/en/stable/how-to/tmp_path.html) |
| LI-01 | Licensing | MIT |  | License the template under MIT, copyright holder `trackness`. Include its copyright and permission notice in each initialized application’s `THIRD-PARTY-NOTICES`, and copy that file into the production image. The consuming project chooses the licence for its own work. | [MIT](https://opensource.org/license/mit) |
| RI-01 | Repository instructions | Template | README | Explain what the template provides, initialization prerequisites, both `task init` creation paths and the identifiers initialization requests. |  |
| RI-02 | Repository instructions | Template | AGENTS.md | Identify this repository’s Taskfile as the entry point for maintenance and verification commands, discoverable through `task --list`. Explain that scaffold changes must be verified against initialized application output, not only against initializer tests. | [Task](https://taskfile.dev/docs/guide/) |

## 9. Evidence

Each claim this document adds was checked against the primary source on 2026-11-26.

- **E1-01** `git status` untracked and ignored defaults. git-status(1) for git 2.54.0 (local manual page, `/Library/Developer/CommandLineTools/usr/share/man/man1/git-status.1`) says: "When `-u` option is not used, untracked files and directories are shown (i.e. the same as specifying `normal`)". It also says: "The default can be changed using the `status.showUntrackedFiles` configuration variable". Ignored files appear only with `--ignored`, documented as "Show ignored files as well."
- **E1-02** `git ls-files` selection options. `git ls-files -h` for git 2.54.0 lists: "-c, --[no-]cached show cached files in the output (default)", "-o, --[no-]others show other files in the output", "--exclude-standard add the standard git exclusions" and "-z separate paths with the NUL character".
- **E1-03** `ssh -G` resolution. ssh(1) (local manual page, `/usr/share/man/man1/ssh.1`, lines 276–283) says `-G` "Causes ssh to print its configuration after evaluating Host and Match blocks and exit." Running `ssh -G example-alias-not-configured` locally printed a `hostname example-alias-not-configured` line among the resolved settings, which shows the `hostname` key the resolver reads.
- **E1-04** OCI repository names (https://github.com/opencontainers/distribution-spec/blob/v1.1.1/spec.md, lines 155–162, latest release v1.1.1). Quote: "`<name>` MUST match the following regular expression: `[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*(\/[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*)*`".
- **E1-05** SSH over the HTTPS port (https://docs.github.com/en/authentication/troubleshooting-ssh/using-ssh-over-the-https-port). Quote: "The hostname for port 443 is `ssh.github.com`, not `github.com`." The page's example `~/.ssh/config` stanza maps `Host github.com` to `Hostname ssh.github.com`, `Port 443`.
- **E1-06** Template repositories (https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template and …/creating-a-template-repository). Quotes: "A new fork includes the entire commit history of the parent repository, while a repository created from a template starts with a single commit."; "Anyone with admin permissions to a repository can make the repository a template."; the setting is named "**Template repository**".
- **E1-08** Index refresh by `git status`. git-status(1) for git 2.54.0 (local manual page, "BACKGROUND REFRESH") says: "By default, `git status` will automatically refresh the index, updating the cached stat information from the working tree and writing out the result." It also says: "Scripts running `status` in the background should consider using `git --no-optional-locks status`". Reproduced: a plain `git status` rewrote `.git/index` after a timestamp-only change, and `git --no-optional-locks status` did not.
- **E1-09** uv project mode leaves a virtual environment. Probed with uv 0.13.1. `uv run --project initializer` created `initializer/.venv`, whose own `.gitignore` contains `*`, and wrote `uv.lock`. `uv run --no-project --python <version> initializer/init_project.py` left the directory unchanged.
- **E1-07** uv Python downloads (https://docs.astral.sh/uv/concepts/python-versions/, uv 0.13.10). Quotes: "By default, uv will automatically download Python versions if they cannot be found on the system."; "uv will respect Python requirements defined in `requires-python` in the `pyproject.toml` file during project command invocations."
- **E1-14** The designed rollback and `.git/index`. This entry is the SP1 plan's, checked on 2026-11-27 with git 2.54.0, and is carried here because D1-06 cites it.
  - git-clean(1) (local manual page): "Normally, only files unknown to Git are removed, but if the `-x` option is specified, ignored files are also removed."
  - **Probe, rollback,** in a committed repository with an ignored `template/__pycache__/junk.pyc` and isolated configuration: the tracked `template/README.md` was deleted, `README.md` edited and `backend/app.txt` added. Then `git restore --source=HEAD --staged --worktree -- .` and `git clean -fd` ran, the latter printing "Removing backend/". Afterwards `git status --porcelain --ignored` showed only `!! template/__pycache__/`, and `README.md` had its committed content.
  - **Probe, hashes of `.git`:** before and after, `HEAD`, `config`, refs, logs and objects were unchanged, but `.git/index` changed from `4419c2a4…` to `0f0e1ef7…`. Repeating the scenario with `git --no-optional-locks restore --worktree -- .` alone also changed it, from `0f0e1ef7…` to `db033427…`.

## 10. Left to the builder

- The exact prompt wording and error messages. Each error must name what was found and what to do next.
- The exact maximum-length identifiers `verify` uses, within D1-08's constraints.
- File-writing details beyond preserving bytes and the executable bit.
