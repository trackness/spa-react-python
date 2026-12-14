import time

import httpx2
import pytest
import structlog
from fastapi import APIRouter, Request
from fastapi.testclient import TestClient
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.proto.trace.v1.trace_pb2 import Span
from sqlalchemy import text
from starlette.types import ASGIApp

from app.project import PROJECT_SLUG

router = APIRouter()


@router.get("/test/traced")
async def traced(request: Request) -> dict[str, str]:
    with request.app.state.engine.connect() as connection:
        connection.execute(text("select 1"))
    with request.app.state.read_engine.connect() as connection:
        connection.execute(text("select 2"))
    await request.app.state.http_client.get(request.app.state.test_upstream)
    return {}


def test_without_a_destination_nothing_exports(app, client):
    assert client.get("/healthz").status_code == 200
    assert app.state.telemetry.exporting == frozenset()


def test_the_launcher_starts_and_stops_with_no_destination(launcher):
    launched = launcher()
    assert httpx2.get(f"{launched.url}/healthz").status_code == 200
    assert not [
        record
        for record in launched.stop()
        if record["logger"].startswith("opentelemetry")
    ]


def test_a_request_trace_covers_fastapi_sqlalchemy_and_httpx2(
    telemetry_apps, otlp_receiver, upstream
):
    app = telemetry_apps.build(router, **otlp_receiver.env("traces"))
    app.state.test_upstream = f"{upstream.url}/resource"
    with TestClient(app) as client:
        assert client.get("/test/traced").status_code == 200
    spans = otlp_receiver.spans()
    (server,) = [span for span in spans if span.kind == Span.SPAN_KIND_SERVER]
    # SQLAlchemy's spans are CLIENT spans too; only the outbound request carries a URL.
    (outbound,) = [
        span
        for span in spans
        if span.kind == Span.SPAN_KIND_CLIENT
        and "url.full" in otlp_receiver.attributes(span.attributes)
    ]
    # A statement's span is named with its operation and the database file: "select <path>".
    names = {span.name for span in spans}
    assert "connect" in names
    statements = {
        otlp_receiver.attributes(span.attributes).get("db.statement") for span in spans
    }
    assert {"select 1", "select 2"} <= statements
    assert {span.trace_id for span in spans} == {server.trace_id}
    (headers,) = upstream.headers
    assert headers["traceparent"].split("-")[1:3] == [
        server.trace_id.hex(),
        outbound.span_id.hex(),
    ]
    assert otlp_receiver.paths() == {"/v1/traces"}
    resource = otlp_receiver.requests[0].message.resource_spans[0].resource
    assert otlp_receiver.attributes(resource.attributes)["service.name"] == PROJECT_SLUG


def test_headers_and_a_base_endpoint_with_a_trailing_slash(
    telemetry_apps, otlp_receiver
):
    app = telemetry_apps.build(
        OTEL_EXPORTER_OTLP_ENDPOINT=f"{otlp_receiver.url}/",
        OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer%20secret-token",
        OTEL_METRICS_EXPORTER="none",
        OTEL_LOGS_EXPORTER="none",
    )
    with TestClient(app) as client:
        client.get("/healthz")
    assert otlp_receiver.paths() == {"/v1/traces"}
    assert {request.headers["authorization"] for request in otlp_receiver.requests} == {
        "Bearer secret-token"
    }


def test_span_urls_never_carry_sensitive_parameters(
    telemetry_apps, otlp_receiver, upstream
):
    app = telemetry_apps.build(router, **otlp_receiver.env("traces"))
    app.state.test_upstream = f"{upstream.url}/token?code=SENTINEL-UPSTREAM&client_secret=SENTINEL-SECRET&keep=1"
    with TestClient(app) as client:
        client.get(
            "/test/traced",
            params={"code": "SENTINEL-CODE", "state": "SENTINEL-STATE", "keep": "yes"},
        )
    spans = otlp_receiver.spans()
    attributes = [otlp_receiver.attributes(span.attributes) for span in spans]
    assert not any("http.url" in attrs for attrs in attributes)
    (server,) = [span for span in spans if span.kind == Span.SPAN_KIND_SERVER]
    assert (
        otlp_receiver.attributes(server.attributes)["url.query"]
        == "code=REDACTED&state=REDACTED&keep=yes"
    )
    assert any(
        str(attrs.get("url.full")).endswith(
            "/token?code=REDACTED&client_secret=REDACTED&keep=1"
        )
        for attrs in attributes
    )
    assert not any(
        b"SENTINEL" in request.message.SerializeToString()
        for request in otlp_receiver.requests
    )


def test_an_encoded_query_in_the_path_is_redacted_and_other_paths_are_not(
    telemetry_apps, otlp_receiver
):
    app = telemetry_apps.build(router, **otlp_receiver.env("traces"))
    with TestClient(app) as client:
        client.get("/nope%3Faccess_token=SENTINEL-PATH")
        client.get("/caf%C3%A9/a%20b%25")
    paths = [
        otlp_receiver.attributes(span.attributes).get("url.path")
        for span in otlp_receiver.spans()
        if span.kind == Span.SPAN_KIND_SERVER
    ]
    assert "/nope?access_token=REDACTED" in paths
    assert "/café/a b%" in paths
    assert not any(
        b"SENTINEL" in request.message.SerializeToString()
        for request in otlp_receiver.requests
    )


def test_flushing_into_a_hung_destination_stops_at_the_telemetry_reserve(
    telemetry_apps, black_hole
):
    app = telemetry_apps.build(
        OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=f"{black_hole}/v1/traces",
        OTEL_EXPORTER_OTLP_TRACES_TIMEOUT="30",
    )
    with structlog.testing.capture_logs() as captured:
        with TestClient(app) as client:
            client.get("/healthz")
            started = time.monotonic()
        stopped = time.monotonic() - started
    assert stopped < 6
    assert any(
        entry["event"] == "telemetry shutdown ran out of time" for entry in captured
    )


def test_the_providers_still_flush_when_a_middleware_cannot_be_rebuilt(
    telemetry_apps, otlp_receiver
):
    app = telemetry_apps.build(**otlp_receiver.env("traces"))
    built: list[ASGIApp] = []

    # Uninstrumenting FastAPI rebuilds the middleware stack, so this raises at shutdown.
    def build_once(inner: ASGIApp) -> ASGIApp:
        if built:
            raise RuntimeError("built twice")
        built.append(inner)
        return inner

    app.add_middleware(build_once)
    with pytest.raises(RuntimeError, match="built twice"), TestClient(app) as client:
        client.get("/healthz")
    # The failed step left OpenTelemetry's BackgroundTask patch for the next application.
    built.clear()
    FastAPIInstrumentor.uninstrument_app(app)
    assert otlp_receiver.paths() == {"/v1/traces"}
