import logging
import threading
import time
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import httpx2
import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPX2ClientInstrumentor, RequestInfo
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CollectorRegistry, make_asgi_app
from sqlalchemy import Engine

from app.logging import redact_query, redact_url
from app.telemetry.logging import otlp_record
from app.telemetry.routes import router
from app.telemetry.settings import TelemetrySettings

logger = structlog.get_logger(__name__)

URL_ATTRIBUTES = ("http.url", "url.full", "http.target")


@dataclass
class Telemetry:
    settings: TelemetrySettings
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    logger_provider: LoggerProvider
    engines: list[Engine]
    http_client: httpx2.AsyncClient
    exporting: frozenset[str]
    log_handler: logging.Handler | None = None


def redact_span_urls(span: trace.Span) -> None:
    if not isinstance(span, ReadableSpan) or not span.attributes:
        return
    for name, value in dict(span.attributes).items():
        if name in URL_ATTRIBUTES:
            span.set_attribute(name, redact_url(str(value)))
        elif name == "url.query":
            span.set_attribute(name, redact_query(str(value)))


def server_request_hook(span: trace.Span, scope: dict[str, Any]) -> None:
    # OpenTelemetry's middleware is the outermost, so this runs before any application middleware binds.
    structlog.contextvars.clear_contextvars()
    redact_span_urls(span)


async def client_request_hook(span: trace.Span, request: RequestInfo) -> None:
    redact_span_urls(span)


def setup_telemetry(
    app: FastAPI,
    settings: TelemetrySettings,
    engines: list[Engine],
    http_client: httpx2.AsyncClient,
) -> None:
    resource = Resource.create({"service.name": settings.service_name})
    # The lifespan owns a bounded shutdown; the SDK's atexit one waits 30 s per processor.
    tracer_provider = TracerProvider(resource=resource, shutdown_on_exit=False)
    exporting: set[str] = set()
    if settings.otlp_active("traces"):
        tracer_provider.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(timeout=settings.otlp_timeout("traces"))
            )
        )
        exporting.add("traces")
    readers: list[MetricReader] = []
    if settings.otlp_active("metrics"):
        readers.append(
            PeriodicExportingMetricReader(
                OTLPMetricExporter(timeout=settings.otlp_timeout("metrics"))
            )
        )
        exporting.add("metrics")
    if settings.prometheus_active:
        # One registry per application, so the many applications a test run builds share no collectors.
        registry = CollectorRegistry()
        readers.append(PrometheusMetricReader(registry=registry))
        # The documented add_route is rejected by the current prometheus-client: this serves /metrics/
        # and redirects /metrics to it. The exporter supports one process only.
        app.mount("/metrics", make_asgi_app(registry=registry))
        exporting.add("prometheus")
    meter_provider = MeterProvider(
        resource=resource, metric_readers=readers, shutdown_on_exit=False
    )
    logger_provider = LoggerProvider(resource=resource, shutdown_on_exit=False)
    log_handler = None
    if settings.otlp_active("logs"):
        logger_provider.add_log_record_processor(
            BatchLogRecordProcessor(
                OTLPLogExporter(timeout=settings.otlp_timeout("logs"))
            )
        )
        exporting.add("logs")
        log_handler = LoggingHandler(logger_provider=logger_provider)
        log_handler.set_name("otlp")
        log_handler.addFilter(otlp_record)
    app.include_router(router)
    # Patches build_middleware_stack, so it must run before the application starts.
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        server_request_hook=server_request_hook,
    )
    HTTPX2ClientInstrumentor.instrument_client(
        http_client,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        request_hook=client_request_hook,
    )
    app.state.telemetry = Telemetry(
        settings,
        tracer_provider,
        meter_provider,
        logger_provider,
        engines,
        http_client,
        frozenset(exporting),
        log_handler,
    )


def shutdown_providers(
    providers: Sequence[TracerProvider | MeterProvider | LoggerProvider],
    deadline: float,
) -> None:
    def shut_down(provider: TracerProvider | MeterProvider | LoggerProvider) -> None:
        try:
            if isinstance(provider, MeterProvider):
                provider.shutdown(
                    timeout_millis=max(deadline - time.monotonic(), 0) * 1000
                )
            else:
                provider.shutdown()  # flushes; takes no timeout, so the join below bounds it
        except Exception:
            logger.exception("telemetry shutdown failed")

    workers = [
        threading.Thread(target=shut_down, args=(provider,), daemon=True)
        for provider in providers
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(max(deadline - time.monotonic(), 0))
    if unfinished := sum(worker.is_alive() for worker in workers):
        logger.warning("telemetry shutdown ran out of time", unfinished=unfinished)


@contextmanager
def telemetry_lifespan(app: FastAPI) -> Generator[None]:
    telemetry: Telemetry = app.state.telemetry
    # A process-wide singleton, so it is paired with the one running application, not create_app.
    # skip_dep_check goes once a release declares support for SQLAlchemy 2.1.
    SQLAlchemyInstrumentor().instrument(
        engines=telemetry.engines,
        tracer_provider=telemetry.tracer_provider,
        meter_provider=telemetry.meter_provider,
        skip_dep_check=True,
    )
    # Without enable_log_auto_instrumentation=False it adds a second root handler for the global provider.
    LoggingInstrumentor().instrument(
        tracer_provider=telemetry.tracer_provider,
        inject_trace_context=True,
        enable_log_auto_instrumentation=False,
    )
    root = logging.getLogger()
    if telemetry.log_handler is not None:
        root.addHandler(telemetry.log_handler)
    try:
        yield
    finally:
        try:
            if telemetry.log_handler is not None:
                root.removeHandler(telemetry.log_handler)
            LoggingInstrumentor().uninstrument()
            SQLAlchemyInstrumentor().uninstrument()
            HTTPX2ClientInstrumentor.uninstrument_client(telemetry.http_client)
            # Rebuilds the middleware stack, so an application middleware can raise here.
            FastAPIInstrumentor.uninstrument_app(app)
        finally:
            deadline = min(
                app.state.shutdown_deadline,
                time.monotonic()
                + app.state.shutdown_deadline
                - app.state.work_deadline,
            )
            shutdown_providers(
                [
                    telemetry.tracer_provider,
                    telemetry.meter_provider,
                    telemetry.logger_provider,
                ],
                deadline,
            )
