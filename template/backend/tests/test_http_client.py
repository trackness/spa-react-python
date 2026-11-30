import asyncio
import time
from http import HTTPStatus

import httpx2
import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.http_client import HttpClientDep

router = APIRouter()


@router.get("/test/upstream")
async def call_upstream(client: HttpClientDep) -> dict[str, str]:
    response = await client.get("https://upstream.test/resource")
    response.raise_for_status()
    return {"status": "ok"}


def refuse(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("connection refused", request=request)


def stall(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ReadTimeout("upstream too slow", request=request)


def unavailable(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(503)


@pytest.mark.parametrize(
    ("handler", "status"),
    [(refuse, 502), (stall, 504), (unavailable, 502)],
    ids=["connection-failure", "timeout", "upstream-status"],
)
def test_outbound_failures_become_logged_problems(app, logs, handler, status):
    app.include_router(router)
    app.state.http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    with TestClient(app) as client:
        response = client.get("/test/upstream")
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
    }
    (failure,) = [
        record for record in logs() if record["event"] == "outbound request failed"
    ]
    assert "exception" in failure


def test_shared_client_keeps_default_timeouts_and_closes_with_the_lifespan(app):
    shared = app.state.http_client
    assert shared.timeout == httpx2.AsyncClient().timeout
    with TestClient(app):
        assert not shared.is_closed
    assert shared.is_closed


def test_shutdown_records_the_cleanup_deadlines(app):
    with TestClient(app):
        before = time.monotonic()
    after = time.monotonic()
    cleanup = app.state.settings.shutdown_cleanup_timeout
    assert before + cleanup <= app.state.shutdown_deadline <= after + cleanup
    assert app.state.shutdown_deadline - app.state.work_deadline == pytest.approx(5)


def test_deadlines_are_recorded_when_the_serving_phase_fails(app):
    async def serve_and_fail() -> None:
        async with app.router.lifespan_context(app):
            raise RuntimeError("serving failed")

    before = time.monotonic()
    with pytest.raises(RuntimeError, match="serving failed"):
        asyncio.run(serve_and_fail())
    after = time.monotonic()
    cleanup = app.state.settings.shutdown_cleanup_timeout
    assert before + cleanup <= app.state.shutdown_deadline <= after + cleanup
    assert app.state.shutdown_deadline - app.state.work_deadline == pytest.approx(5)
    assert app.state.http_client.is_closed


def test_deadlines_are_recorded_when_startup_fails(app):
    class FailsToStart:
        async def __aenter__(self) -> None:
            raise RuntimeError("client failed to start")

        async def __aexit__(self, *exc_info: object) -> None:
            return None

    async def start() -> None:
        async with app.router.lifespan_context(app):
            pass

    app.state.http_client = FailsToStart()
    before = time.monotonic()
    with pytest.raises(RuntimeError, match="client failed to start"):
        asyncio.run(start())
    after = time.monotonic()
    cleanup = app.state.settings.shutdown_cleanup_timeout
    assert before + cleanup <= app.state.shutdown_deadline <= after + cleanup
    assert app.state.shutdown_deadline - app.state.work_deadline == pytest.approx(5)
