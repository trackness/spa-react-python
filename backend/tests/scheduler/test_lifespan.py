import asyncio
import threading
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.scheduler import jobs
from app.scheduler.lifespan import scheduler_lifespan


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


def test_a_feature_that_fails_to_start_after_the_scheduler_shows_its_own_error(app):
    @asynccontextmanager
    async def feature():
        raise RuntimeError("feature failed to start")
        yield

    async def start() -> None:
        async with scheduler_lifespan(app), feature():
            pass

    with pytest.raises(RuntimeError, match="feature failed to start"):
        asyncio.run(start())
    assert not app.state.scheduler.running
