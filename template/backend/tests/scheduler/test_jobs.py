import threading
import time
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.main import create_app
from app.owners.models import Owner
from app.scheduler import jobs
from app.scheduler.registration import Scheduler, add_job


def noop() -> None:
    pass


def fail() -> None:
    raise RuntimeError("job failed on purpose")


def add_scheduled_owner(
    session_factory: sessionmaker[Session], ran: threading.Event
) -> None:
    with owned_session(session_factory) as session:
        session.add(Owner(name=f"Scheduled {uuid.uuid4()}"))
    ran.set()


def test_a_job_is_registered_with_its_explicit_policy(app):
    with TestClient(app):
        add_job(
            app.state.scheduler,
            noop,
            "cron",
            id="fixture-nightly",
            timezone="Pacific/Auckland",
            max_instances=2,
            misfire_grace_time=300,
            coalesce=False,
            trigger_args={"hour": 2, "minute": 30},
        )
        job = app.state.scheduler.get_job("fixture-nightly")
    assert job is not None
    assert (
        job.trigger.timezone,
        job.max_instances,
        job.misfire_grace_time,
        job.coalesce,
    ) == (ZoneInfo("Pacific/Auckland"), 2, 300, False)
    assert (
        job.next_run_time.tzinfo,
        job.next_run_time.hour,
        job.next_run_time.minute,
    ) == (ZoneInfo("Pacific/Auckland"), 2, 30)
    assert job.name == "noop"


@pytest.mark.parametrize(
    ("trigger_args", "kwargs"),
    [({"seconds": 1, "timezone": "UTC"}, None), ({"seconds": 1}, {"unexpected": 1})],
    ids=["zone-in-trigger-args", "unknown-job-argument"],
)
def test_registration_refuses_arguments_that_would_be_swallowed(
    app, trigger_args, kwargs
):
    with TestClient(app):
        with pytest.raises(TypeError):
            add_job(
                app.state.scheduler,
                noop,
                "interval",
                id="fixture-refused",
                timezone="UTC",
                max_instances=1,
                misfire_grace_time=1,
                coalesce=True,
                trigger_args=trigger_args,
                kwargs=kwargs,
            )
        assert app.state.scheduler.get_job("fixture-refused") is None


@pytest.mark.parametrize(
    ("zone", "error"),
    [("Europe/Londn", ZoneInfoNotFoundError), ("", ValueError)],
    ids=["misspelt", "empty"],
)
def test_a_misspelt_job_zone_is_refused_at_registration(app, zone, error):
    with TestClient(app):
        with pytest.raises(error):
            add_job(
                app.state.scheduler,
                noop,
                "cron",
                id="fixture-misspelt",
                timezone=zone,
                max_instances=1,
                misfire_grace_time=30,
                coalesce=True,
                trigger_args={"hour": 2},
            )
        assert app.state.scheduler.get_job("fixture-misspelt") is None


def test_code_defined_schedules_are_recreated_at_every_startup(
    app, settings, monkeypatch
):
    def register(scheduler: Scheduler, application: FastAPI) -> None:
        add_job(
            scheduler,
            noop,
            "interval",
            id="fixture-code-defined",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={"hours": 1},
        )

    monkeypatch.setattr(jobs, "register_jobs", register)
    with TestClient(app):
        add_job(
            app.state.scheduler,
            noop,
            "interval",
            id="fixture-added-at-run-time",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={"hours": 1},
        )
        assert {job.id for job in app.state.scheduler.get_jobs()} == {
            "fixture-code-defined",
            "fixture-added-at-run-time",
        }
    restarted = create_app(settings)
    with TestClient(restarted):
        assert [job.id for job in restarted.state.scheduler.get_jobs()] == [
            "fixture-code-defined"
        ]
    restarted.state.engine.dispose()


def test_a_run_counts_as_in_flight_until_it_returns(app, wait_for):
    started, release = threading.Event(), threading.Event()

    def hold() -> None:
        started.set()
        release.wait(timeout=5)

    with TestClient(app):
        add_job(
            app.state.scheduler,
            hold,
            "date",
            id="fixture-held",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={},
        )
        assert started.wait(timeout=5)
        assert app.state.scheduler.in_flight == 1
        release.set()
        wait_for(lambda: app.state.scheduler.in_flight == 0)


