import logging
import sys
from collections.abc import Sequence
from typing import TextIO
from urllib.parse import unquote_plus

import structlog
from structlog.typing import Processor

HANDLER_NAME = "app"
SENSITIVE_QUERY_PARAMETERS = frozenset(
    {
        "code",
        "state",
        "session_state",
        "id_token",
        "access_token",
        "refresh_token",
        "client_secret",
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


def configure_logging(
    level: str,
    stream: TextIO | None = None,
    *,
    processors: Sequence[Processor] = (),
) -> None:
    stream = stream if stream is not None else sys.stdout
    shared = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        *processors,
    ]
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            structlog.stdlib.PositionalArgumentsFormatter(),
            # Not in shared: a library record already carries its stack, and this would add the formatter's own frames.
            structlog.processors.StackInfoRenderer(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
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
    handler.set_name(HANDLER_NAME)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *renderers,
            ],
        )
    )
    root = logging.getLogger()
    for existing in [h for h in root.handlers if h.get_name() == HANDLER_NAME]:
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(level.upper())
    logging.getLogger("uvicorn.access").addFilter(_redact_access_path)
    logging.getLogger("httpx2").addFilter(_redact_request_url)
