import itertools
import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

import init_project
from support import TEMPLATE_ORIGIN, VERIFY_NAME, VERIFY_OWNER, VERIFY_REPO, VERIFY_SLUG, copy_checkout


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path_factory):
    """Keep a developer's git environment, config, hooks, signing, aliases and umask out of every result."""
    # a git hook exports GIT_DIR and GIT_INDEX_FILE, which would aim every test's git at the developer's repository
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    config = tmp_path_factory.mktemp("gitconfig") / "config"
    # git still reads ~/.config/git/ignore and attributes under GIT_CONFIG_GLOBAL unless these are set;
    # detached auto-maintenance after a commit would repack .git/objects while a test digests the tree
    config.write_text(f"[core]\n\texcludesFile = {os.devnull}\n\tattributesFile = {os.devnull}\n[maintenance]\n\tauto = false\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    previous = os.umask(0o022)  # under umask 002 git restore writes 0664 and 0775, which no copied checkout holds
    yield
    os.umask(previous)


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
    subprocess.run(["task", "init", "--", "--name", VERIFY_NAME, "--owner", VERIFY_OWNER, "--repo", VERIFY_REPO], cwd=checkout, check=True)
    return checkout.parent / VERIFY_SLUG


@pytest.fixture
def app_env() -> dict[str, str]:
    """The environment for an initialized application's own tasks."""
    # uv run's VIRTUAL_ENV names this project's environment, and an exported DATABASE_PATH would be migrated by setup.
    return {name: value for name, value in os.environ.items() if name not in {"VIRTUAL_ENV", "DATABASE_PATH"}}
