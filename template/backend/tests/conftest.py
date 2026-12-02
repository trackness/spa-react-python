import asyncio
import contextlib
import io
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx2
import pytest
import structlog
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.db import create_engine_for
from app.logging import configure_logging
from app.main import create_app
from app.settings import Settings

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for name, field in Settings.model_fields.items():
        monkeypatch.delenv(str(field.validation_alias or name).upper(), raising=False)


@pytest.fixture(autouse=True)
def restored_logging():
    # pytest attaches the same capture handlers in every phase, so the list saved
    # during setup is exactly what teardown must keep.
    root = logging.getLogger()
    level, handlers = root.level, root.handlers[:]
    yield
    root.setLevel(level)
    root.handlers[:] = handlers
    structlog.reset_defaults()


@pytest.fixture
def settings(tmp_path):
    return Settings(database_path=tmp_path / "app.db")


@pytest.fixture
def alembic_config(settings):
    engine = create_engine_for(settings)
    with engine.connect() as connection:
        config = Config(toml_file=BACKEND / "pyproject.toml")
        config.attributes["connection"] = connection
        yield config
    engine.dispose()


@pytest.fixture
def app(settings, alembic_config):
    command.upgrade(alembic_config, "head")
    app = create_app(settings)
    yield app
    app.state.engine.dispose()


@pytest.fixture
def sessions(app, monkeypatch):
    seen = SimpleNamespace(begun=[], closed=[], outcomes=[], on_event_loop=0)
    factory = app.state.session_factory

    @event.listens_for(factory, "after_begin")
    def record_begin(session, transaction, connection):
        seen.begun.append(session)
        with contextlib.suppress(RuntimeError):
            asyncio.get_running_loop()
            seen.on_event_loop += 1

    @event.listens_for(factory, "after_commit")
    def record_commit(session):
        seen.outcomes.append("commit")

    @event.listens_for(factory, "after_rollback")
    def record_rollback(session):
        seen.outcomes.append("rollback")

    close = Session.close

    def record_close(self):
        seen.closed.append(self)
        close(self)

    # SQLAlchemy has no session close event.
    monkeypatch.setattr(Session, "close", record_close)
    return seen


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


@pytest.fixture
def run_module() -> Callable[..., subprocess.CompletedProcess[bytes]]:
    def run(
        module: str, env: Mapping[str, str], stdin: bytes = b""
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-m", module],
            env={**env, "PYTHON_DOTENV_DISABLED": "1"},
            input=stdin,
            capture_output=True,
            timeout=60,
            check=False,
        )

    return run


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
                start_new_session=True,
            )
        launched = Launched(
            f"http://{f'[{host}]' if ':' in host else host}:{port}", process, log
        )
        started.append(launched)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            assert process.poll() is None, log.read_text()
            with contextlib.suppress(httpx2.TransportError):
                if httpx2.get(f"{launched.url}/healthz").status_code == 200:
                    return launched
            time.sleep(0.1)
        pytest.fail(f"launcher did not answer within 20 seconds:\n{log.read_text()}")

    yield start
    for launched in started:
        # The group includes the --reload worker, which outlives a killed reloader.
        # macOS reports a group left with only an unreaped zombie as EPERM.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(launched.process.pid, signal.SIGKILL)
        launched.process.wait()
