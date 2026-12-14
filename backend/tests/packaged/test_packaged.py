import json
import os
import subprocess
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


def test_one_process_serves_whatever_web_concurrency_says(compose):
    # compose.check.yaml sets it to 2. Every extra process would start its own scheduler and run every job again.
    events = [
        json.loads(line)["event"]
        for line in compose("logs", "--no-log-prefix", "app").splitlines()
    ]
    running = [event for event in events if event.startswith("Uvicorn running on")]
    assert events.count("scheduler started") == len(running) > 0


def test_metrics_are_served_only_inside_the_docker_network(compose, inspect):
    browser = api("GET", "/metrics", headers={"Accept": "text/html"})
    assert "# TYPE" not in browser.text
    assert api("GET", "/metrics").status_code == 404
    assert '"9464/tcp"' not in inspect("{{json .NetworkSettings.Ports}}")
    # Another container on the same network, as Prometheus would be.
    scraped = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "app",
        "python",
        "-c",
        "import urllib.request; print(urllib.request.urlopen('http://app:9464/metrics', timeout=5).read().decode())",
    )
    assert "# TYPE http_server_request_duration_seconds histogram" in scraped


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
            "import os; from app.settings import get_settings; print(int(os.environ['UVICORN_TIMEOUT_GRACEFUL_SHUTDOWN']) + get_settings().shutdown_cleanup_timeout)",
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


def test_a_failed_migration_starts_no_server(compose, restore_stack):
    # As after a return to an older image, which does not know the database's revision.
    compose(
        "exec",
        "-T",
        "app",
        "python",
        "-c",
        "import sqlite3; db = sqlite3.connect('/data/app.db'); db.execute(\"UPDATE alembic_version SET version_num = 'newer'\"); db.commit()",
    )
    failed = subprocess.run(
        ["docker", "compose", "run", "--rm", "--no-deps", "-T", "app"],
        stdout=subprocess.PIPE,
        text=True,
        timeout=60,
        check=False,
    )
    compose("down", "--volumes")
    assert failed.returncode != 0
    assert "Can't locate revision" in failed.stdout
    assert "Started server process" not in failed.stdout
