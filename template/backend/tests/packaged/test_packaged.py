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


def test_the_release_image_runs_its_scheduler_with_no_jobs(compose):
    lines = compose("logs", "--no-log-prefix", "app").splitlines()
    records = [json.loads(line) for line in lines if line.startswith("{")]
    started = [record for record in records if record["event"] == "scheduler started"]
    assert started
    assert all(record["jobs"] == [] for record in started)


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
    scheduler_stops = compose("logs", "--no-log-prefix", "app").count(
        "scheduler stopped"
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
    assert (
        compose("logs", "--no-log-prefix", "app").count("scheduler stopped")
        == scheduler_stops + 1
    )
    compose(*UP)


BLACK_HOLE = "import socket, time; s = socket.socket(); s.bind(('127.0.0.1', 4318)); s.listen(64); time.sleep(3600)"


def runtime_config() -> dict:
    text = api("GET", "/runtime-config.js").text
    return json.loads(
        text.removeprefix("window.__RUNTIME_CONFIG__ = ").removesuffix(";\n")
    )


def test_telemetry_settings_apply_on_recreate_and_flush_within_the_budget(
    compose, inspect
):
    env_file = APP / ".env"
    saved = env_file.read_bytes() if env_file.exists() else None
    image = inspect("{{.Image}}")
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
    try:
        env_file.write_text(
            "FRONTEND_OTEL_TRACES_ENDPOINT=https://otel.example.test/v1/traces\n"
            "OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318\n"
            "OTEL_EXPORTER_OTLP_TIMEOUT=30\n",
            encoding="utf-8",
        )
        compose(*UP)
        assert inspect("{{.Image}}") == image
        assert (
            runtime_config()["telemetry"]["tracesEndpoint"]
            == "https://otel.example.test/v1/traces"
        )
        compose("exec", "--detach", "app", "python", "-c", BLACK_HOLE)
        assert api("GET", "/healthz").json() == {"status": "ok"}
        started = time.monotonic()
        compose("stop")
        assert time.monotonic() - started < budget
        assert inspect("{{.State.Status}} {{.State.ExitCode}}") == "exited 0"
        assert "telemetry shutdown ran out of time" in compose(
            "logs", "--no-log-prefix", "app"
        )
    finally:
        if saved is None:
            env_file.unlink(missing_ok=True)
        else:
            env_file.write_bytes(saved)
        compose(*UP)
    assert (
        runtime_config()["telemetry"]["tracesEndpoint"]
        != "https://otel.example.test/v1/traces"
    )


def test_a_port_set_in_the_env_file_is_published(compose):
    env_file = APP / ".env"
    saved = env_file.read_bytes() if env_file.exists() else None
    try:
        env_file.write_text("PORT=8123\n", encoding="utf-8")
        compose(*UP)
        assert api("GET", "/healthz").json() == {"status": "ok"}
    finally:
        if saved is None:
            env_file.unlink(missing_ok=True)
        else:
            env_file.write_bytes(saved)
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


def test_the_shipped_deployment_is_one_service_from_a_published_image(
    compose, monkeypatch
):
    monkeypatch.delenv("PORT", raising=False)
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
