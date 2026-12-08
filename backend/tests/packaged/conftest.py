import subprocess
from collections.abc import Callable, Iterator
from typing import IO

import pytest


@pytest.fixture
def compose() -> Callable[..., str]:
    def run(
        *args: str,
        stdin: IO[bytes] | None = None,
        stdout: IO[bytes] | None = None,
        check: bool = True,
    ) -> str:
        command = ["docker", "compose", *args]
        result = subprocess.run(
            command,
            stdin=stdin,
            stdout=stdout if stdout is not None else subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if check and result.returncode != 0:
            pytest.fail(
                f"{' '.join(command)} exited {result.returncode}:\n{result.stderr}"
            )
        return result.stdout or ""

    return run


@pytest.fixture
def inspect(compose: Callable[..., str]) -> Callable[[str], str]:
    def run(template: str) -> str:
        container = compose("ps", "--all", "--quiet", "app").strip()
        result = subprocess.run(
            ["docker", "inspect", "--format", template, container],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            pytest.fail(
                f"docker inspect {container} exited {result.returncode}:\n{result.stderr}"
            )
        return result.stdout.strip()

    return run


@pytest.fixture
def up(compose: Callable[..., str]) -> Callable[[], str]:
    return lambda: compose("up", "--detach", "--wait", "--wait-timeout", "120")


@pytest.fixture
def restore_stack(up: Callable[[], str]) -> Iterator[None]:
    """For a test that stops or removes the service: it runs again afterwards, whatever the outcome."""
    yield
    up()
