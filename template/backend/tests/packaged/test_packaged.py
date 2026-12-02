import json
import os
import time
import uuid
from pathlib import Path

import httpx2
import pytest

pytestmark = pytest.mark.packaged
APP = Path(__file__).resolve().parents[3]
UP = ("up", "--detach", "--wait", "--wait-timeout", "120")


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


def test_startup_migrations_reached_head(compose):
    assert "(head)" in compose("exec", "-T", "app", "alembic", "current")


def test_an_owner_is_written_to_the_named_volume(inspect):
    name = f"Packaged {uuid.uuid4()}"
    assert (
        api("POST", "/api/owners", json={"name": name, "pets": []}).status_code == 201
    )
    assert owner_exists(name)
    (data,) = [
        mount
        for mount in json.loads(inspect("{{json .Mounts}}"))
        if mount["Destination"] == "/data"
    ]
    assert (data["Type"], data["Name"]) == (
        "volume",
        f"{os.environ['COMPOSE_PROJECT_NAME']}_data",
    )


def test_the_started_service_is_healthy(inspect):
    assert inspect("{{.State.Health.Status}}") == "healthy"
    assert api("GET", "/healthz").json() == {"status": "ok"}


def test_an_exit_docker_did_not_initiate_is_restarted(compose, inspect):
    restarts = int(inspect("{{.RestartCount}}"))
    kill = "import os, signal; os.kill(1, signal.SIGTERM)"
    compose(
        "exec", "-T", "app", "python", "-c", kill, check=False
    )  # the exec may end with PID 1
    deadline = time.monotonic() + 120
    while (
        inspect("{{.RestartCount}} {{.State.Health.Status}}")
        != f"{restarts + 1} healthy"
    ):
        if time.monotonic() > deadline:
            pytest.fail(compose("logs", "--no-log-prefix", "app"))
        time.sleep(1)


def test_an_intentional_stop_finishes_within_the_shutdown_budget(compose, inspect):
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
    shipped = json.loads(
        compose("-f", str(APP / "compose.yaml"), "config", "--format", "json")
    )
    grace = int(shipped["services"]["app"]["stop_grace_period"].removesuffix("s"))
    restarts = int(inspect("{{.RestartCount}}"))
    shutdowns = compose("logs", "--no-log-prefix", "app").count(
        "Application shutdown complete."
    )
    started = time.monotonic()
    compose("stop")
    assert time.monotonic() - started < budget < grace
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
    compose(*UP)


def test_a_backup_restores_into_a_fresh_volume(compose, tmp_path):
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
    compose(*UP)
    assert owner_exists(name)


def test_the_shipped_deployment_is_one_service_from_a_published_image(compose):
    shipped = ("-f", str(APP / "compose.yaml"), "config")
    assert compose(*shipped, "--services").splitlines() == ["app"]
    app = json.loads(compose(*shipped, "--format", "json"))["services"]["app"]
    assert "build" not in app
    assert app["image"].startswith("ghcr.io/")
    assert app["image"].endswith(":latest")
    assert app["restart"] == "unless-stopped"
    assert [
        (port["target"], port["published"], port.get("host_ip"))
        for port in app["ports"]
    ] == [(8000, "8000", None)]


def test_the_image_carries_the_third_party_notices(compose):
    notices = (APP / "THIRD-PARTY-NOTICES").read_text(encoding="utf-8")
    assert compose("exec", "-T", "app", "cat", "/app/THIRD-PARTY-NOTICES") == notices
