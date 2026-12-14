import socket
import time

import httpx2
import structlog
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.settings import Settings

router = APIRouter()


@router.get("/test/work")
def work(n: int) -> dict[str, int]:
    structlog.get_logger("tests.work").info("worked", n=n)
    return {"n": n}


def every_signal(url: str) -> dict[str, str]:
    return {
        "OTEL_EXPORTER_OTLP_ENDPOINT": url,
        "OTEL_EXPORTER_OTLP_TIMEOUT": "30",  # longer than the whole shutdown budget
        "OTEL_BSP_SCHEDULE_DELAY": "100",
        "OTEL_BLRP_SCHEDULE_DELAY": "100",
        "OTEL_METRIC_EXPORT_INTERVAL": "200",
    }


def closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_a_hung_destination_fails_no_request_and_keeps_stdout(
    telemetry_apps, black_hole
):
    app = telemetry_apps.build(router, **every_signal(black_hole))
    with TestClient(app) as client:
        for n in range(20):
            assert client.get("/test/work", params={"n": n}).json() == {"n": n}
            time.sleep(0.05)
    worked = [line["n"] for line in telemetry_apps.lines() if line["event"] == "worked"]
    assert worked == list(range(20))


def test_a_refused_destination_is_reported_on_stdout_only(telemetry_apps):
    app = telemetry_apps.build(
        router, **every_signal(f"http://127.0.0.1:{closed_port()}")
    )
    with TestClient(app) as client:
        assert client.get("/test/work", params={"n": 1}).status_code == 200
        time.sleep(1.5)
        assert client.get("/test/work", params={"n": 2}).status_code == 200
    diagnostics = [
        line
        for line in telemetry_apps.lines()
        if line["logger"].startswith("opentelemetry.")
    ]
    assert diagnostics
    assert all(
        {"event", "level", "logger", "timestamp"} <= line.keys() for line in diagnostics
    )


def test_shutdown_stays_within_the_budget_when_the_destination_hangs(
    launcher, black_hole
):
    defaults = Settings()
    budget = defaults.shutdown_drain_timeout + defaults.shutdown_cleanup_timeout
    launched = launcher(**every_signal(black_hole))
    for _ in range(5):
        assert httpx2.get(f"{launched.url}/healthz").status_code == 200
    time.sleep(1)  # the batch processors are now waiting on the black hole
    started = time.monotonic()
    records = launched.stop()
    assert time.monotonic() - started < budget
    events = [record["event"] for record in records]
    assert "telemetry shutdown ran out of time" in events
    assert "Application shutdown complete." in events


def test_shutdown_warns_when_only_logs_are_exported_to_a_hung_destination(
    launcher, black_hole
):
    defaults = Settings()
    budget = defaults.shutdown_drain_timeout + defaults.shutdown_cleanup_timeout
    launched = launcher(
        OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=f"{black_hole}/v1/logs",
        OTEL_EXPORTER_OTLP_LOGS_TIMEOUT="30",
        OTEL_BLRP_SCHEDULE_DELAY="100",
    )
    for _ in range(5):
        assert httpx2.get(f"{launched.url}/healthz").status_code == 200
    time.sleep(1)  # the log processor is now waiting on the black hole
    started = time.monotonic()
    records = launched.stop()
    assert time.monotonic() - started < budget
    events = [record["event"] for record in records]
    assert "telemetry shutdown ran out of time" in events
