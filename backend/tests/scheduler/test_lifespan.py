from zoneinfo import ZoneInfo

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.scheduler.settings import SchedulerSettings


def test_the_lifespan_runs_one_scheduler_that_stops_with_it(app, logs):
    with TestClient(app):
        scheduler = app.state.scheduler
        assert isinstance(scheduler, AsyncIOScheduler)
        assert scheduler.running
        assert scheduler.get_jobs() == []  # the baseline declares no job
    assert not scheduler.running
    events = [
        (record["event"], record.get("jobs"))
        for record in logs()
        if record["logger"] == "app.scheduler.lifespan"
    ]
    assert events == [("scheduler started", []), ("scheduler stopped", None)]


def test_the_scheduler_zone_defaults_to_utc_and_follows_scheduler_timezone(
    settings, monkeypatch
):
    assert SchedulerSettings().timezone == ZoneInfo("UTC")
    monkeypatch.setenv("SCHEDULER_TIMEZONE", "Europe/London")
    app = create_app(settings)
    with TestClient(app):
        assert app.state.scheduler.timezone == ZoneInfo("Europe/London")
    app.state.engine.dispose()
    app.state.read_engine.dispose()


def test_an_unknown_zone_stops_create_app(settings, monkeypatch):
    monkeypatch.setenv("SCHEDULER_TIMEZONE", "Europe/Londn")
    with pytest.raises(ValidationError, match="timezone"):
        create_app(settings)
