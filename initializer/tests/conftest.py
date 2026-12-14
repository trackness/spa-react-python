import itertools
import os
import shlex
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from support import VERIFY_OWNER, VERIFY_REPO, copy_checkout


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path_factory):
    """Keep a developer's git environment, config, hooks, signing and aliases out of every result, and keep every git off the network."""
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


# logs its arguments on one line, then the --input file's contents; FAKE_GH_STDERR and FAKE_GH_STATUS set how it answers,
# and FAKE_GH_FAIL_ON (such as "pr close") fails only that subcommand, with FAKE_GH_STDERR;
# `api user` prints FAKE_GH_LOGIN, `pr list` prints the numbers in FAKE_GH_PRS, and `repo create <o>/<r> ...` prints the
# repository's URL, clones FAKE_GH_TEMPLATE_CLONE_SOURCE into ./<r> with origin https://github.com/<o>/<r>.git and,
# if FAKE_GH_REMOTE (a local bare repository) is set, that as its push URL; the read-back of
# `api repos/<o>/<r>/automated-security-fixes` prints FAKE_GH_SECURITY_UPDATES, true by default
FAKE_GH = r"""#!/bin/sh
printf '%s\n' "$*" >> {log}
case "$1 $2" in "$FAKE_GH_FAIL_ON") printf '%s' "$FAKE_GH_STDERR" >&2; exit 1 ;; esac
case "$1 $2" in
  "api user") printf '%s\n' "$FAKE_GH_LOGIN" ;;
  "pr list") printf '%s\n' $FAKE_GH_PRS ;;
  "api repos/"*"/automated-security-fixes") printf '%s\n' "${{FAKE_GH_SECURITY_UPDATES:-true}}" ;;
  "repo create")
    printf 'https://github.com/%s\n' "$3"
    git clone -q "$FAKE_GH_TEMPLATE_CLONE_SOURCE" "${{3#*/}}" || exit 1
    git -C "${{3#*/}}" remote set-url origin "https://github.com/$3.git"
    [ -z "$FAKE_GH_REMOTE" ] || git -C "${{3#*/}}" config remote.origin.pushurl "$FAKE_GH_REMOTE" ;;
esac
while [ "$#" -gt 0 ]; do
  if [ "$1" = --input ]; then cat "$2" >> {log}; fi
  shift
done
printf '%s' "$FAKE_GH_STDERR" >&2
exit "${{FAKE_GH_STATUS:-0}}"
"""


# answers `ssh -G <host>` without reading any SSH configuration: gh-work and gh-443 are aliases for github.com and ssh.github.com, and ssh -G broken fails
FAKE_SSH = """#!/bin/sh
[ "$1" = -G ] || exit 1
case "$2" in
  gh-work) printf 'hostname github.com\\n' ;;
  gh-443) printf 'hostname ssh.github.com\\n' ;;
  broken) echo "ssh: cannot resolve" >&2; exit 255 ;;
  *) printf 'hostname %s\\n' "$2" ;;
esac
"""


@pytest.fixture(autouse=True)
def fake_gh(monkeypatch, tmp_path_factory) -> Path:
    """Put a fake gh first on PATH for every test, and for every task init a test starts, so no test reaches GitHub; a fake ssh likewise keeps tests away from the developer's SSH configuration; return gh's log."""
    home = tmp_path_factory.mktemp("fake-gh")
    log = home / "log"
    log.write_text("")
    (home / "bin").mkdir()
    (home / "bin/gh").write_text(FAKE_GH.format(log=shlex.quote(str(log))))
    (home / "bin/gh").chmod(0o755)
    (home / "bin/ssh").write_text(FAKE_SSH)
    (home / "bin/ssh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{home / 'bin'}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.fixture
def make_checkout(tmp_path) -> Callable[..., Path]:
    counter = itertools.count()

    def make(origin: str, *, extra: Mapping[str, tuple[bytes, int]] | None = None) -> Path:
        return copy_checkout(tmp_path / f"parent-{next(counter)}" / "spa-react-python", origin, extra)

    return make


@pytest.fixture
def initialized_app(make_checkout) -> Path:
    """A clone of the application's own repository, initialized through the real `task init`, whose push the tests' git refuses."""
    checkout = make_checkout(f"https://github.com/{VERIFY_OWNER}/{VERIFY_REPO}.git")
    subprocess.run(["task", "init"], cwd=checkout, check=True)
    return checkout


@pytest.fixture
def app_env(fake_gh) -> dict[str, str]:
    """The environment for an initialized application's own tasks."""
    # uv run's VIRTUAL_ENV names this project's environment, and an exported DATABASE_PATH would be migrated by setup.
    env = {name: value for name, value in os.environ.items() if name not in {"VIRTUAL_ENV", "DATABASE_PATH"}}
    # the application's own checks run the real gh
    env["PATH"] = os.pathsep.join(entry for entry in env["PATH"].split(os.pathsep) if entry != str(fake_gh.parent / "bin"))
    return env
