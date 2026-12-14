"""OpenTelemetry, set up as FastAPI documents: https://fastapi.tiangolo.com/advanced/opentelemetry/.

FastAPI records requests and adds an OTLP exporter for each signal that the standard OTEL_*
variables name an endpoint for. This adds what it leaves to the application.
"""

import logging
import os

import httpx2
from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry.context import Context
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.httpx import HTTPX2ClientInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import Span, SpanProcessor, TracerProvider
from prometheus_client import make_asgi_app
from sqlalchemy import Engine

from app.logging import redact_query, redact_url
from app.problems import skip_logged_exception
from app.project import PROJECT_SLUG

URL_ATTRIBUTES = {
    "url.query": redact_query,
    "url.path": redact_url,
    "url.full": redact_url,
    # The older name of url.full, which OTEL_SEMCONV_STABILITY_OPT_IN can bring back.
    "http.url": redact_url,
}


class UrlRedactor(SpanProcessor):
    """Keep sign-in codes and tokens from leaving the server: the libraries redact only the keys of signed URLs."""

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        for name, redact in URL_ATTRIBUTES.items():
            if value := (span.attributes or {}).get(name):
                span.set_attribute(name, redact(str(value)))


def add_telemetry(
    app: FastAPI, engines: list[Engine], http_client: httpx2.AsyncClient
) -> None:
    # First in the list, so a service.name there wins, and OTEL_SERVICE_NAME wins over both.
    attributes = os.environ.get("OTEL_RESOURCE_ATTRIBUTES")
    os.environ["OTEL_RESOURCE_ATTRIBUTES"] = ",".join(
        filter(None, [f"service.name={PROJECT_SLUG}", attributes])
    )

    # The current attribute names, such as db.query.text; the instrumentations default to deprecated ones.
    os.environ.setdefault("OTEL_SEMCONV_STABILITY_OPT_IN", "http,database")
    # At shutdown every export to a Collector that hangs waits this long, one after the other.
    os.environ.setdefault("OTEL_EXPORTER_OTLP_TIMEOUT", "3")

    # Without a provider a request has no trace ID, and the log needs one even when nothing is exported.
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(UrlRedactor())
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(MeterProvider(metric_readers=[PrometheusMetricReader()]))
    app.mount("/metrics", make_asgi_app())

    LoggingInstrumentor().instrument(inject_trace_context=True)
    # FastAPI exports unhandled exceptions itself. Its "logs" setting would also turn off the log exporter.
    for handler in logging.getLogger().handlers:
        if isinstance(handler, LoggingHandler):
            handler.addFilter(skip_logged_exception)
    SQLAlchemyInstrumentor().instrument(engines=engines)
    HTTPX2ClientInstrumentor.instrument_client(http_client)
