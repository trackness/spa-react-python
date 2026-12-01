import contextlib
import os
import signal
import socket
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest

from app.settings import Settings

pytestmark = pytest.mark.workflow
APP = Path(__file__).resolve().parents[3]
MARKER = APP / ".task/setup.stamp"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(
    condition: Callable[[], bool], timeout: float, describe: Callable[[], str]
) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(describe())
        time.sleep(0.2)


def healthy(url: str) -> bool:
    try:
        return httpx2.get(url, timeout=2).status_code == 200
    except httpx2.HTTPError:
        return False


def group_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def test_task_dev_serves_the_first_page_and_stops_on_ctrl_c(tmp_path):
    settings = Settings()  # the launcher's defaults: isolated_environment removed every core variable, and PYTHON_DOTENV_DISABLED keeps backend/.env out
    budget = settings.shutdown_drain_timeout + settings.shutdown_cleanup_timeout
    port, frontend_port = free_port(), free_port()
    url = f"http://localhost:{frontend_port}"
    env = os.environ | {
        "PORT": str(port),
        "FRONTEND_PORT": str(frontend_port),
        "PYTHON_DOTENV_DISABLED": "1",
        "DATABASE_PATH": str(tmp_path / "app.db"),
        "TASK_TEMP_DIR": str(tmp_path / "task"),
    }
    saved_marker = MARKER.stat() if MARKER.exists() else None
    log = tmp_path / "dev.log"

    def output() -> str:
        return log.read_text(encoding="utf-8", errors="replace")

    with log.open("wb") as out:
        dev = subprocess.Popen(
            ["task", "dev"],
            cwd=APP,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    try:
        wait_until(
            lambda: f"Open {url}" in output() or dev.poll() is not None, 600, output
        )  # setup:if-needed may install first
        assert f"Open {url}" in output(), output()
        wait_until(lambda: healthy(f"{url}/healthz"), 60, output)
        e2e = subprocess.run(
            ["pnpm", "exec", "playwright", "test", "e2e/first-run.spec.ts"],
            cwd=APP / "frontend",
            env=env | {"BASE_URL": url},
            check=False,
        )
        assert e2e.returncode == 0
        interrupted = time.monotonic()
        os.killpg(
            dev.pid, signal.SIGINT
        )  # what the terminal sends the foreground group on Ctrl-C
        dev.wait(timeout=budget)
        wait_until(
            lambda: group_gone(dev.pid),
            budget - (time.monotonic() - interrupted),
            output,
        )
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(dev.pid, signal.SIGKILL)
        dev.wait()
        deadline = time.monotonic() + 10
        while (
            not group_gone(dev.pid) and time.monotonic() < deadline
        ):  # no killed process may still write the marker
            time.sleep(0.05)
        if saved_marker is None:
            MARKER.unlink(missing_ok=True)
        else:
            MARKER.touch()
            os.utime(MARKER, ns=(saved_marker.st_atime_ns, saved_marker.st_mtime_ns))
    for listening in (port, frontend_port):
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("localhost", listening), timeout=1).close()
    assert "Application shutdown complete." in output()


def dry_dev() -> str:
    result = subprocess.run(
        ["task", "--dry", "dev"], cwd=APP, capture_output=True, text=True, check=True
    )
    return result.stdout + result.stderr


def test_dev_runs_setup_only_when_it_is_missing_or_stale():
    lock = APP / "frontend/pnpm-lock.yaml"
    saved_lock = lock.stat()
    saved_marker = MARKER.stat() if MARKER.exists() else None
    install = "task: [frontend:setup] pnpm install --frozen-lockfile"
    try:
        MARKER.parent.mkdir(exist_ok=True)
        MARKER.touch()
        assert 'Task "setup:if-needed" is up to date' in dry_dev()
        newer = MARKER.stat().st_mtime + 1
        os.utime(lock, (newer, newer))
        assert install in dry_dev()
        MARKER.unlink()
        assert install in dry_dev()
    finally:
        os.utime(lock, ns=(saved_lock.st_atime_ns, saved_lock.st_mtime_ns))
        if saved_marker is None:
            MARKER.unlink(missing_ok=True)
        else:
            MARKER.touch()
            os.utime(MARKER, ns=(saved_marker.st_atime_ns, saved_marker.st_mtime_ns))
