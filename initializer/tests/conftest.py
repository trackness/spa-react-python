import itertools
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from support import copy_checkout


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
