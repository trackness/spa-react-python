import copy
import logging
import sys

import structlog
from opentelemetry import trace
from opentelemetry.instrumentation.utils import is_instrumentation_enabled
from starlette.types import ASGIApp, Receive, Scope, Send
from structlog.typing import EventDict, WrappedLogger

# The OTLP record carries the trace natively; structlog's own keys are not fields.
DROPPED_ATTRIBUTES = (
    "otelTraceID",
    "otelSpanID",
    "otelTraceSampled",
    "otelServiceName",
    "_logger",
    "_name",
)
NOT_ATTRIBUTES = frozenset(
    {
        "event",
        "level",
        "logger",
        "timestamp",
        "trace_id",
        "span_id",
        "trace_flags",
        "exc_info",
        "stack_info",
    }
)
RECORD_ATTRIBUTES = frozenset({*vars(logging.makeLogRecord({})), "message", "asctime"})


def add_trace_context(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event_dict["trace_id"] = format(context.trace_id, "032x")
        event_dict["span_id"] = format(context.span_id, "016x")
        # The W3C flags byte; the instrumentation's otelTraceSampled is only a boolean.
        event_dict["trace_flags"] = format(context.trace_flags, "02x")
    return event_dict


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            structlog.contextvars.clear_contextvars()
        await self.app(scope, receive, send)


def otlp_record(record: logging.LogRecord) -> bool | logging.LogRecord:
    # The SDK's batch processors export with instrumentation suppressed.
    if (
        record.name == "opentelemetry"
        or record.name.startswith("opentelemetry.")
        or not is_instrumentation_enabled()
    ):
        return False
    # A logging mistake drops the OTLP copy: raising here would reach the code that logged.
    try:
        exported = copy.copy(record)
        for name in DROPPED_ATTRIBUTES:
            vars(exported).pop(name, None)
        # wrap_for_formatter's _logger marks a structlog event; a library may log a plain dict.
        if isinstance(event := record.msg, dict) and hasattr(record, "_logger"):
            # structlog leaves out the key when a call passes no event.
            exported.msg = str(event.get("event", ""))
            exc_info = event.get("exc_info")
            if isinstance(exc_info, BaseException):
                exported.exc_info = (type(exc_info), exc_info, exc_info.__traceback__)
            elif isinstance(exc_info, tuple):
                exported.exc_info = exc_info
            elif exc_info:
                exported.exc_info = sys.exc_info()
            for key, value in event.items():
                if key not in NOT_ATTRIBUTES:
                    setattr(
                        exported,
                        f"structlog.{key}" if key in RECORD_ATTRIBUTES else key,
                        value
                        if isinstance(value, str | bool | int | float)
                        else str(value),
                    )
        # Resolved here because the handler's own getMessage() runs outside any try.
        exported.msg, exported.args = exported.getMessage(), ()
    except Exception:  # noqa: BLE001 - logging the failure would send it back through this handler.
        return False
    return exported
