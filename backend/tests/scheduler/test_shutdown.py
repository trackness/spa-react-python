import asyncio
import threading
import time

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


def test_a_run_over_the_limit_is_cancelled_and_logged(app, logs):
    app.state.settings.shutdown_cleanup_timeout = 1
    started = threading.Event()

    async def block() -> None:
        started.set()
        await asyncio.sleep(60)

    with TestClient(app):
        app.state.scheduler.add_job(block)
        assert started.wait(timeout=5)
        stopping = time.monotonic()
    assert 1 <= time.monotonic() - stopping < 5
    (error,) = [record for record in logs() if record["level"] == "error"]
    assert "CancelledError" in error["exception"]
