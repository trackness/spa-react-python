import asyncio
import threading
import time
from datetime import UTC, datetime, timedelta

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.owners.models import Owner


def test_runs_in_progress_finish_with_the_database_and_the_http_client(app):
    app.state.http_client = httpx2.AsyncClient(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(204))
    )
    started = threading.Barrier(3)
    statuses: list[int] = []

    def write() -> None:
        started.wait(timeout=5)
        time.sleep(0.5)
        with app.state.session_factory.begin() as session:
            session.add(Owner(name="Finished in progress"))

    async def call() -> None:
        await asyncio.to_thread(started.wait, 5)
        await asyncio.sleep(0.5)
        response = await app.state.http_client.get("https://upstream.test/")
        statuses.append(response.status_code)

    with TestClient(app):
        app.state.scheduler.add_job(write)
        app.state.scheduler.add_job(call)
        started.wait(timeout=5)
    with app.state.session_factory() as session:
        assert session.scalars(select(Owner.name)).all() == ["Finished in progress"]
    assert statuses == [204]


def test_no_run_starts_once_shutdown_begins(app):
    starts: list[float] = []
    running = threading.Event()

    def busy() -> None:
        starts.append(time.monotonic())
        running.set()
        time.sleep(0.3)

    with TestClient(app):
        app.state.scheduler.add_job(busy, "interval", seconds=0.1, max_instances=3)
        assert running.wait(timeout=5)
        stopping = time.monotonic()
    # Runs that kept starting would do so until the limit, 15 s.
    assert all(start < stopping + 1 for start in starts)


def test_failed_and_missed_runs_do_not_delay_the_shutdown(app, logs):
    def fail() -> None:
        raise RuntimeError("job failed on purpose")

    def logged(text: str) -> bool:
        return any(text in record["event"] for record in logs())

    with TestClient(app):
        too_late = datetime.now(UTC) - timedelta(hours=1)
        app.state.scheduler.add_job(fail)
        app.state.scheduler.add_job(fail, "date", run_date=too_late)
        waited = time.monotonic() + 5
        while not (logged("raised an exception") and logged("was missed by")):
            assert time.monotonic() < waited
            time.sleep(0.02)
        stopping = time.monotonic()
    assert time.monotonic() - stopping < 5


def test_a_run_over_the_limit_is_cancelled_and_cleans_up_before_the_client_closes(
    app, logs
):
    app.state.settings.shutdown_cleanup_timeout = 1
    started = threading.Event()
    client_closed: list[bool] = []

    async def block() -> None:
        started.set()
        try:
            await asyncio.sleep(60)
        finally:
            await asyncio.sleep(0.1)
            client_closed.append(app.state.http_client.is_closed)

    with TestClient(app):
        app.state.scheduler.add_job(block)
        assert started.wait(timeout=5)
        stopping = time.monotonic()
    assert 1 <= time.monotonic() - stopping < 5
    assert client_closed == [False]
    (error,) = [record for record in logs() if record["level"] == "error"]
    assert "CancelledError" in error["exception"]
