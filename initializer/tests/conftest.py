import itertools
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

import init_project
from support import TEMPLATE_ORIGIN, VERIFY_NAME, VERIFY_OWNER, VERIFY_REPO, VERIFY_SLUG, copy_checkout


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path_factory):
    """Keep a developer's git config, hooks, signing and aliases out of every result."""
    config = tmp_path_factory.mktemp("gitconfig") / "config"
    config.write_bytes(b"")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_COUNT", raising=False)
    monkeypatch.delenv("GIT_CONFIG_PARAMETERS", raising=False)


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
