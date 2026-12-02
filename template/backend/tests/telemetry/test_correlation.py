import asyncio
import time
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor

import structlog
from fastapi import APIRouter, Request, Response
from fastapi.testclient import TestClient
from opentelemetry import trace

router = APIRouter()
log = structlog.get_logger("tests.correlation")


def current() -> dict[str, str]:
    context = trace.get_current_span().get_span_context()
    return {
        "trace_id": format(context.trace_id, "032x"),
        "span_id": format(context.span_id, "016x"),
    }


@router.get("/test/sync")
def sync_route(marker: str) -> dict[str, str]:
    structlog.contextvars.bind_contextvars(marker=marker)
    log.info("first")
    time.sleep(0.01)
    log.info("second")
    return current()


@router.get("/test/async")
async def async_route(marker: str) -> dict[str, str]:
    structlog.contextvars.bind_contextvars(marker=marker)
    log.info("first")
    await asyncio.sleep(0.01)
    log.info("second")
    return current()


@router.get("/test/plain")
async def plain_route() -> dict[str, str]:
    log.info("plain")
    return {}


async def bind_tenant(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    structlog.contextvars.bind_contextvars(tenant="t1")
    return await call_next(request)


def test_concurrent_requests_keep_their_own_trace_and_context(
    telemetry_apps, otlp_receiver
):
    app = telemetry_apps.build(router, **otlp_receiver.env("logs"))
    app.middleware("http")(bind_tenant)
    with TestClient(app) as client, ThreadPoolExecutor(16) as pool:
        responses = list(
            pool.map(
                lambda i: (
                    f"m{i}",
                    client.get(
                        f"/test/{'sync' if i % 2 else 'async'}",
                        params={"marker": f"m{i}"},
                    ).json(),
                ),
                range(50),
            )
        )
        with structlog.contextvars.bound_contextvars(caller="outside"):
            client.get("/test/plain")
    lines = telemetry_apps.lines()
    exported = [record for _, record in otlp_receiver.log_records()]
    for marker, ids in responses:
        mine = [line for line in lines if line.get("marker") == marker]
        assert [line["event"] for line in mine] == ["first", "second"]
        assert all(line.get("tenant") == "t1" for line in mine)
        assert all(
            (line["trace_id"], line["span_id"]) == (ids["trace_id"], ids["span_id"])
            for line in mine
        )
        assert all(len(line["trace_flags"]) == 2 for line in mine)
        records = [
            record
            for record in exported
            if otlp_receiver.attributes(record.attributes).get("marker") == marker
        ]
        assert [
            (record.trace_id.hex(), record.span_id.hex()) for record in records
        ] == [(ids["trace_id"], ids["span_id"])] * 2
    assert len({ids["trace_id"] for _, ids in responses}) == 50
    (plain,) = [line for line in lines if line["event"] == "plain"]
    assert "marker" not in plain
    assert "caller" not in plain
