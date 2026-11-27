# SP1 — Template repository and initializer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A template repository whose `task init` turns `template/` into a new application, either next to a template clone or in place in a repository created from the template, and whose `task verify` materializes an application so every later sub-project can check its work against initialized output.

**Architecture:** `template/` is the application root, written with sentinel identifiers (D0-03, D0-04, D0-05). One standard-library script, `initializer/init_project.py`, validates every input, renders `template/` into memory with one pure transformation, and only then writes it with one of two writers: adjacent or in place. Its pytest suite in `initializer/tests/` runs every scenario against a git copy of the checkout under `tmp_path`, with the developer's git configuration isolated.

**Tech Stack:** CPython 3.15 standard library, the git and ssh command-line tools, Task, uv, pytest.

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp1-template-and-initializer-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Read both designs before starting; this plan implements what they decide and cites their decisions and evidence by ID.

**Prerequisite:** none. SP1 is first in the order D0-02 fixes (SP1 → SP2 → … → SP8).

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP1 owns PJ-01, PJ-02, PJ-03, PJ-04, PJ-05, PJ-06, LI-01, RI-01 and RI-02, and delivers the `template/` root, `task init`, `task verify`, licensing and the template's own documentation.
- D0-02: SP1 runs first; every later sub-project starts from SP1's finished state and must keep its checks green.
- D0-11: acceptance runs through the application's own tasks in output that `task verify` materializes. The handoff lists the checks run, their results, and any verification not yet possible with its consequence. LI-01 is completed by SP4 (the notices file inside the image), and `task verify` step 3 by SP2.
- D0-12: a dependency is selected as the then-current stable release when the task that needs it adds it, verified against that version's documentation and recorded in `initializer/pyproject.toml` and `initializer/uv.lock`. This plan names no version beyond CPython 3.15.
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

- **Prerequisites:** git, Task and uv. uv downloads CPython 3.15 when it is missing (E1-07), so Python needs no separate install (D1-01).
- **Commands:** every command in this plan is one command, run from the repository root unless a step says otherwise. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** files under `template/` express the project's identity only through `ghcr.io/spa-template-owner/spa-template-app`, `SPA Template App` and `spa-template-app`. Apart from those sentinels, they never contain `spa-template` or `SPA Template` in any letter case, so `template/` prose never says "SPA template". The initializer rejects any output that breaks this.
- **Errors:** every error names what was found and what to do next (design §10). Tests pin only the fragments shown in their assertions; other wording is the implementer's.
- **Tests:** every test that runs git does so under the autouse `isolated_git` fixture (Task 3), so a developer's hooks, signing, aliases and ignore settings cannot change a result.

## Review Focus

Inputs the designs imply that are most likely to bite a person using the initializer. Each line names the test that pins it.

- **Ctrl-C or any other exception during the writes:** the run is undone exactly like a write error, and a half-written application never remains (the anti-goal "a partially written initialization"). Pinned by `test_adjacent_interrupt_removes_destination` (Task 4) and `test_in_place_interrupt_rolls_back` (Task 5).
- **An `origin` URL that carries a token**, such as `https://x-access-token:<token>@host/o/r.git` in CI: the error shows the value found with the credentials masked as `***@`, never the token. Pinned by `test_errors_never_echo_credentials` (Task 2).
- **A pasted name with a trailing newline or space:** it is rejected. Python's `$` matches before a trailing newline (E1-12), so validation uses `re.fullmatch`. Pinned by the `"App\n"` and `"App "` cases of `test_derive_rejects_name` (Task 1).
- **A repository-local `status.showUntrackedFiles=no`:** an untracked file still blocks in-place initialization, because the status check passes `--untracked-files=normal` explicitly (E1-01). Pinned by the `hide_untracked` case of `test_in_place_rejections_change_nothing` (Task 5).
- **An ignored local file sitting at an application path** in the application checkout: initialization is rejected before any change, rather than overwriting a file git does not track. Pinned by the `ignored_at_application_path` case of `test_in_place_rejections_change_nothing` (Task 5).

## File structure

| Path | Responsibility | Task |
|---|---|---|
| `.gitignore` | Template-only. Ignores `__pycache__/`; CPython writes bytecode by default (E1-12) | 1 |
| `Taskfile.yml` | Template-only root Taskfile: `test`, `init`, `verify` | 1, 4, 6 |
| `initializer/pyproject.toml`, `initializer/uv.lock` | Template-only uv project. No runtime dependencies; `dev` group with pytest; pytest configuration | 1 |
| `initializer/init_project.py` | The one initialization script, standard library only | 1–5 |
| `initializer/tests/support.py` | Shared constants and plain helpers. A module, so `parametrize` can use them | 1–4 |
| `initializer/tests/conftest.py` | Shared fixtures: `isolated_git`, `make_checkout`, `fail_write`, `initialized_app` | 3, 4 |
| `initializer/tests/test_identifiers.py` | Input validation and derivation | 1 |
| `initializer/tests/test_origin.py` | `origin` parsing and SSH host resolution | 2 |
| `initializer/tests/test_render.py` | The transformation and the licence notice | 3 |
| `initializer/tests/test_adjacent.py` | Adjacent creation, shared rejections, and the `task init` entry point | 4 |
| `initializer/tests/test_in_place.py` | In-place initialization, rollback, and equivalence of the two paths | 5 |
| `initializer/tests/test_taskfile.py`, `initializer/tests/test_verify.py` | `task --list` discovery; the `verify`-marked acceptance test | 6 |
| `LICENSE` | Template-only MIT licence | 3 |
| `template/README.md`, `template/AGENTS.md.tmpl`, `template/Taskfile.yml`, `template/THIRD-PARTY-NOTICES`, `template/.gitignore` | The initial application skeleton that later sub-projects fill in | 3 |
| `README.md`, `AGENTS.md` | Template-only documentation for users and maintainers | 7 |

---

### Task 1: Initializer project and identifier validation

