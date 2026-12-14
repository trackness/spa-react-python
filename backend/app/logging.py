import logging
import sys
from typing import TextIO
from urllib.parse import unquote_plus

import structlog
from structlog.typing import EventDict, WrappedLogger

SENSITIVE_QUERY_PARAMETERS = frozenset(
    {
        "code",
        "state",
        "session_state",
        "id_token",
        "access_token",
        "refresh_token",
        "client_secret",
        # The keys of signed URLs that OpenTelemetry's HTTP conventions list.
        "AWSAccessKeyId",
        "Signature",
        "X-Amz-Credential",
        "X-Amz-Security-Token",
        "X-Amz-Signature",
        "X-Goog-Signature",
        "sig",
    }
)


def redact_query(query: str) -> str:
    parts = []
    for part in query.split("&"):
        key, separator, _ = part.partition("=")
        if separator and unquote_plus(key) in SENSITIVE_QUERY_PARAMETERS:
            part = f"{key}=REDACTED"
        parts.append(part)
    return "&".join(parts)


def redact_url(url: str) -> str:
    path, separator, query = url.partition("?")
    return path + separator + redact_query(query)


def _redact_argument(record: logging.LogRecord, index: int) -> bool:
    # Another record shape passes through: an exception here would reach the code that logged.
    if isinstance(record.args, tuple) and len(record.args) > index:
        args = list(record.args)
        args[index] = redact_url(str(args[index]))
        record.args = tuple(args)
    return True


def _redact_access_path(record: logging.LogRecord) -> bool:
    return _redact_argument(record, 2)


def _redact_request_url(record: logging.LogRecord) -> bool:
    return _redact_argument(record, 1)


# `exc_info` and `stack_info` are arguments of every logging call, not fields.
RECORD_ATTRIBUTES = {*vars(logging.makeLogRecord({})), "message", "asctime"} - {
    "exc_info",
    "stack_info",
}


def rename_record_attributes(
    _: WrappedLogger, __: str, event_dict: EventDict
) -> EventDict:
    """Let a field be called `name` or `filename`, as `name_`: `logging` raises KeyError for one its records already have."""
    return {
        f"{key}_" if key in RECORD_ATTRIBUTES else key: value
        for key, value in event_dict.items()
    }


def configure_logging(level: str, stream: TextIO | None = None) -> None:
    """Pass structlog's events to `logging` as ordinary records, so every handler, OpenTelemetry's included, sees one kind."""
    stream = stream if stream is not None else sys.stdout
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.PositionalArgumentsFormatter(),
            rename_record_attributes,
            structlog.stdlib.render_to_log_kwargs,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    renderers = (
        [structlog.dev.ConsoleRenderer()]
        if stream.isatty()
        else [structlog.processors.format_exc_info, structlog.processors.JSONRenderer()]
    )
    handler = logging.StreamHandler(stream)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[
                structlog.contextvars.merge_contextvars,
                structlog.stdlib.ExtraAdder(),
                structlog.stdlib.add_log_level,
                structlog.stdlib.add_logger_name,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
            ],
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *renderers,
            ],
        )
    )
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    logging.getLogger("uvicorn.access").addFilter(_redact_access_path)
    logging.getLogger("httpx2").addFilter(_redact_request_url)
