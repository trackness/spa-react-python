import threading
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.scheduler import jobs


def test_the_registered_jobs_run_on_one_scheduler_that_stops_with_the_application(
    app, logs, monkeypatch
):
    ran = threading.Event()
    monkeypatch.setattr(
        jobs, "register_jobs", lambda scheduler, app: scheduler.add_job(ran.set)
    )
    with TestClient(app):
        assert ran.wait(timeout=5)
        assert app.state.scheduler.running
    assert not app.state.scheduler.running
    assert [r["event"] for r in logs()].count("scheduler started") == 1


def test_a_run_a_few_seconds_late_still_happens(app):
    ran = threading.Event()
    with TestClient(app):
        late = datetime.now(UTC) - timedelta(seconds=5)
        app.state.scheduler.add_job(ran.set, "date", run_date=late)
        assert ran.wait(timeout=5)
