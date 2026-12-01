import contextlib
import os
import re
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
INSTALL = "task: [frontend:setup] pnpm install --frozen-lockfile"


@pytest.fixture
def restored_marker():
    saved = MARKER.stat() if MARKER.exists() else None
    yield
    if saved is None:
        MARKER.unlink(missing_ok=True)
    else:
        MARKER.touch()
        os.utime(MARKER, ns=(saved.st_atime_ns, saved.st_mtime_ns))


def free_ports() -> tuple[int, int]:
    # Both sockets stay bound until both ports are read, so the two cannot match.
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        return first.getsockname()[1], second.getsockname()[1]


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
    # macOS reports a group left with only an unreaped zombie as EPERM.
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError, PermissionError:
        return True
    return False


def process_groups(pid: int) -> set[int]:
    # pnpm runs a script without a terminal in a process group of its own, so pid's group alone misses Vite.
    ps = subprocess.run(
        ["ps", "-A", "-o", "pid=,ppid=,pgid="],
        capture_output=True,
        text=True,
        check=True,
    )
    rows = [[int(field) for field in line.split()] for line in ps.stdout.splitlines()]
    tree, size = {pid}, 0
    while len(tree) != size:
        size = len(tree)
        tree |= {child for child, parent, _ in rows if parent in tree}
    return {group for child, _, group in rows if child in tree}


def stop_all(dev: subprocess.Popen[bytes], groups: set[int]) -> None:
    # Once dev is reaped, its PID can only name an unrelated process.
    if dev.poll() is None:
        groups = groups | process_groups(dev.pid)
    groups = groups | {dev.pid}
    # PermissionError: see group_gone.
    for group in groups:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(group, signal.SIGKILL)
    dev.wait()
    deadline = time.monotonic() + 10
    # No killed process may still write the marker.
    while not all(map(group_gone, groups)) and time.monotonic() < deadline:
        time.sleep(0.05)


def dev_env(tmp_path: Path, port: int, frontend_port: int) -> dict[str, str]:
    return os.environ | {
        "PORT": str(port),
        "FRONTEND_PORT": str(frontend_port),
        "PYTHON_DOTENV_DISABLED": "1",
        "DATABASE_PATH": str(tmp_path / "app.db"),
        "TASK_TEMP_DIR": str(tmp_path / "task"),
    }


def start_dev(env: dict[str, str], log: Path) -> subprocess.Popen[bytes]:
    with log.open("wb") as out:
        return subprocess.Popen(
            ["task", "dev"],
            cwd=APP,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def test_task_dev_serves_the_first_page_and_stops_on_ctrl_c(tmp_path, restored_marker):
    # The launcher's defaults: isolated_environment removed every core variable, and PYTHON_DOTENV_DISABLED keeps backend/.env out.
    settings = Settings()
    budget = settings.shutdown_drain_timeout + settings.shutdown_cleanup_timeout
    port, frontend_port = free_ports()
    url = f"http://localhost:{frontend_port}"
    env = dev_env(tmp_path, port, frontend_port)
    log = tmp_path / "dev.log"

    def output() -> str:
        return log.read_text(encoding="utf-8", errors="replace")

    dev = start_dev(env, log)
    groups: set[int] = set()
    try:
        # setup:if-needed may install first.
        wait_until(
            lambda: f"Open {url}" in output() or dev.poll() is not None, 600, output
        )
        assert f"Open {url}" in output(), output()
        wait_until(
            lambda: healthy(f"{url}/healthz") or dev.poll() is not None, 60, output
        )
        assert dev.poll() is None, output()
        groups = process_groups(dev.pid)
        e2e = subprocess.run(
            ["pnpm", "exec", "playwright", "test", "e2e/first-run.spec.ts"],
            cwd=APP / "frontend",
            env=env | {"BASE_URL": url},
            check=False,
        )
        assert e2e.returncode == 0
        interrupted = time.monotonic()
        # What the terminal sends the foreground group on Ctrl-C.
        os.killpg(dev.pid, signal.SIGINT)
        assert dev.wait(timeout=budget) == 0, output()
        wait_until(
            lambda: all(map(group_gone, groups)),
            budget - (time.monotonic() - interrupted),
            output,
        )
    finally:
        stop_all(dev, groups)
    for listening in (port, frontend_port):
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("localhost", listening), timeout=1).close()
    assert re.search(r"Started reloader process \[\d+\] using WatchFiles", output())
    assert "Application shutdown complete." in output()


def dry_dev() -> str:
    result = subprocess.run(
        ["task", "--dry", "dev"], cwd=APP, capture_output=True, text=True, check=True
    )
    return result.stdout + result.stderr


def test_dev_runs_setup_only_when_it_is_missing_or_stale(restored_marker):
    lock = APP / "frontend/pnpm-lock.yaml"
    saved_lock = lock.stat()
    try:
        MARKER.parent.mkdir(exist_ok=True)
        MARKER.touch()
        assert 'Task "setup:if-needed" is up to date' in dry_dev()
        newer = MARKER.stat().st_mtime + 1
        os.utime(lock, (newer, newer))
        assert INSTALL in dry_dev()
        MARKER.unlink()
        assert INSTALL in dry_dev()
    finally:
        os.utime(lock, ns=(saved_lock.st_atime_ns, saved_lock.st_mtime_ns))


def test_dev_runs_setup_again_after_setup_fails_part_way(tmp_path, restored_marker):
    MARKER.unlink(missing_ok=True)
    not_a_directory = tmp_path / "file"
    not_a_directory.touch()
    env = dev_env(tmp_path, *free_ports()) | {
        # The migration cannot create the database's directory under a file.
        "DATABASE_PATH": str(not_a_directory / "app.db")
    }
    log = tmp_path / "dev.log"
    dev = start_dev(env, log)
    try:
        dev.wait(timeout=600)
    finally:
        stop_all(dev, set())
    output = log.read_text(encoding="utf-8", errors="replace")
    assert dev.returncode != 0, output
    assert "task: [backend:setup] uv run alembic upgrade head" in output, output
    assert "task: [backend:dev]" not in output, output
    assert "task: [frontend:dev]" not in output, output
    assert not MARKER.exists(), output
    assert INSTALL in dry_dev()
