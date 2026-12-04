import itertools
import os
import shlex
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

import init_project
from support import TEMPLATE_ORIGIN, VERIFY_NAME, VERIFY_OWNER, VERIFY_REPO, VERIFY_SLUG, copy_checkout


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path_factory):
    """Keep a developer's git environment, config, hooks, signing, aliases and umask out of every result, and keep every git off the network."""
    # a git hook exports GIT_DIR and GIT_INDEX_FILE, which would aim every test's git at the developer's repository
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    config = tmp_path_factory.mktemp("gitconfig") / "config"
    # git still reads ~/.config/git/ignore and attributes under GIT_CONFIG_GLOBAL unless these are set;
    # detached auto-maintenance after a commit would repack .git/objects while a test digests the tree;
    # the identity stands in for a developer's, which init's commits use
    config.write_text(f"[core]\n\texcludesFile = {os.devnull}\n\tattributesFile = {os.devnull}\n[maintenance]\n\tauto = false\n[user]\n\tname = Test User\n\temail = test@example.com\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # only local paths: a push or fetch to GitHub, or any other host, fails at once, in this process and every subprocess, task init included
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    previous = os.umask(0o022)  # under umask 002 git restore writes 0664 and 0775, which no copied checkout holds
    yield
    os.umask(previous)


# logs its arguments on one line, then the --input file's contents; FAKE_GH_STDERR and FAKE_GH_STATUS set how it answers;
# `api user` prints FAKE_GH_LOGIN, `pr list` prints the numbers in FAKE_GH_PRS, and `repo create --source <dir>`
# adds a remote origin to <dir> pointing at FAKE_GH_REMOTE, a local bare repository
FAKE_GH = r"""#!/bin/sh
printf '%s\n' "$*" >> {log}
case "$1 $2" in
  "api user") printf '%s\n' "$FAKE_GH_LOGIN" ;;
  "pr list") printf '%s\n' $FAKE_GH_PRS ;;
esac
while [ "$#" -gt 0 ]; do
  if [ "$1" = --input ]; then cat "$2" >> {log}; fi
  if [ "$1" = --source ] && [ -n "$FAKE_GH_REMOTE" ]; then git -C "$2" remote add origin "$FAKE_GH_REMOTE"; fi
  shift
done
printf '%s' "$FAKE_GH_STDERR" >&2
exit "${{FAKE_GH_STATUS:-0}}"
"""


@pytest.fixture(autouse=True)
def fake_gh(monkeypatch, tmp_path_factory) -> Path:
    """Put a fake gh first on PATH for every test, and for every task init a test starts, so no test reaches GitHub; return its log."""
    home = tmp_path_factory.mktemp("fake-gh")
    log = home / "log"
    log.write_text("")
    (home / "bin").mkdir()
    (home / "bin/gh").write_text(FAKE_GH.format(log=shlex.quote(str(log))))
    (home / "bin/gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{home / 'bin'}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.fixture
def aliases(monkeypatch):
    # the ssh -G resolver is substituted (design §7); gh-work stands for a ~/.ssh/config alias of github.com
    monkeypatch.setattr(init_project, "ssh_hostname", lambda host: {"gh-work": "github.com"}.get(host, host.lower()))


@pytest.fixture
def make_checkout(tmp_path) -> Callable[..., Path]:
    counter = itertools.count()

    def make(origin: str, *, dirname: str = "spa-react-python", extra: Mapping[str, tuple[bytes, int]] | None = None) -> Path:
        return copy_checkout(tmp_path / f"parent-{next(counter)}" / dirname, origin, extra)

    return make


@pytest.fixture
def fail_write(monkeypatch) -> Callable[[BaseException], None]:
    def install(failure: BaseException) -> None:
        real = init_project.write_file
        calls = itertools.count(1)

        def write(path: Path, data: bytes, mode: int) -> None:
            if next(calls) == 2:
                raise failure
            real(path, data, mode)

        monkeypatch.setattr(init_project, "write_file", write)

    return install


@pytest.fixture
def initialized_app(make_checkout) -> Path:
    """D1-08 steps 1 and 2: a fresh template checkout, initialized through the real `task init`."""
    checkout = make_checkout(TEMPLATE_ORIGIN)
    subprocess.run(["task", "init", "--", "--name", VERIFY_NAME, "--owner", VERIFY_OWNER, "--repo", VERIFY_REPO, "--github", "no"], cwd=checkout, check=True)
    return checkout.parent / VERIFY_SLUG


@pytest.fixture
def app_env() -> dict[str, str]:
    """The environment for an initialized application's own tasks."""
    # uv run's VIRTUAL_ENV names this project's environment, and an exported DATABASE_PATH would be migrated by setup.
    return {name: value for name, value in os.environ.items() if name not in {"VIRTUAL_ENV", "DATABASE_PATH"}}