def test_an_interval_job_writes_through_its_own_session_off_the_event_loop(
    app, sessions
):
    ran = threading.Event()
    with TestClient(app):
        add_job(
            app.state.scheduler,
            add_scheduled_owner,
            "interval",
            id="fixture-writer",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={"seconds": 0.2},
            kwargs={"session_factory": app.state.session_factory, "ran": ran},
        )
        assert ran.wait(timeout=5)
    assert sessions.outcomes
    assert set(sessions.outcomes) == {"commit"}
    assert all(
        any(session is closed for closed in sessions.closed)
        for session in sessions.begun
    )
    assert sessions.on_event_loop == 0
    with owned_session(app.state.session_factory) as session:
        names = session.scalars(select(Owner.name)).all()
    assert names
    assert all(name.startswith("Scheduled ") for name in names)


def test_a_run_that_outlasts_its_interval_has_its_next_run_skipped(app, logs, wait_for):
    active: list[int] = []
    peak: list[int] = []

    def slow() -> None:
        active.append(1)
        peak.append(len(active))
        time.sleep(0.5)
        active.pop()

    def skipped() -> list[dict]:
        return [
            record
            for record in logs()
            if "maximum number of running instances reached" in record["event"]
        ]

    with TestClient(app):
        add_job(
            app.state.scheduler,
            slow,
            "interval",
            id="fixture-slow",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={"seconds": 0.1},
        )
        wait_for(skipped)
    warning = skipped()[0]
    assert (warning["logger"], warning["level"]) == ("apscheduler.scheduler", "warning")
    assert warning["event"].endswith(
        "skipped: maximum number of running instances reached (1)"
    )
    assert max(peak) == 1


def test_a_backlog_of_missed_runs_is_coalesced_into_one(app, wait_for):
    calls = {"coalesced": 0, "each": 0}

    def count(key: str) -> None:
        calls[key] += 1

    with TestClient(app):
        scheduler = app.state.scheduler
        scheduler.pause()
        start = datetime.now(UTC) + timedelta(seconds=0.1)
        for key, coalesce in (("coalesced", True), ("each", False)):
            add_job(
                scheduler,
                count,
                "interval",
                id=f"fixture-{key}",
                timezone="UTC",
                max_instances=1,
                misfire_grace_time=30,
                coalesce=coalesce,
                trigger_args={
                    "seconds": 0.1,
                    "start_date": start,
                    "end_date": start + timedelta(seconds=0.25),
                },
                kwargs={"key": key},
            )
        time.sleep(
            0.6
        )  # the three run times, start to start + 0.2 s, all pass while paused
        assert calls == {"coalesced": 0, "each": 0}
        scheduler.resume()
        wait_for(lambda: calls == {"coalesced": 1, "each": 3})
        assert scheduler.get_jobs() == []


def test_a_run_started_later_than_its_grace_is_logged_as_missed(app, logs, wait_for):
    ran = threading.Event()

    def run() -> None:
        ran.set()

    def missed() -> list[dict]:
        return [record for record in logs() if "was missed by" in record["event"]]

    with TestClient(app):
        add_job(
            app.state.scheduler,
            run,
            "date",
            id="fixture-late",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=1,
            coalesce=True,
            trigger_args={"run_date": datetime.now(UTC) - timedelta(seconds=5)},
        )
        wait_for(missed)
    (warning,) = missed()
    assert (warning["logger"], warning["level"]) == (
        "apscheduler.executors.default",
        "warning",
    )
    assert not ran.is_set()


def test_a_job_that_fails_every_run_logs_each_failure_once_and_stays_scheduled(
    app, logs, wait_for
):
    def errors() -> list[dict]:
        return [record for record in logs() if record["level"] == "error"]

    with TestClient(app):
        add_job(
            app.state.scheduler,
            fail,
            "interval",
            id="fixture-failing",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={"seconds": 0.1},
        )
        wait_for(lambda: len(errors()) >= 2)
        assert app.state.scheduler.get_job("fixture-failing") is not None
        seen = errors()
    assert all(record["logger"] == "apscheduler.executors.default" for record in seen)
    assert all(
        record["event"].startswith('Job "fail (trigger: interval[')
        and record["event"].endswith('" raised an exception')
        for record in seen
    )
    assert all(
        "RuntimeError: job failed on purpose" in record["exception"] for record in seen
    )