**Decisions:** D1-01 (the `initializer/` uv project, `dev` group with pytest), D1-02 (validation and derived identifiers), D0-04 (identifiers containing sentinel text are rejected), D0-12 (pytest selected with `uv add`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-01 | Initialization | Script and task | Entry point | Provide one Python initialization script, invoked by `task init` from the checkout root. Use the checked-out source. Collect only project identifiers required by the application, derive repeated values consistently and validate inputs before changing files. | [Task](https://taskfile.dev/docs/guide/) |

**Files:**

- Create: `.gitignore`, `Taskfile.yml`, `initializer/pyproject.toml`, `initializer/uv.lock`, `initializer/init_project.py`, `initializer/tests/support.py`, `initializer/tests/test_identifiers.py`

**Interfaces:**

- Consumes: nothing.
- Produces:
  - `init_project.InitError(Exception)`: its message is the user-facing error.
  - `init_project.Identifiers`: a frozen dataclass `(name: str, slug: str, image: str)`.
  - `init_project.derive(name: str, owner: str, repo: str) -> Identifiers`: validates all three inputs, then computes `slug` and `image` once.
  - `init_project.ask(value: str | None, flag: str) -> str`: returns `value` when it is not `None`. Otherwise it prompts `"<flag>: "` if `sys.stdin.isatty()`, or raises `InitError` naming `--<flag>`.
  - Constants: `IMAGE_SENTINEL = "ghcr.io/spa-template-owner/spa-template-app"`, `NAME_SENTINEL = "SPA Template App"`, `SLUG_SENTINEL = "spa-template-app"`, and `SENTINEL_TEXT = re.compile(rb"spa[- ]template", re.IGNORECASE)`. `SENTINEL_TEXT` is the one absence pattern for both inputs (encoded) and output bytes.
  - `SEGMENT = r"[A-Za-z0-9._-]+"`: the GitHub path-segment shape for `owner` and `repo`, shared with Task 2's parser.
  - `support.EXAMPLE_NAME = "Example Café App"`, `EXAMPLE_OWNER = "Example-Owner"`, `EXAMPLE_REPO = "Example.App_Name"`, `EXAMPLE_SLUG = "example-app-name"` and `EXAMPLE_IMAGE = "ghcr.io/example-owner/example.app_name"`, written as literals.
  - `task test` runs `uv run pytest -m "not verify"` in `initializer/`. The pytest marker `verify` is registered.

- [ ] **Step 1: Create the uv project**

Run: `uv init --bare --name initializer --python 3.15 initializer`

Expected: only `initializer/pyproject.toml` is created, with `requires-python = ">=3.15"`, `dependencies = []` and no `[build-system]` (E1-10).

- [ ] **Step 2: Add pytest to the `dev` group**

Run: `uv add --directory initializer --dev pytest`

Expected: `[dependency-groups]` gains `dev = ["pytest>=<then-current>"]`, and `initializer/uv.lock` is written (E1-10, D0-12). Check the selected release's documentation for the `[tool.pytest]` options used in Step 3 (E1-11).

- [ ] **Step 3: Configure pytest, ignores and the `test` task**

Append to `initializer/pyproject.toml`. This uses pytest's native TOML table, with strict mode, which the lockfile makes safe (E1-11):

```toml
[tool.pytest]
strict = true
testpaths = ["tests"]
pythonpath = [".", "tests"]
markers = [
    "verify: materializes an application and runs its own setup and check tasks (task verify)",
]
```

Create `.gitignore` containing the single line `__pycache__/`. Create `Taskfile.yml`:

```yaml
version: '3'

tasks:
  test:
    desc: Run the initializer behaviour tests
    dir: initializer
    cmds:
      - uv run pytest -m "not verify"
```

- [ ] **Step 4: Write the failing tests**

`initializer/tests/support.py` holds the five `EXAMPLE_*` literals above. `initializer/tests/test_identifiers.py`:

```python
import io
import sys

import pytest

from init_project import Identifiers, InitError, ask, derive
from support import EXAMPLE_IMAGE, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG


class FakeTerminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_derive_computes_slug_and_image():
    assert derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO) == Identifiers(EXAMPLE_NAME, EXAMPLE_SLUG, EXAMPLE_IMAGE)


def test_derive_accepts_maximum_lengths():
    assert derive("N" * 64, "o", "r" * 64) == Identifiers("N" * 64, "r" * 64, "ghcr.io/o/" + "r" * 64)


@pytest.mark.parametrize("name", ["", " App", "App ", "App\n", "N" * 65, "a<b", "Tom & Jerry", "$HOME", "a:b", "{x}", '"q"', "it's", "a#b", "My SPA Template", "spa-template thing"])
def test_derive_rejects_name(name):
    with pytest.raises(InitError, match="--name"):
        derive(name, EXAMPLE_OWNER, EXAMPLE_REPO)


@pytest.mark.parametrize("owner", ["", "bad owner", "a/b", "-lead", "a..b", "Spa-Template-Org"])
def test_derive_rejects_owner(owner):
    with pytest.raises(InitError, match="--owner"):
        derive(EXAMPLE_NAME, owner, EXAMPLE_REPO)


@pytest.mark.parametrize("repo", ["", "x/y", "_lead", "a..b", "my__app", "r" * 65, "My-SPA-Template"])
def test_derive_rejects_repo(repo):
    with pytest.raises(InitError, match="--repo"):
        derive(EXAMPLE_NAME, EXAMPLE_OWNER, repo)


def test_ask_returns_given_value_without_prompting(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert ask("given", "name") == "given"


def test_ask_prompts_when_stdin_is_a_terminal(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", FakeTerminal(EXAMPLE_NAME + "\n"))
    assert ask(None, "name") == EXAMPLE_NAME
    assert "name: " in capsys.readouterr().out


@pytest.mark.parametrize("stdin", [io.StringIO(""), FakeTerminal("")], ids=["not-a-terminal", "end-of-input"])
def test_ask_rejects_missing_value(monkeypatch, stdin):
    monkeypatch.setattr(sys, "stdin", stdin)
    with pytest.raises(InitError, match="--name"):
        ask(None, "name")
```

- [ ] **Step 5: Run the tests to see them fail**

Run: `uv run --directory initializer pytest tests/test_identifiers.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'init_project'`.

- [ ] **Step 6: Implement the constants, `InitError`, `Identifiers`, `derive` and `ask` in `initializer/init_project.py`**

`derive` applies the rules from D1-02, each failure raising `InitError` that names the flag (`--name`, `--owner` or `--repo`), the value found and the rule:

- `name`: at most 64 characters, `re.fullmatch(r"\w[\w .-]*", name)`, and no trailing space. Use `fullmatch`, never `^…$`, because `$` accepts a trailing newline (E1-12).
- `owner` and `repo`: `re.fullmatch(r"[A-Za-z0-9._-]+", value)`. This is the GitHub path-segment shape that Task 2's parser shares, kept in one module constant `SEGMENT`. The lowercase value must also fullmatch the OCI component grammar `[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*` (E1-04).
- `slug = repo.lower().replace(".", "-").replace("_", "-")`. It must fullmatch `[a-z0-9]+(-[a-z0-9]+)*` and be at most 64 characters; its error names `--repo` and shows the derived slug.
- A name, owner or repo for which `SENTINEL_TEXT.search(value.encode())` matches is rejected.
- `image = f"ghcr.io/{owner.lower()}/{repo.lower()}"`.

`ask` uses `input(f"{flag}: ")` and turns `EOFError` into the same `InitError` as a missing value.

- [ ] **Step 7: Run the tests to see them pass**

Run: `uv run --directory initializer pytest tests/test_identifiers.py -v`

Expected: all pass.

Run: `task test`

Expected: all pass.

- [ ] **Step 8: Commit**

```bash
git add .gitignore Taskfile.yml initializer/pyproject.toml initializer/uv.lock initializer/init_project.py initializer/tests/support.py initializer/tests/test_identifiers.py
```

```bash
git commit -m "feat(initializer): validate project identifiers and derive slug and image"
```

---

### Task 2: Origin parsing and mode selection

**Decisions:** D1-03 (the accepted `origin` forms, SSH host rules, normalization, the fixed template identity).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-02 | Initialization | Destination | Selection | Determine the GitHub owner and repository name from `origin`, supporting HTTPS and SSH forms. Compare the normalized identity against the fixed canonical template identity `trackness/spa-react-python`; do not infer the template identity from the current checkout’s directory name or its current remote. A match selects adjacent creation; a different GitHub repository selects in-place initialization. Stop with an actionable error if the identity cannot be determined. | [Git remote](https://git-scm.com/docs/git-remote) |

**Files:**

- Modify: `initializer/init_project.py`, `initializer/tests/support.py`
- Create: `initializer/tests/test_origin.py`

**Interfaces:**

- Consumes: `InitError` and `SEGMENT` (Task 1).
- Produces:
  - `TEMPLATE_IDENTITY = ("trackness", "spa-react-python")` and `GITHUB_SSH_HOSTS = frozenset({"github.com", "ssh.github.com"})`.
  - `parse_origin(url: str) -> tuple[str, str]`: returns the lowercased `(owner, repo)`. On failure it raises `InitError` whose message contains `redact(url)` and the three accepted forms, including the literal `https://github.com/<owner>/<repo>`.
  - `ssh_hostname(host: str) -> str`: the `hostname` that `ssh -G <host>` reports, lowercased.
  - `redact(url: str) -> str`: replaces any userinfo between `://` and `@` with `***`.
  - `support.TEMPLATE_ORIGINS` and `support.APP_ORIGINS`, each a `dict[str, str]` keyed `"https"`, `"scp"` and `"ssh"`, and `support.TEMPLATE_ORIGIN = TEMPLATE_ORIGINS["https"]`:

```python
TEMPLATE_ORIGINS = {
    "https": "https://github.com/trackness/spa-react-python.git",
    "scp": "git@github.com:trackness/spa-react-python.git",
    "ssh": "ssh://git@github.com/trackness/spa-react-python.git",
}
APP_ORIGINS = {
    "https": "https://github.com/Example-Owner/Example.App_Name.git",
    "scp": "git@github.com:Example-Owner/Example.App_Name.git",
    "ssh": "ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git",
}
```

- [ ] **Step 1: Write the failing tests** in `initializer/tests/test_origin.py`

```python
import pytest

import init_project
from init_project import InitError, parse_origin, redact, ssh_hostname

TEMPLATE = ("trackness", "spa-react-python")
APP = ("example-owner", "example.app_name")


@pytest.fixture
def aliases(monkeypatch):
    # the ssh -G resolver is substituted (design §7); gh-work stands for a ~/.ssh/config alias of github.com
    monkeypatch.setattr(init_project, "ssh_hostname", lambda host: {"gh-work": "github.com"}.get(host, host.lower()))


@pytest.mark.parametrize(("url", "identity"), [
    ("https://github.com/trackness/spa-react-python.git", TEMPLATE),
    ("https://github.com/Trackness/SPA-React-Python/", TEMPLATE),
    ("https://github.com/trackness/spa-react-python", TEMPLATE),
    ("git@github.com:trackness/spa-react-python.git", TEMPLATE),
    ("ssh://git@github.com/trackness/spa-react-python.git", TEMPLATE),
    ("github.com:Example-Owner/Example.App_Name", APP),
    ("git@ssh.github.com:Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git", APP),
    ("git@gh-work:Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@gh-work/Example-Owner/Example.App_Name.git", APP),
])
def test_parse_origin_accepts_github_forms(aliases, url, identity):
    assert parse_origin(url) == identity


@pytest.mark.parametrize("url", [
    "", "not a url", "/srv/git/r.git", "file:///srv/git/r.git",
    "https://gitlab.com/o/r.git", "git@gitlab.com:o/r.git", "ssh://git@gitlab.com/o/r.git",
    "https://github.com/onlyowner", "https://github.com/o/r/extra", "https://user@github.com/o/r.git",
    "git@-oProxyCommand=x:o/r.git",
])
def test_parse_origin_rejects_with_accepted_forms(aliases, url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert redact(url) in str(error.value)
    assert "https://github.com/<owner>/<repo>" in str(error.value)


def test_errors_never_echo_credentials(aliases):
    with pytest.raises(InitError) as error:
        parse_origin("https://x-access-token:ghs_secret@gitlab.com/o/r.git")
    assert "ghs_secret" not in str(error.value)
    assert "https://***@gitlab.com/o/r.git" in str(error.value)


def test_ssh_hostname_reads_the_resolved_configuration():
    assert ssh_hostname("Spa-Initializer-Probe.INVALID") == "spa-initializer-probe.invalid"
```

Add `TEMPLATE_ORIGINS`, `APP_ORIGINS` and `TEMPLATE_ORIGIN` to `support.py`. Tasks 3–6 use them.

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory initializer pytest tests/test_origin.py -v`

Expected: collection fails with `ImportError: cannot import name 'parse_origin'`.

- [ ] **Step 3: Implement `redact`, `ssh_hostname` and `parse_origin` in `initializer/init_project.py`**

- **The three forms (D1-03):** tried in this order, each with `re.fullmatch`:
  - HTTPS: `https://github.com/<owner>/<repo>[.git][/]`.
  - URL SSH: `ssh://[user@]<host>[:port]/<owner>/<repo>[.git][/]`.
  - scp-like: `[user@]<host>:<owner>/<repo>[.git][/]`.
- **Hosts:** a host must match `[A-Za-z0-9][A-Za-z0-9._-]*`, so a value beginning with `-` never reaches `ssh` as an option.
- **Owner and repo:** each must fullmatch `SEGMENT`. Strip `.git` and any trailing `/`, then lowercase.
- **SSH hosts:** an SSH host is GitHub when `host.lower()` is in `GITHUB_SSH_HOSTS`. Only otherwise, call the module-level `ssh_hostname(host)` and check its result, looked up by name at call time so tests can substitute it.
- **`ssh_hostname`:** runs `["ssh", "-G", host]` with `stdin=subprocess.DEVNULL` and stdout and stderr captured, because ssh writes a pseudo-terminal notice to stderr (E1-16). It returns the value of the first output line starting `hostname `. If `ssh` is missing or exits non-zero, it returns `host.lower()`.
- **Mode selection:** the caller compares `parse_origin(...)` with `TEMPLATE_IDENTITY` (Task 4). Nothing reads the directory name.

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory initializer pytest tests/test_origin.py -v`

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add initializer/init_project.py initializer/tests/support.py initializer/tests/test_origin.py
```

```bash
git commit -m "feat(initializer): parse GitHub origin forms and resolve SSH host aliases"
```

---

### Task 3: Template skeleton, licensing and the transformation

**Decisions:** D1-04 (`render`: list, re-root, substitute, assert), D1-07 (MIT licence and `THIRD-PARTY-NOTICES`), D1-10 (the five skeleton files), D0-03 (template-only material lives outside `template/`), D0-04 (sentinels and their order), D0-05 (the application root layout), D0-09 (`template/Taskfile.yml` is the application's root Taskfile that SP2 extends).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-05 | Initialization | Application files | Transformation | Use the same application-file transformation for both destinations. Substitute project identifiers and place the application’s README, AGENTS file, Taskfile and workflows at their required paths. Remove template-only maintenance and initialization material from the resulting application. Preserve licence notices. Leave changes uncommitted. Use `template/AGENTS.md.tmpl` as the source for the application’s root `AGENTS.md`, removing the `.tmpl` suffix. |  |
| LI-01 | Licensing | MIT |  | License the template under MIT, copyright holder `trackness`. Include its copyright and permission notice in each initialized application’s `THIRD-PARTY-NOTICES`, and copy that file into the production image. The consuming project chooses the licence for its own work. | [MIT](https://opensource.org/license/mit) |

**Files:**

- Create: `LICENSE`, `template/README.md`, `template/AGENTS.md.tmpl`, `template/Taskfile.yml`, `template/THIRD-PARTY-NOTICES`, `template/.gitignore`, `initializer/tests/conftest.py`, `initializer/tests/test_render.py`
- Modify: `initializer/init_project.py`, `initializer/tests/support.py`

**Interfaces:**

- Consumes: `Identifiers`, `derive`, `InitError`, the sentinel constants and `SENTINEL_TEXT` (Task 1); `TEMPLATE_ORIGIN` (Task 2).
- Produces:
  - `init_project.git(cwd: Path, *args: str) -> str`: runs `git --no-optional-locks <args>` in `cwd` and returns stdout as text. On a non-zero exit it raises `InitError` naming the command and git's stderr. `--no-optional-locks` is a global option (E1-15) and keeps read-only calls from rewriting the index (E1-08).
  - `init_project.render(root: Path, ids: Identifiers) -> dict[str, tuple[bytes, int]]`: a pure, in-memory function. It maps each application-relative POSIX path to its bytes and a mode of `0o755` (any execute bit set in the source) or `0o644`.
  - `support.REPO_ROOT = Path(__file__).resolve().parents[2]`: the checkout under test.
  - `support.copy_checkout(dest: Path, origin: str, extra: Mapping[str, tuple[bytes, int]] | None = None) -> Path`: the engine of the checkout-copy fixture that PJ-06 and `task verify` share.
  - `support.tree_digest(root: Path) -> dict[str, str]`: maps every directory, file and symlink under `root`, including `.git`, to `"dir"`, `"link:<target>"` or `"<sha256 hex> <mode octal>"`.
  - `support.file_map(root: Path) -> dict[str, tuple[bytes, int]]`: every regular file outside `.git/`, in `render()`'s shape.
  - `support.PJ06_FILES: dict[str, tuple[bytes, int]]`: test-only files that cover workflow placement, binary bytes and the executable bit (D1-10). Values exactly:

```python
PJ06_FILES = {
    "template/.github/workflows/pj06-fixture.yml": (b"name: SPA Template App\nenv:\n  IMAGE: ghcr.io/spa-template-owner/spa-template-app\n  SLUG: spa-template-app\n", 0o644),
    "template/scripts/hello.sh": (b"#!/bin/sh\necho spa-template-app\n", 0o755),
    "template/assets/logo.bin": (b"\x89PNG\r\n\x1a\n\x00\xff\xfe\xfd", 0o644),
}
```

- Produces (continued):
  - The `isolated_git` fixture (autouse, in `conftest.py`) sets `GIT_CONFIG_GLOBAL` to an empty file under `tmp_path_factory` and `GIT_CONFIG_NOSYSTEM=1`, and deletes `GIT_CONFIG_COUNT` and `GIT_CONFIG_PARAMETERS` (design §7, E1-15).
  - The `make_checkout` fixture (in `conftest.py`) returns `make_checkout(origin: str, *, dirname: str = "spa-react-python", extra: Mapping[str, tuple[bytes, int]] | None = None) -> Path`. Each call copies into a fresh `tmp_path / f"parent-{n}" / dirname`, so one checkout's adjacent destination `<parent>/<slug>` never meets another's.
  - The skeleton files, with the content below. Later sub-projects fill them in. `THIRD-PARTY-NOTICES` grows by appending a blank line, a heading line naming the source, and that source's notice.

- [ ] **Step 1: Write the licence and the skeleton**

`LICENSE` is the SPDX MIT text (E1-18) with the copyright line from D1-07:

```text
MIT License

Copyright (c) 2026 trackness

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE
USE OR OTHER DEALINGS IN THE SOFTWARE.
```

`template/THIRD-PARTY-NOTICES` opens with a heading that names its source, then a blank line, then the exact contents of `LICENSE`:

```text
spa-react-python template
Source: https://github.com/trackness/spa-react-python

MIT License
…the rest of LICENSE, byte for byte…
```

`template/README.md`:

```markdown
# SPA Template App

This application was created from the [spa-react-python](https://github.com/trackness/spa-react-python) template.

## Licence

Choose the licence for your own work and add it as `LICENSE`. `THIRD-PARTY-NOTICES` carries the notices for source this application includes from others, starting with the template's MIT notice; keep it with the application.
```

`template/AGENTS.md.tmpl`:

```markdown
# SPA Template App: agent instructions

Run `task --list` in the repository root to see this application's tasks.
```

`template/Taskfile.yml` contains `version: '3'`, a blank line, and `tasks: {}`. This is a valid Taskfile with no tasks, and SP2 adds `setup` and `check` (E1-13). `template/.gitignore` contains the single line `__pycache__/`.

- [ ] **Step 2: Write the fixtures and the failing tests**

Add `REPO_ROOT`, `PJ06_FILES`, `copy_checkout`, `tree_digest` and `file_map` to `support.py`. `copy_checkout` does this:

1. Lists `REPO_ROOT` with `git ls-files -z --cached --others --exclude-standard`. This is the same rule as D1-04 applied to the whole checkout (E1-02).
2. Copies each listed path that exists with `shutil.copy2(..., follow_symlinks=False)`.
3. Writes `extra`, with bytes and then `chmod`.
4. In `dest`, runs `git init --initial-branch=main`, sets local `user.name` and `user.email`, runs `git remote add origin <origin>` and `git add -A`, and commits with the message `chore: copy template checkout`.

Create `conftest.py` with `isolated_git` and `make_checkout`. Then write `initializer/tests/test_render.py`:

```python
import pytest

from init_project import InitError, derive, render
from support import EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, PJ06_FILES, REPO_ROOT, TEMPLATE_ORIGIN

IDS = derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO)


def test_render_reroots_template_and_renames_agents(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN), IDS)
    assert {"README.md", "AGENTS.md", "Taskfile.yml", "THIRD-PARTY-NOTICES", ".gitignore"} <= files.keys()
    assert not any(p.startswith(("template/", "initializer/", "docs/")) or p.endswith(".tmpl") for p in files)
    assert files["README.md"][0].startswith("# Example Café App\n".encode())


def test_render_substitutes_image_before_name_and_slug(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES), IDS)
    expected = "name: Example Café App\nenv:\n  IMAGE: ghcr.io/example-owner/example.app_name\n  SLUG: example-app-name\n"
    assert files[".github/workflows/pj06-fixture.yml"] == (expected.encode(), 0o644)


def test_render_copies_binary_bytes_and_keeps_executable_bit(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES), IDS)
    assert files["assets/logo.bin"] == PJ06_FILES["template/assets/logo.bin"]
    assert files["scripts/hello.sh"] == (b"#!/bin/sh\necho example-app-name\n", 0o755)


def test_render_reads_the_working_tree(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN, extra=PJ06_FILES)
    (checkout / "template/untracked.txt").write_text("SPA Template App\n", encoding="utf-8")
    (checkout / "template/__pycache__").mkdir()
    (checkout / "template/__pycache__/x.pyc").write_bytes(b"\0")
    (checkout / "template/assets/logo.bin").unlink()
    files = render(checkout, IDS)
    assert files["untracked.txt"] == ("Example Café App\n".encode(), 0o644)
    assert "__pycache__/x.pyc" not in files and "assets/logo.bin" not in files


@pytest.mark.parametrize(("path", "content", "message"), [
    ("template/stray.txt", b"spa template app\n", "stray.txt"),
    ("template/AGENTS.md", b"duplicate\n", "AGENTS.md"),
], ids=["sentinel-survives", "two-sources-one-path"])
def test_render_rejects(make_checkout, path, content, message):
    with pytest.raises(InitError, match=message):
        render(make_checkout(TEMPLATE_ORIGIN, extra={path: (content, 0o644)}), IDS)


def test_notices_carry_the_template_licence(make_checkout):
    files = render(make_checkout(TEMPLATE_ORIGIN), IDS)
    notices = files["THIRD-PARTY-NOTICES"][0].decode()
    assert "https://github.com/trackness/spa-react-python" in notices.split("\n\n", 1)[0]
    assert (REPO_ROOT / "LICENSE").read_text(encoding="utf-8") in notices
    assert "LICENSE" not in files
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `uv run --directory initializer pytest tests/test_render.py -v`

Expected: collection fails with an `ImportError` naming `git` or `render`, neither of which exists yet.

- [ ] **Step 4: Implement `git` and `render` in `initializer/init_project.py`**

`render` follows D1-04 exactly:

1. **List** with `git ls-files -z --cached --others --exclude-standard -- template/`, deduplicated. Skip paths that are not files in the working tree.
2. **Re-root:** apply `removeprefix("template/")`, and map `AGENTS.md.tmpl` to `AGENTS.md`.
3. **Substitute:** if the bytes decode as UTF-8, apply `.replace` with `IMAGE_SENTINEL`, then `NAME_SENTINEL`, then `SLUG_SENTINEL`, and re-encode. Otherwise keep the bytes. Line endings and a byte-order mark survive because the file is never opened in text mode.
4. **Assert:** raise `InitError` naming the path if two sources map to one output path, or if `SENTINEL_TEXT` matches any output's bytes, binary files included. Also raise `InitError` containing `already initialized` when `AGENTS.md` is absent from the result, which means `template/` has no sources.

- [ ] **Step 5: Run the tests to see them pass**

Run: `uv run --directory initializer pytest tests/test_render.py -v`

Expected: all pass.

Run: `task test`

Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add LICENSE template/README.md template/AGENTS.md.tmpl template/Taskfile.yml template/THIRD-PARTY-NOTICES template/.gitignore initializer/init_project.py initializer/tests/support.py initializer/tests/conftest.py initializer/tests/test_render.py
```

```bash
git commit -m "feat(initializer): render template/ with sentinel substitution and MIT notices"
```

---

### Task 4: Adjacent creation and the `task init` entry point

**Decisions:** D1-05 (adjacent destination, `git init --initial-branch=main`, cleanup on failure), D1-02 (required inputs per mode, prompting, validation before any change), D1-01 (the `init` task's command), D1-08 (steps 1 and 2 of `verify`, as the `initialized_app` fixture), D0-03 (only `template/` reaches the output), D0-04 (maximum-length, non-ASCII identifiers).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-01 | Initialization | Script and task | Entry point | Provide one Python initialization script, invoked by `task init` from the checkout root. Use the checked-out source. Collect only project identifiers required by the application, derive repeated values consistently and validate inputs before changing files. | [Task](https://taskfile.dev/docs/guide/) |
| PJ-03 | Initialization | Destination | Template checkout | Create `<checkout-parent>/<project-slug>`, rejecting an existing destination. Leave the template checkout unchanged. Initialise a fresh Git repository in the destination with `main` as its initial branch (`git init --initial-branch=main`). | [Git init](https://git-scm.com/docs/git-init) |
| PJ-06 | Verification | Initializer | Behaviour | Test both initialization paths with identical project inputs. Use `trackness/spa-react-python` as the template origin and a different GitHub repository as the application origin; cover HTTPS and SSH remote forms. Verify equivalent application files, correct destinations, the required Git behaviour and absence of template-only material. Verify rejection of invalid inputs, an existing adjacent destination, a dirty in-place checkout and repeated initialization before changing existing files. | [pytest temporary directories](https://docs.pytest.org/en/stable/how-to/tmp_path.html) |

**Files:**

- Modify: `initializer/init_project.py`, `Taskfile.yml`, `initializer/tests/support.py`, `initializer/tests/conftest.py`
- Create: `initializer/tests/test_adjacent.py`

**Interfaces:**

- Consumes: `derive`, `ask` (Task 1); `parse_origin`, `TEMPLATE_IDENTITY` (Task 2); `git`, `render`; the fixtures `make_checkout` and `isolated_git`; and `tree_digest`, `file_map`, `PJ06_FILES`, `TEMPLATE_ORIGIN` (Task 3).
- Produces:
  - `read_origin(root: Path) -> str`: the output of `git remote get-url origin`. When it fails (no `origin`, exit status 2 with `error: No such remote 'origin'`, E1-15, or no repository), it raises `InitError` whose message contains `origin`, git's error and the accepted forms.
  - `write_file(path: Path, data: bytes, mode: int) -> None`: the only function that writes an application file. It creates parent directories, writes the bytes and applies `chmod`. Tests replace it to force failures.
  - `write_adjacent(dest: Path, files: Mapping[str, tuple[bytes, int]]) -> None`.
  - `main(argv: Sequence[str] | None = None, *, root: Path | None = None) -> int`: returns 0 on success. Any `InitError` or `OSError` prints `error: <message>` to stderr and returns 1. `root` defaults to `Path.cwd()`, which is the checkout root because Task runs commands in the Taskfile's directory (E1-13). The file ends with `if __name__ == "__main__": sys.exit(main())`.
  - The root Taskfile task `init`: `task init -- --name <name> [--owner <owner> --repo <repo>]`.
  - `support.VERIFY_NAME = "Ærøskøbing Café " + "漢字" * 24`: 64 characters, with accented Latin and East Asian wide letters (E1-12). `support.VERIFY_OWNER = "Verify-Owner"`, `support.VERIFY_REPO = "Verify.Max_Length-Repository-" + "x" * 35` and `support.VERIFY_SLUG = "verify-max-length-repository-" + "x" * 35`, which is 64 characters.
  - The `fail_write` fixture returns `fail_write(failure: BaseException) -> None`. It patches `init_project.write_file` so that its second call raises `failure`; every other call writes normally.
  - The `initialized_app` fixture performs D1-08 steps 1 and 2 and returns the application's `Path`. It calls `make_checkout(TEMPLATE_ORIGIN)`, runs `subprocess.run(["task", "init", "--", "--name", VERIFY_NAME, "--owner", VERIFY_OWNER, "--repo", VERIFY_REPO], cwd=checkout, check=True)`, and returns `checkout.parent / VERIFY_SLUG`.

- [ ] **Step 1: Add the `init` task to `Taskfile.yml`**

```yaml
  init:
    desc: 'Create an application from template/ (task init -- --name NAME [--owner OWNER --repo REPO])'
    interactive: true
    cmds:
      - uv run --no-project --python 3.15 initializer/init_project.py {{.CLI_ARGS}}
```

The command is D1-01's verbatim, and it creates no `initializer/.venv` (E1-09). `{{.CLI_ARGS}}` reaches the script shell-quoted, so multi-word and non-ASCII names arrive intact. `interactive: true` follows Task's documented pattern for commands that need the terminal, and the script sees a terminal on stdin through it (E1-13). In-place mode deletes `initializer/init_project.py` while it runs, which is safe (E1-17).

- [ ] **Step 2: Write the fixtures and the failing tests**

Add the `VERIFY_*` constants to `support.py`, and `fail_write` and `initialized_app` to `conftest.py`. Then write `initializer/tests/test_adjacent.py`:

```python
import io
import sys

import pytest

from init_project import derive, git, main, render
from support import (EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, PJ06_FILES, TEMPLATE_ORIGIN,
                     VERIFY_NAME, VERIFY_SLUG, file_map, tree_digest)

ARGS = ["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO]


def test_adjacent_creates_unborn_main_repository_next_to_checkout(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone", extra=PJ06_FILES)
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    before = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert tree_digest(checkout) == before
    assert file_map(dest) == expected
    assert git(dest, "symbolic-ref", "HEAD").strip() == "refs/heads/main"
    assert git(dest, "rev-list", "--all") == ""
    assert git(dest, "remote") == ""


@pytest.mark.parametrize(("setup", "args", "message"), [
    (lambda c: (c.parent / EXAMPLE_SLUG).mkdir(), ARGS, EXAMPLE_SLUG),
    (lambda c: (c.parent / EXAMPLE_SLUG).write_text(""), ARGS, EXAMPLE_SLUG),
    (lambda c: (c.parent / EXAMPLE_SLUG).symlink_to("missing"), ARGS, EXAMPLE_SLUG),
    (None, ["--name", "a<b", "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO], "--name"),
    (None, ["--name", EXAMPLE_NAME, "--owner", "bad owner", "--repo", EXAMPLE_REPO], "--owner"),
    (None, ["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER, "--repo", "a..b"], "--repo"),
    (None, ["--name", EXAMPLE_NAME, "--repo", EXAMPLE_REPO], "--owner"),
    (lambda c: git(c, "remote", "remove", "origin"), ARGS, "origin"),
    (lambda c: git(c, "remote", "set-url", "origin", "not a url"), ARGS, "not a url"),
    (lambda c: git(c, "remote", "set-url", "origin", "https://gitlab.com/trackness/spa-react-python.git"), ARGS, "gitlab.com"),
], ids=["destination-dir", "destination-file", "destination-broken-link", "invalid-name", "invalid-owner",
        "invalid-repo", "missing-owner", "missing-origin", "unparseable-origin", "non-github-origin"])
def test_adjacent_rejections_change_nothing(make_checkout, monkeypatch, capsys, setup, args, message):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    checkout = make_checkout(TEMPLATE_ORIGIN)
    if setup:
        setup(checkout)
    before = tree_digest(checkout.parent)
    assert main(args, root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout.parent) == before


def test_repeated_adjacent_initialization_is_rejected(make_checkout):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    assert main(ARGS, root=checkout) == 0
    before = tree_digest(checkout.parent)
    assert main(ARGS, root=checkout) == 1
    assert tree_digest(checkout.parent) == before


def test_adjacent_write_error_removes_destination(make_checkout, fail_write, capsys):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    before = tree_digest(checkout.parent)
    fail_write(OSError("disk full"))
    assert main(ARGS, root=checkout) == 1
    assert "disk full" in capsys.readouterr().err
    assert tree_digest(checkout.parent) == before


def test_adjacent_interrupt_removes_destination(make_checkout, fail_write):
    checkout = make_checkout(TEMPLATE_ORIGIN)
    before = tree_digest(checkout.parent)
    fail_write(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        main(ARGS, root=checkout)
    assert tree_digest(checkout.parent) == before


def test_task_init_creates_application_with_maximum_length_identifiers(initialized_app):
    assert initialized_app.name == VERIFY_SLUG
    assert len(VERIFY_SLUG) == len(VERIFY_NAME) == 64
    assert (initialized_app / "README.md").read_text(encoding="utf-8").startswith(f"# {VERIFY_NAME}\n")
    assert git(initialized_app, "symbolic-ref", "HEAD").strip() == "refs/heads/main"
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `uv run --directory initializer pytest tests/test_adjacent.py -v`

Expected: collection fails with `ImportError: cannot import name 'main'`.

- [ ] **Step 4: Implement `read_origin`, `write_file`, `write_adjacent` and `main` in `initializer/init_project.py`**

`main` validates everything before any change, in this order:

1. Parse `--name`, `--owner` and `--repo` with `argparse`.
2. `owner, repo = parse_origin(read_origin(root))`.
3. **Template identity** (`(owner, repo) == TEMPLATE_IDENTITY`, adjacent mode):
   - `ids = derive(ask(args.name, "name"), ask(args.owner, "owner"), ask(args.repo, "repo"))`.
   - `dest = root.parent / ids.slug`. Reject with an `InitError` naming `dest` if `os.path.lexists(dest)` is true; this includes a broken symlink (E1-12).
   - `files = render(root, ids)`, then `write_adjacent(dest, files)`.
   - Print `dest` and the next steps: `cd` into it, add a remote, commit.
4. **Any other identity:** in-place mode, which Task 5 adds. Until then, raise `InitError`.

`write_adjacent` runs `dest.mkdir()` without `exist_ok`, then `git(dest, "init", "--initial-branch=main")`, then `write_file` for each entry. On any `BaseException` after the `mkdir`, it removes `dest` with `shutil.rmtree` and re-raises. It never writes inside `root`, and makes no commit and adds no remote.

- [ ] **Step 5: Run the tests to see them pass**

Run: `uv run --directory initializer pytest tests/test_adjacent.py -v`

Expected: all pass. `test_task_init_creates_application_with_maximum_length_identifiers` runs the real `task init` through Task and uv.

Run: `task test`

Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add Taskfile.yml initializer/init_project.py initializer/tests/support.py initializer/tests/conftest.py initializer/tests/test_adjacent.py
```

```bash
git commit -m "feat(initializer): create the application next to a template checkout via task init"
```

---

### Task 5: In-place initialization and the equivalence of both paths

**Decisions:** D1-06 (in-place preconditions, changes, repeat rejection, rollback), D1-04 (one transformation, two writers), D1-02 (in place, owner and repo come from `origin`, and a differing flag is rejected), D0-03 (template-only material removed).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-04 | Initialization | Destination | Application checkout | Initialise in place without changing `.git`. Require a clean working tree before making changes. | [Git status](https://git-scm.com/docs/git-status) |
| PJ-05 | Initialization | Application files | Transformation | Use the same application-file transformation for both destinations. Substitute project identifiers and place the application’s README, AGENTS file, Taskfile and workflows at their required paths. Remove template-only maintenance and initialization material from the resulting application. Preserve licence notices. Leave changes uncommitted. Use `template/AGENTS.md.tmpl` as the source for the application’s root `AGENTS.md`, removing the `.tmpl` suffix. |  |
| PJ-06 | Verification | Initializer | Behaviour | Test both initialization paths with identical project inputs. Use `trackness/spa-react-python` as the template origin and a different GitHub repository as the application origin; cover HTTPS and SSH remote forms. Verify equivalent application files, correct destinations, the required Git behaviour and absence of template-only material. Verify rejection of invalid inputs, an existing adjacent destination, a dirty in-place checkout and repeated initialization before changing existing files. | [pytest temporary directories](https://docs.pytest.org/en/stable/how-to/tmp_path.html) |

**Files:**

- Modify: `initializer/init_project.py`
- Create: `initializer/tests/test_in_place.py`

**Interfaces:**

- Consumes: everything from Tasks 1–4, and `support.APP_ORIGINS` and `TEMPLATE_ORIGINS` (Task 2).
- Produces:
  - `check_in_place(root: Path) -> None`. It raises `InitError` containing `already initialized` when `root / "template"` is not a directory. It also raises `InitError` listing the offending lines when `git status --porcelain --untracked-files=normal` prints anything; git runs with `--no-optional-locks`, which the `git` helper always passes (E1-01, E1-08).
  - `ROLLBACK_COMMANDS = (("restore", "--source=HEAD", "--staged", "--worktree", "--", "."), ("clean", "-fd"))`.
  - `write_in_place(root: Path, files: Mapping[str, tuple[bytes, int]]) -> None`.

- [ ] **Step 1: Write the failing tests** in `initializer/tests/test_in_place.py`

```python
import io
import sys

import pytest

import init_project
from init_project import SENTINEL_TEXT, InitError, derive, git, main, render
from support import (APP_ORIGINS, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, PJ06_FILES,
                     TEMPLATE_ORIGINS, file_map, tree_digest)

ARGS = ["--name", EXAMPLE_NAME]


def test_in_place_initializes_without_changing_git(make_checkout):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)  # named spa-react-python: the name is not the identity
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    git_before = tree_digest(checkout / ".git")
    assert main(ARGS, root=checkout) == 0
    assert tree_digest(checkout / ".git") == git_before
    assert file_map(checkout) == expected
    assert not (checkout / "template").exists() and not (checkout / "initializer").exists()
    assert git(checkout, "rev-list", "--count", "HEAD").strip() == "1"
    assert git(checkout, "status", "--porcelain") != ""


@pytest.mark.parametrize("form", ["https", "scp", "ssh"])
def test_both_paths_write_identical_application_files(make_checkout, form):
    template = make_checkout(TEMPLATE_ORIGINS[form], dirname="template-clone", extra=PJ06_FILES)
    application = make_checkout(APP_ORIGINS[form], extra=PJ06_FILES)
    assert main([*ARGS, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO], root=template) == 0
    assert main(ARGS, root=application) == 0
    adjacent = file_map(template.parent / EXAMPLE_SLUG)
    assert adjacent == file_map(application)
    assert {"AGENTS.md", "Taskfile.yml", ".github/workflows/pj06-fixture.yml"} <= adjacent.keys()
    assert not any(p.startswith(("template/", "initializer/", "docs/")) or p.endswith(".tmpl") or p == "LICENSE" for p in adjacent)
    assert not any(SENTINEL_TEXT.search(data) for data, _ in adjacent.values())


def modify_tracked(c): (c / "Taskfile.yml").write_text("edited\n")
def add_untracked(c): (c / "notes.txt").write_text("draft\n")
def hide_untracked(c): git(c, "config", "status.showUntrackedFiles", "no"); add_untracked(c)
def ignored_at_application_path(c):
    (c / ".git/info/exclude").write_text("THIRD-PARTY-NOTICES\n")
    (c / "THIRD-PARTY-NOTICES").write_text("local\n")


@pytest.mark.parametrize(("setup", "args", "message"), [
    (modify_tracked, ARGS, "Taskfile.yml"),
    (add_untracked, ARGS, "notes.txt"),
    (hide_untracked, ARGS, "notes.txt"),
    (ignored_at_application_path, ARGS, "THIRD-PARTY-NOTICES"),
    (None, [*ARGS, "--owner", "someone-else"], "--owner"),
    (None, [*ARGS, "--repo", "other-repo"], "--repo"),
    (None, ["--name", "a<b"], "--name"),
    (None, [], "--name"),
], ids=["modified-tracked", "untracked", "untracked-hidden-by-config", "ignored-at-application-path",
        "owner-differs", "repo-differs", "invalid-name", "missing-name"])
def test_in_place_rejections_change_nothing(make_checkout, monkeypatch, capsys, setup, args, message):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    checkout = make_checkout(APP_ORIGINS["https"])
    if setup:
        setup(checkout)
    before = tree_digest(checkout)
    assert main(args, root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout) == before


def test_repeated_in_place_initialization_is_rejected(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    assert main(ARGS, root=checkout) == 0
    dirty = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    assert tree_digest(checkout) == dirty
    git(checkout, "add", "-A")
    git(checkout, "commit", "-m", "feat: initialize application")
    committed = tree_digest(checkout)
    assert main(ARGS, root=checkout) == 1
    assert "already initialized" in capsys.readouterr().err
    assert tree_digest(checkout) == committed


def test_in_place_keeps_ignored_files(make_checkout):
    checkout = make_checkout(APP_ORIGINS["https"])
    cache = checkout / "initializer/__pycache__/init_project.pyc"
    cache.parent.mkdir()
    cache.write_bytes(b"cached")
    assert main(ARGS, root=checkout) == 0
    assert cache.read_bytes() == b"cached"


def assert_restored(checkout, before, stage):
    after = tree_digest(checkout)
    # git restore refreshes the index's stat cache (E1-14); its entries are compared through ls-files --stage
    assert {k: v for k, v in after.items() if k != ".git/index"} == {k: v for k, v in before.items() if k != ".git/index"}
    assert git(checkout, "ls-files", "--stage") == stage
    assert git(checkout, "status", "--porcelain") == ""


def test_in_place_write_error_rolls_back(make_checkout, fail_write, capsys):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(OSError("disk full"))
    assert main(ARGS, root=checkout) == 1
    assert "disk full" in capsys.readouterr().err
    assert_restored(checkout, before, stage)


def test_in_place_interrupt_rolls_back(make_checkout, fail_write):
    checkout = make_checkout(APP_ORIGINS["https"], extra=PJ06_FILES)
    before, stage = tree_digest(checkout), git(checkout, "ls-files", "--stage")
    fail_write(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        main(ARGS, root=checkout)
    assert_restored(checkout, before, stage)


def test_failed_rollback_prints_recovery_commands(make_checkout, fail_write, monkeypatch, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])
    fail_write(OSError("disk full"))
    real_git = init_project.git

    def git_failing_restore(cwd, *args):
        if args[:1] == ("restore",):
            raise InitError("restore failed")
        return real_git(cwd, *args)

    monkeypatch.setattr(init_project, "git", git_failing_restore)
    assert main(ARGS, root=checkout) == 1
    err = capsys.readouterr().err
    assert "git restore --source=HEAD --staged --worktree -- ." in err and "git clean -fd" in err
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `uv run --directory initializer pytest tests/test_in_place.py -v`

Expected: FAIL. Collection succeeds, but `main` still rejects every non-template origin with Task 4's interim error. `test_in_place_initializes_without_changing_git`, the equivalence tests and the rollback tests therefore fail on `== 0` or on their restored-state assertions, and most rejection cases fail on their message.

- [ ] **Step 3: Implement the in-place branch of `main`, `check_in_place` and `write_in_place`**

The in-place branch of `main`, every step before any change:

1. If `--owner` or `--repo` is given and its lowercase differs from `origin`'s, raise `InitError` naming the flag and the value from `origin`.
2. `ids = derive(ask(args.name, "name"), owner, repo)`.
3. `check_in_place(root)`.
4. `files = render(root, ids)`.
5. `write_in_place(root, files)`.
6. Print a summary telling the user to review `git status` and commit.

`write_in_place` follows D1-06:

1. **Validate, writing nothing:** `tracked = set(git(root, "ls-files", "-z").split("\0")) - {""}`. If any rendered path is not in `tracked` and `os.path.lexists(root / path)`, raise `InitError` naming it: an ignored local file sits where the application needs a file.
2. **Change, inside `try`:**
   - Unlink every tracked path that is not a rendered path.
   - Write every rendered path with `write_file`.
   - Remove directories that are left empty, deepest first, among the parents of the unlinked paths, never `root` itself.
   - It never touches `.git` or ignored files, and makes no commit.
3. **`except BaseException`:** run each of `ROLLBACK_COMMANDS` with `git` in `root`. A rollback runs only here, when the write phase fails after every validation has passed: a file error (disk full, permission denied, read-only filesystem), Ctrl-C, or an unexpected exception. Restoring files may refresh the index's cached stat data, with its entries unchanged (E1-14); nothing else in `.git` changes.
   - If one raises, print `Restore the checkout with:` followed by each command as `git …` to stderr.
   - Otherwise print that the checkout was restored.
   - Either way, re-raise. `main` turns `OSError` into exit status 1, and `KeyboardInterrupt` propagates.

- [ ] **Step 4: Run the tests to see them pass**

Run: `uv run --directory initializer pytest tests/test_in_place.py -v`

Expected: all pass.

Run: `task test`

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add initializer/init_project.py initializer/tests/test_in_place.py
```

```bash
git commit -m "feat(initializer): initialize an application checkout in place with rollback"
```

---

### Task 6: The `verify` task and task discovery

**Decisions:** D1-08 (the `test` and `verify` template tasks; `verify` shares the checkout-copy fixture, is selected by a marker and deselected from `task test`), D0-09 (the template's root Taskfile is separate from the application's, and every public task has a `desc`), D0-11 (`task verify` is every later sub-project's acceptance gate, and step 3 is completed by SP2), D0-04 (maximum-length, non-ASCII identifiers in `verify`).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| PJ-06 | Verification | Initializer | Behaviour | Test both initialization paths with identical project inputs. Use `trackness/spa-react-python` as the template origin and a different GitHub repository as the application origin; cover HTTPS and SSH remote forms. Verify equivalent application files, correct destinations, the required Git behaviour and absence of template-only material. Verify rejection of invalid inputs, an existing adjacent destination, a dirty in-place checkout and repeated initialization before changing existing files. | [pytest temporary directories](https://docs.pytest.org/en/stable/how-to/tmp_path.html) |
| RI-02 | Repository instructions | Template | AGENTS.md | Identify this repository’s Taskfile as the entry point for maintenance and verification commands, discoverable through `task --list`. Explain that scaffold changes must be verified against initialized application output, not only against initializer tests. | [Task](https://taskfile.dev/docs/guide/) |

**Files:**

- Modify: `Taskfile.yml`
- Create: `initializer/tests/test_taskfile.py`, `initializer/tests/test_verify.py`

**Interfaces:**

- Consumes: the `initialized_app` fixture (Task 4), `REPO_ROOT` (Task 3), and the `verify` marker (Task 1).
- Produces:
  - **`task verify`:** runs `uv run pytest -m verify -s` in `initializer/`. `-s` streams the application's own task output live. The materialized application stays under pytest's base temporary directory, whose last three runs are retained (E1-19), at the path the test prints.
  - **`test_verify.py::test_initialized_application_passes_its_checks`:** marked `verify`; it runs `task setup` and then `task check` in the application. In SP1 it fails at `task setup`, because the skeleton has no tasks yet. SP2's first task makes it pass by adding `setup` and `check` to `template/Taskfile.yml`.
  - **Rule for later template checks that materialize an application** (SP4's `verify:image`): use the `initialized_app` fixture, register a marker of their own in `[tool.pytest] markers`, and append `and not <marker>` to `task test`'s `-m` expression, so `task test` never materializes an application. Strict mode rejects an unregistered marker in `-m` (E1-11).

- [ ] **Step 1: Write the failing discovery test** in `initializer/tests/test_taskfile.py`

```python
import re
import subprocess

from support import REPO_ROOT


def test_task_list_describes_every_template_task():
    listing = subprocess.run(["task", "--list"], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    assert {"init", "test", "verify"} <= set(re.findall(r"^\* (\S+?):\s+\S", listing, re.MULTILINE))
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run --directory initializer pytest tests/test_taskfile.py -v`

Expected: FAIL, because `verify` is missing from the set.

- [ ] **Step 3: Add the `verify` task to `Taskfile.yml`**

```yaml
  verify:
    desc: Initialize an application in a temporary directory and run its own setup and check tasks
    dir: initializer
    cmds:
      - uv run pytest -m verify -s
```

- [ ] **Step 4: Run the discovery test to see it pass**

Run: `uv run --directory initializer pytest tests/test_taskfile.py -v`

Expected: PASS.

- [ ] **Step 5: Write the acceptance test** in `initializer/tests/test_verify.py`

```python
import subprocess

import pytest


@pytest.mark.verify
def test_initialized_application_passes_its_checks(initialized_app):
    print(f"\nInitialized application: {initialized_app}")
    subprocess.run(["task", "setup"], cwd=initialized_app, check=True)
    subprocess.run(["task", "check"], cwd=initialized_app, check=True)
```

- [ ] **Step 6: Run `task verify` and record SP1's expected outcome**

Run: `task verify`

Expected in SP1:

- The output shows `Initialized application: <tmp>/parent-0/verify-max-length-repository-xxx…`, then `task: Task "setup" does not exist`.
- pytest reports `1 failed` with `CalledProcessError … returned non-zero exit status 200`, reported as FAILED in the test call rather than ERROR in setup.

That distinction proves D1-08 steps 1 and 2 passed inside `initialized_app`, and that step 3 is the only part outstanding (E1-13). Copy this output into the handoff (Task 8).

- [ ] **Step 7: Confirm `task test` deselects it**

Run: `task test`

Expected: all pass, with `1 deselected` in the summary line.

- [ ] **Step 8: Commit**

```bash
git add Taskfile.yml initializer/tests/test_taskfile.py initializer/tests/test_verify.py
```

```bash
git commit -m "feat(initializer): add task verify to check initialized application output"
```

---

### Task 7: Template README and AGENTS.md

**Decisions:** D1-09 (what each file covers), D1-01 (the initialization prerequisites), D1-02 (the identifiers and what each derives), D0-04 (sentinels in application files).

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| RI-01 | Repository instructions | Template | README | Explain what the template provides, initialization prerequisites, both `task init` creation paths and the identifiers initialization requests. |  |
| RI-02 | Repository instructions | Template | AGENTS.md | Identify this repository’s Taskfile as the entry point for maintenance and verification commands, discoverable through `task --list`. Explain that scaffold changes must be verified against initialized application output, not only against initializer tests. | [Task](https://taskfile.dev/docs/guide/) |

**Files:**

- Create: `README.md`, `AGENTS.md` (both template-only; never hard-wrapped)

**Interfaces:**

- Consumes: the task names and the CLI from Tasks 4 and 6; the identifier rules from Task 1.
- Produces: the two documents that later sub-projects extend. SP8 adds the template's required checks to `README.md`.

- [ ] **Step 1: Write `README.md`** covering, in this order (D1-09):
  1. **What the template provides:** a React SPA and FastAPI application served from one container image. Summarize its features by area as the sub-project plans define them: backend, frontend, production image and Compose deployment, observability, OpenID Connect login, scheduled jobs, and CI, release and dependency automation.
  2. **Prerequisites:** git, Task and uv. Python needs no separate install, because uv downloads CPython 3.15 when it is missing (E1-07).
  3. **Path 1, from a clone of the template.** Give each command on its own line:
     - `git clone https://github.com/trackness/spa-react-python.git`
     - `cd spa-react-python`
     - `task init -- --name "My App" --owner my-org --repo my-app`
     - The application then appears in `../my-app`, as a new repository on `main` with no commits and no remote. Continue with `cd ../my-app`, then `git remote add origin <url>`, then `git add -A`, then `git commit -m "feat: initial application"`.
  4. **Path 2, from a repository created on GitHub.** Choose **Use this template**; the new repository starts from a single commit of the template's default branch (E1-06). Clone it, run `task init -- --name "My App"` in it, review `git status`, and commit. Owner and repository come from its `origin`. The working tree must be clean, ignored files are never touched, and a failed run is rolled back. `.git` is never changed, except that rolling back a failed run may refresh the index's cached stat data, with its entries unchanged.
  5. **Identifiers:**
     - `--name`, the display name: 1–64 letters, digits, spaces, `.`, `-` or `_`, starting with a letter, digit or `_` and not ending with a space.
     - `--owner` and `--repo`: the GitHub owner and repository, required only from a template clone.
     - What they derive: the slug (the repository name lowercased, with `.` and `_` turned into `-`, at most 64 characters), which names the directory, the Python and npm projects, and the default telemetry service name; and the image `ghcr.io/<owner>/<repo>`, lowercased.
     - Running `task init` without arguments in a terminal prompts for anything missing.
  6. **Maintainer note:** the repository's **Template repository** setting must be enabled, which needs admin permission (E1-06).
  7. **Licence:** MIT (`LICENSE`). Each application carries the notice in `THIRD-PARTY-NOTICES` and chooses its own licence.

- [ ] **Step 2: Write `AGENTS.md`** stating (D1-09):
  - The root `Taskfile.yml` is the entry point for maintenance and verification. `task --list` shows `init`, `test` and `verify` with their descriptions.
  - Scaffold changes under `template/` must be verified with `task verify`, which checks initialized application output, and not only with `task test`, which runs only the initializer's tests.
  - Application files use the sentinel identifiers `ghcr.io/spa-template-owner/spa-template-app`, `SPA Template App` and `spa-template-app`, never a real project's names. Apart from those sentinels, they never contain `spa-template` or `SPA Template`.

- [ ] **Step 3: Review both files against RI-01, RI-02 and D1-09**

Read each file once against the lists in Steps 1 and 2; every item must be present (design §7, "reviewed").

Run: `task --list`

Expected: `* init:`, `* test:` and `* verify:`, each followed by its description.

- [ ] **Step 4: Commit**

```bash
git add README.md AGENTS.md
```

```bash
git commit -m "docs: explain the template, its initialization paths and maintenance tasks"
```

---

### Task 8: SP1 acceptance and handoff

**Decisions:** D0-11 (acceptance and the handoff), D1-08 (step 3 outstanding until SP2), D1-07 (the image copy outstanding until SP4).

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `1 deselected`.

- [ ] **Step 2: Run the acceptance gate**

Run: `task verify`

Expected: exactly the SP1 outcome recorded in Task 6 Step 6.

- [ ] **Step 3: Check discovery**

Run: `task --list`

Expected: `init`, `test` and `verify`, each with its description (CI-14).

- [ ] **Step 4: Write the handoff** (IC-05), as the final report of this sub-project and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–3 with its observed result line, and the operating system it ran on.
  - **Outstanding verification, each with its consequence:**
    - **`task verify` step 3:** it fails with `task: Task "setup" does not exist` until SP2's first task adds `setup` and `check` (D0-11). Until then, initialized output is checked only for initialization, not for the application's own checks.
    - **LI-01's image copy:** `THIRD-PARTY-NOTICES` is proven present in every initialized application, but no image exists until SP4's packaged check compares `/app/THIRD-PARTY-NOTICES` with it (D0-11). LI-01 is not complete until then.
    - **IC-01:** only the contributor's own operating system was exercised. The other operating system runs in template CI from SP8 onwards.

## Interfaces for later sub-projects

These names are fixed; SP2–SP8 plans reuse them exactly.

- **`template/`** is the application root. Its skeleton (Task 3) is `README.md` titled `# SPA Template App`, `AGENTS.md.tmpl`, `Taskfile.yml` (`version: '3'`, `tasks: {}`), `THIRD-PARTY-NOTICES` and `.gitignore` (`__pycache__/`).
- **Sentinels** (D0-04): `ghcr.io/spa-template-owner/spa-template-app`, `SPA Template App` and `spa-template-app`, substituted in that order. The initializer rejects any other `spa-template` or `SPA Template` text, in any letter case and in any file, binary files included.
- **`THIRD-PARTY-NOTICES`:** to add a notice, append a blank line, a heading line naming the source, and the notice.
- **Template tasks**, in the root `Taskfile.yml`:
  - `task init -- --name <name> [--owner <owner> --repo <repo>]`.
  - `task test`, which is `uv run pytest -m "not verify"` in `initializer/`.
  - `task verify`, which is `uv run pytest -m verify -s` in `initializer/`.
- **pytest:** the marker `verify` is registered in `initializer/pyproject.toml` under `[tool.pytest]`, with `strict = true` and `pythonpath = [".", "tests"]`. Follow the rule in Task 6's Interfaces for any new materializing check.
- **Fixtures** in `initializer/tests/conftest.py`:
  - `isolated_git` (autouse).
  - `make_checkout(origin, *, dirname="spa-react-python", extra=None) -> Path`, the checkout-copy fixture.
  - `initialized_app -> Path`: an application that `task init` created with the `VERIFY_*` identifiers.
  - `fail_write(failure)`.
- **Helpers** in `initializer/tests/support.py`:
  - Paths and origins: `REPO_ROOT`, `TEMPLATE_ORIGIN`, `TEMPLATE_ORIGINS`, `APP_ORIGINS`.
  - Identifier constants: `EXAMPLE_NAME`, `EXAMPLE_OWNER`, `EXAMPLE_REPO`, `EXAMPLE_SLUG`, `EXAMPLE_IMAGE`, `VERIFY_NAME`, `VERIFY_OWNER`, `VERIFY_REPO`, `VERIFY_SLUG`.
  - Fixture files and helper functions: `PJ06_FILES`, `copy_checkout`, `tree_digest`, `file_map`.

## Evidence

The design's evidence entries E1-01, E1-02, E1-03, E1-04, E1-05, E1-06, E1-07, E1-08 and E1-09 are cited above without re-verification. These entries cover the claims this plan adds; each was checked on 2026-11-27 with uv 0.13.1, Task 3.54.0, git 2.54.0, pytest 9.2.0 and CPython 3.15.0 on macOS. The versions are observations, not pins (D0-12).

**E1-10** uv project creation and the `dev` group.

- **Probe:** `uv init --bare --name initializer --python 3.15 <dir>` created only `pyproject.toml`, containing `[project]`, `name = "initializer"`, `version = "0.1.0"`, `requires-python = ">=3.15"` and `dependencies = []`, with no `[build-system]` and no `.python-version`. Then `uv add --directory <dir> --dev pytest` printed "Using CPython 3.15.0 interpreter", "Creating virtual environment at: .venv" and "+ pytest==9.2.0". It added `[dependency-groups]` with `dev = ["pytest>=9.2.0"]`, wrote `uv.lock`, and created `.venv/.gitignore`.
- **Docs** (https://docs.astral.sh/uv/concepts/projects/dependencies/): "By default, uv includes the `dev` dependency group in the environment (e.g., during `uv run` or `uv sync`)." It also says `uv add --dev pytest` "creates a dev group in the [dependency-groups] table."

**E1-11** pytest configuration and marker selection.

- **Docs, native TOML** (https://docs.pytest.org/en/stable/changelog.html, 9.0.0): "In `pyproject.toml`, the native TOML configuration is under the `[tool.pytest]` table." and "The `[tool.pytest.ini_options]` table remains supported, but both tables cannot be used at the same time."
- **Docs, strict mode** (https://docs.pytest.org/en/stable/explanation/goodpractices.html): "you should only enable strict mode if you use a pinned/locked version of pytest". The reference page says `strict` enables `strict_config`, `strict_markers`, `strict_parametrization_ids` and `strict_xfail`, and that `strict_markers` "applies both to markers applied to tests … and to marker names used in `-m` expressions."
- **Probe:** with exactly the `[tool.pytest]` table of Task 1 Step 3:
  - `uv run pytest -m "not verify"` reported "collected 5 items / 1 deselected / 4 selected".
  - Tests imported `init_project` from the project root and `support` from `tests/`, also under `--import-mode=importlib`.
  - `pytest -m verify -s` reported "1 passed, 4 deselected" and showed the test's `print` live.
  - `pytest -m "not removal"` stopped with "ERROR: Unknown marker(s) in '-m' expression: removal." and exit status 4.

**E1-12** CPython behaviours the plan relies on.

- **Probes on stdin:** under pytest's default capture, `sys.stdin.isatty()` returned `False` and `type(sys.stdin).__name__` was `DontReadFromInput`. With `sys.stdin` replaced by an `io.StringIO` subclass whose `isatty()` returns `True`, `input("Name: ")` returned the line and the prompt appeared in the captured stdout.
- **Probe on regular expressions:** `re.match(r'^\w[\w .-]*$', 'App\n')` matched, and `re.fullmatch(r'\w[\w .-]*', 'App\n')` did not.
- **Probe on bytecode:** `python3 -I -c "import sys; print(sys.dont_write_bytecode)"` printed `False`, so bytecode is written by default. The probe shell exported `PYTHONDONTWRITEBYTECODE=1`, which is why no `__pycache__` appeared there.
- **Docstring:** `os.path.lexists.__doc__` is "Test whether a path exists.  Returns True for broken symbolic links".
- **Probe on widths:** `unicodedata.east_asian_width` returned `W` for `漢` and `字`.
- **Probe on the verify identifiers:** the `VERIFY_*` identifiers computed to a 64-character name that matches the name rule, a 64-character repository, and a 64-character slug that matches the slug rule. Owner and repository both match the OCI grammar, and none contains sentinel text.

**E1-13** Task behaviour.

- **Docs** (https://taskfile.dev/docs/guide/running-tasks):
  - "If Task cannot find a Taskfile in the current directory, it searches parent directories. Tasks run from the directory containing that Taskfile unless their `dir` setting changes it."
  - "Set `interactive: true` on a task that launches a terminal application" and "Interactive applications need direct access to the terminal".
- **Docs** (https://taskfile.dev/docs/guide/arguments): "Everything after `--` is available in `.CLI_ARGS`, including values containing `=`. Insert it into a command to forward those arguments."
- **Probes:**
  - With `cmds: python3 -c '…print(sys.argv[1:])' {{.CLI_ARGS}}`, `task init -- --name "Ærø Café 中文 App" --owner "O'Brien" --repo 'a b'` echoed `--name 'Ærø Café 中文 App' --owner "O'Brien" --repo 'a b'` and printed `['--name', 'Ærø Café 中文 App', '--owner', "O'Brien", '--repo', 'a b']`.
  - A task with `dir: sub` printed `<Taskfile directory>/sub` from `pwd`.
  - Under a pseudo-terminal (`script -q /dev/null task …`), a task with `interactive: true` running `uv run --no-project --python 3.15 python -c '…print(sys.stdin.isatty())'` printed `stdin isatty: True`.
  - `task --list` printed lines of the form `* init:       <desc>`.
  - A Taskfile of `version: '3'` and `tasks: {}` loaded. In it, `task --list` printed "task: No tasks with description available. Try --list-all to list all tasks", and `task setup` printed `task: Task "setup" does not exist` and exited with status 200.

**E1-14** The designed rollback and `.git/index`.

- **Docs:** git-clean(1) (local manual page): "Normally, only files unknown to Git are removed, but if the `-x` option is specified, ignored files are also removed."
- **Probe, rollback**, in a committed repository with an ignored `template/__pycache__/junk.pyc` and isolated configuration:
  - I deleted the tracked `template/README.md`, edited `README.md` and added `backend/app.txt`.
  - I then ran `git restore --source=HEAD --staged --worktree -- .`, then `git clean -fd` (which printed "Removing backend/").
  - Afterwards `git status --porcelain --ignored` showed only `!! template/__pycache__/`, and `README.md` had its committed content.
- **Probe, hashes of `.git`:** before and after, `HEAD`, `config`, refs, logs and objects were unchanged, but `.git/index` changed from `4419c2a4…` to `0f0e1ef7…`. Repeating the scenario with `git --no-optional-locks restore --worktree -- .` alone also changed it, from `0f0e1ef7…` to `db033427…`. D1-06 keeps this rollback and records that a failed in-place run may refresh the index's cached stat data, with its entries unchanged.

**E1-15** git details.

- **git(1)** (local manual page):
  - On `GIT_CONFIG_GLOBAL`: "If GIT_CONFIG_GLOBAL is set, neither $HOME/.gitconfig nor $XDG_CONFIG_HOME/git/config" are read.
  - On `GIT_CONFIG_NOSYSTEM`: "Whether to skip reading settings from the system-wide $(prefix)/etc/gitconfig file".
  - The synopsis lists `--no-optional-locks` among the global options before `<command>`: "Do not perform optional operations that require locks."
- **git-config(1):** "If GIT_CONFIG_COUNT is set to a positive number, all environment pairs GIT_CONFIG_KEY_<n> and GIT_CONFIG_VALUE_<n> up to that number will be added to the process's runtime configuration".
- **Probes:**
  - With no `origin`, `git remote get-url origin` printed "error: No such remote 'origin'" and exited with status 2.
  - After `git init --initial-branch=main`, `git symbolic-ref HEAD` printed `refs/heads/main`, `git rev-parse --verify -q HEAD` exited 1, and `git rev-list --all` and `git remote` printed nothing.
  - `git ls-files --cached --others --exclude-standard` listed untracked files but not `.ruff_cache/`, which ignores itself.
  - pytest's `.pytest_cache/.gitignore` contains `# Created by pytest automatically.` and `*`.

**E1-16** `ssh -G` output.

- **Probe:** `ssh -G Spa-Initializer-Probe.INVALID` printed `hostname spa-initializer-probe.invalid`, lowercased, and wrote "Pseudo-terminal will not be allocated because stdin is not a terminal." to stderr. For a configured `Host` alias whose stanza sets `HostName github.com`, it printed `hostname github.com`.

**E1-17** A script that deletes itself.

- **Probe:** `uv run --no-project --python 3.15 initializer/init_project.py` ran a script that unlinks its own file and then calls a function defined earlier in it. It printed `source exists: False`, then the function's output, and left no files besides the script's directory.

**E1-18** MIT licence text.

- **SPDX:** the canonical text, `https://raw.githubusercontent.com/spdx/license-list-data/main/text/MIT.txt` (downloaded and read), is exactly the text in Task 3 Step 1, apart from its template copyright line `Copyright (c) <year> <copyright holders>`.
- **opensource.org:** https://opensource.org/license/mit gives the template line "Copyright <YEAR> <COPYRIGHT HOLDER>" and the same paragraphs, opening "Permission is hereby granted, free of charge, to any person obtaining a copy of this software", "The above copyright notice and this permission notice shall be included in all copies" and "THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED".
- **The copyright line:** D1-07's `Copyright (c) 2026 trackness` follows the SPDX form.

**E1-19** pytest's temporary-directory retention.

- **Docs** (https://docs.pytest.org/en/stable/reference/reference.html): `tmp_path_retention_count` defaults to `3` ("How many sessions should pytest keep the `tmp_path` directories"), and `tmp_path_retention_policy` defaults to `"all"` ("retains directories for all tests, regardless of the outcome").
