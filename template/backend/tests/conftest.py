import io
import json
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.logging import configure_logging
from app.main import create_app
from app.settings import Settings


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for name, field in Settings.model_fields.items():
        monkeypatch.delenv(str(field.validation_alias or name).upper(), raising=False)


@pytest.fixture
def settings(tmp_path):
    return Settings(database_path=tmp_path / "app.db")


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def logs(app):
    stream = io.StringIO()
    configure_logging(app.state.settings.log_level, stream)
    return lambda: [json.loads(line) for line in stream.getvalue().splitlines()]


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def launcher_env(tmp_path) -> Callable[..., dict[str, str]]:
    # PYTHON_DOTENV_DISABLED keeps every started process off a developer's backend/.env.
    def build(**overrides: str) -> dict[str, str]:
        return {
            **os.environ,
            "DATABASE_PATH": str(tmp_path / "app.db"),
            "PYTHON_DOTENV_DISABLED": "1",
            **overrides,
        }

    return build


@dataclass
class Launched:
    url: str
    process: subprocess.Popen[bytes]
    log: Path

    def stop(self) -> list[dict[str, Any]]:
        self.process.send_signal(signal.SIGINT)
        assert self.process.wait(timeout=30) == 0
        return [json.loads(line) for line in self.log.read_text().splitlines()]


@pytest.fixture
def launcher(launcher_env, tmp_path):
    started: list[Launched] = []

    def start(*args: str, host: str = "127.0.0.1", **env: str) -> Launched:
        family = socket.AF_INET6 if ":" in host else socket.AF_INET
        with socket.socket(family) as probe:
            probe.bind((host, 0))
            port = probe.getsockname()[1]
        log = tmp_path / f"launcher-{len(started)}.log"
        with log.open("wb") as sink:
            process = subprocess.Popen(
                [sys.executable, "-m", "app.launcher", *args],
                cwd=tmp_path,
                env=launcher_env(HOST=host, PORT=str(port), **env),
                stdout=sink,
                stderr=subprocess.STDOUT,
            )
        launched = Launched(
            f"http://{f'[{host}]' if ':' in host else host}:{port}", process, log
        )
        started.append(launched)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            assert process.poll() is None, log.read_text()
            try:
                if httpx2.get(f"{launched.url}/healthz").status_code == 200:
                    return launched
            except httpx2.TransportError:
                time.sleep(0.1)
        pytest.fail(f"launcher did not answer within 20 seconds:\n{log.read_text()}")

    yield start
    for launched in started:
        if launched.process.poll() is None:
            launched.process.kill()
            launched.process.wait()
