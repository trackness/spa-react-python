import subprocess
import sys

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


def test_invalid_setting_stops_the_launcher_before_serving(launcher_env, tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "app.launcher"],
        cwd=tmp_path,
        env=launcher_env(PORT="eighty"),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0
    assert "port" in result.stderr


def test_one_process_serves_whatever_web_concurrency_says(launcher):
    # Every extra process would start its own scheduler and run every job again.
    launched = launcher(WEB_CONCURRENCY="2")
    assert not [r for r in launched.stop() if "parent process" in r["event"]]
