import os
import time
import uuid

import httpx2
import pytest

pytestmark = pytest.mark.packaged


def api(method: str, path: str, **kwargs) -> httpx2.Response:
    return httpx2.request(method, os.environ["BASE_URL"] + path, **kwargs)


def owner_exists(name: str) -> bool:
    return any(owner["name"] == name for owner in api("GET", "/api/owners").json())


def test_the_application_and_its_migrations_run_as_the_dedicated_user(compose):
    status = compose("exec", "-T", "app", "cat", "/proc/1/status")
    assert "Uid:\t10001\t10001\t10001\t10001" in status
    assert "Gid:\t10001\t10001\t10001\t10001" in status
    assert (
        compose("exec", "-T", "app", "stat", "-c", "%u:%g", "/data/app.db").strip()
        == "10001:10001"
    )


def test_an_intentional_stop_finishes_within_the_shutdown_budget(
    compose, inspect, restore_stack
):
    budget = float(
        compose(
            "exec",
            "-T",
            "app",
            "python",
            "-c",
            "from app.settings import get_settings; s = get_settings(); print(s.shutdown_drain_timeout + s.shutdown_cleanup_timeout)",
        )
    )
    restarts = int(inspect("{{.RestartCount}}"))
    shutdowns = compose("logs", "--no-log-prefix", "app").count(
        "Application shutdown complete."
    )
    started = time.monotonic()
    compose("stop")
    assert time.monotonic() - started < budget
    assert (
        inspect("{{.State.Status}} {{.State.ExitCode}} {{.RestartCount}}")
        == f"exited 0 {restarts}"
    )
    assert (
        compose("logs", "--no-log-prefix", "app").count(
            "Application shutdown complete."
        )
        == shutdowns + 1
    )


def test_a_backup_restores_into_a_fresh_volume(compose, up, tmp_path, restore_stack):
    name = f"Restored {uuid.uuid4()}"
    assert (
        api("POST", "/api/owners", json={"name": name, "pets": []}).status_code == 201
    )
    snapshot = tmp_path / "app-backup.db"
    with snapshot.open("wb") as out:
        compose("exec", "-T", "app", "python", "-m", "app.backup", stdout=out)
    assert snapshot.read_bytes().startswith(b"SQLite format 3\x00")
    compose("down", "--volumes")
    with snapshot.open("rb") as backup:
        compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "app",
            "python",
            "-m",
            "app.restore",
            stdin=backup,
        )
    up()
    assert owner_exists(name)
