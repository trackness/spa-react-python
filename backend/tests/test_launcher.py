import time

import httpx2

LOG_KEYS = {"event", "level", "logger", "timestamp"}


def test_reload_mode_serves_requests(launcher):
    launched = launcher("--reload")
    response = httpx2.get(f"{launched.url}/healthz")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})
    assert any(record["logger"] == "uvicorn.access" for record in launched.stop())


def test_server_log_lines_share_the_application_shape(launcher):
    launched = launcher()
    httpx2.get(f"{launched.url}/healthz")
    records = launched.stop()
    assert {"uvicorn.access", "uvicorn.error"} <= {
        record["logger"] for record in records
    }
    assert all(LOG_KEYS <= record.keys() for record in records)


def test_invalid_setting_stops_the_launcher_before_serving(run_module):
    result = run_module("app.launcher", PORT="eighty")
    assert result.returncode != 0
    assert b"port" in result.stderr


def test_one_process_serves_whatever_web_concurrency_says(launcher):
    # Every extra process would start its own scheduler and run every job again.
    launched = launcher(WEB_CONCURRENCY="2")
    # The launcher returns once the first process answers; a second one starts
    # within 0.2 s of it, 1 s of margin on a loaded machine.
    time.sleep(1)
    started = [r for r in launched.stop() if r["event"] == "scheduler started"]
    assert len(started) == 1
