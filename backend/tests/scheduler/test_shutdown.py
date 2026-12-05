import asyncio
import threading
import time
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.main import TELEMETRY_RESERVE
from app.owners.models import Owner
from app.scheduler.registration import add_job


def add_owner(session_factory: sessionmaker[Session], name: str) -> None:
    with owned_session(session_factory) as session:
        session.add(Owner(name=name))


def add_owner_slowly(
    session_factory: sessionmaker[Session], started: threading.Event, name: str
) -> None:
    started.set()
    time.sleep(0.5)
    add_owner(session_factory, name)


async def add_owner_slowly_async(
    session_factory: sessionmaker[Session], started: threading.Event, name: str
) -> None:
    started.set()
    await asyncio.sleep(0.5)
    await asyncio.to_thread(add_owner, session_factory, name)


def block(started: threading.Event) -> None:
    started.set()
    time.sleep(2)


async def block_async(started: threading.Event) -> None:
    started.set()
    await asyncio.sleep(60)


def test_no_run_starts_once_shutdown_begins(app, wait_for):
    starts: list[float] = []

    def busy() -> None:
        starts.append(time.monotonic())
        time.sleep(0.3)

    with TestClient(app):
        add_job(
            app.state.scheduler,
            busy,
            "interval",
            id="fixture-busy",
            timezone="UTC",
            max_instances=3,
            misfire_grace_time=30,
            coalesce=False,
            trigger_args={"seconds": 0.1},
        )
        wait_for(lambda: len(starts) >= 2)
    shutdown_began = (
        app.state.shutdown_deadline - app.state.settings.shutdown_cleanup_timeout
    )
    assert all(start < shutdown_began for start in starts)


@pytest.mark.parametrize(
    "job", [add_owner_slowly, add_owner_slowly_async], ids=["def", "async-def"]
)
def test_a_run_in_flight_at_shutdown_completes_and_commits_before_the_deadline(
    app, logs, job
):
    started = threading.Event()
    with TestClient(app):
        add_job(
            app.state.scheduler,
            job,
            "date",
            id="fixture-in-flight",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={},
            kwargs={
                "session_factory": app.state.session_factory,
                "started": started,
                "name": "Finished in flight",
            },
        )
        assert started.wait(timeout=5)
    assert time.monotonic() < app.state.work_deadline
    with owned_session(app.state.session_factory) as session:
        assert session.scalars(select(Owner.name)).all() == ["Finished in flight"]
    (stopped,) = [record for record in logs() if record["event"] == "scheduler stopped"]
    assert stopped["level"] == "info"
    assert "in_flight" not in stopped
    assert [record for record in logs() if record["level"] == "error"] == []


@pytest.mark.parametrize("job", [block, block_async], ids=["def", "async-def"])
def test_a_run_longer_than_the_budget_lets_shutdown_return_at_the_deadline(
    app, logs, job
):
    app.state.settings.shutdown_cleanup_timeout = (
        int(TELEMETRY_RESERVE) + 1
    )  # whole seconds; the work deadline falls 1 s after shutdown begins
    started = threading.Event()
    with TestClient(app):
        add_job(
            app.state.scheduler,
            job,
            "date",
            id="fixture-too-long",
            timezone="UTC",
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
            trigger_args={},
            kwargs={"started": started},
        )
        assert started.wait(timeout=5)
        stopping = time.time()
    (stopped,) = [record for record in logs() if record["event"] == "scheduler stopped"]
    assert (stopped["level"], stopped["in_flight"]) == ("warning", 1)
    assert 1 <= datetime.fromisoformat(stopped["timestamp"]).timestamp() - stopping < 2
    assert not app.state.scheduler.running
    records = logs()
    errors = [
        i
        for i, r in enumerate(records)
        if r["logger"] == "apscheduler.executors.default" and r["level"] == "error"
    ]
    assert errors[0] < [r["event"] for r in records].index("scheduler stopped")
