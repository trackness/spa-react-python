import io
import json
import logging

import pytest
import structlog

from app.logging import configure_logging

LOG_KEYS = {"event", "level", "logger", "timestamp"}


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_application_and_library_records_share_one_shape(logs):
    structlog.get_logger("app.example").info("owner created", owner_id=3)
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d', "203.0.113.7:0", "GET", "/healthz", "1.1", 200
    )
    records = {record["logger"]: record for record in logs()}
    assert (records["app.example"]["event"], records["app.example"]["owner_id"]) == (
        "owner created",
        3,
    )
    assert (
        records["uvicorn.access"]["event"]
        == '203.0.113.7:0 - "GET /healthz HTTP/1.1" 200'
    )
    assert LOG_KEYS <= records["app.example"].keys()
    assert LOG_KEYS <= records["uvicorn.access"].keys()


def test_exceptions_carry_their_traceback(logs):
    try:
        raise RuntimeError("database unavailable")
    except RuntimeError:
        logging.getLogger("sqlalchemy.pool").exception("connection failed")
    (record,) = [record for record in logs() if record["logger"] == "sqlalchemy.pool"]
    assert record["level"] == "error"
    assert "RuntimeError: database unavailable" in record["exception"]


def test_level_applies_to_every_logger():
    stream = io.StringIO()
    configure_logging("WARNING", stream)
    structlog.get_logger("app.example").info("hidden")
    logging.getLogger("uvicorn.error").info("hidden")
    logging.getLogger("uvicorn.error").warning("shown")
    assert [json.loads(line)["event"] for line in stream.getvalue().splitlines()] == [
        "shown"
    ]


def test_a_terminal_gets_console_output_instead_of_json():
    stream = Terminal()
    configure_logging("INFO", stream)
    structlog.get_logger("app.example").info("owner created")
    output = stream.getvalue()
    assert "owner created" in output
    with pytest.raises(ValueError):
        json.loads(output)


def test_reconfiguring_replaces_only_its_own_handler():
    other = logging.NullHandler()
    logging.getLogger().addHandler(other)
    try:
        configure_logging("INFO")
        configure_logging("INFO")
        handlers = logging.getLogger().handlers
        assert [handler.get_name() for handler in handlers].count("app") == 1
        assert other in handlers
    finally:
        logging.getLogger().removeHandler(other)


def test_stack_info_gives_the_callers_stack(logs):
    structlog.get_logger("app.example").info("here", stack_info=True)
    logging.getLogger("library").info("there", stack_info=True)
    ours, library = logs()
    assert "stack_info" not in ours
    assert 'info("here", stack_info=True)' in ours["stack"].splitlines()[-1]
    assert 'info("there", stack_info=True)' in library["stack_info"].splitlines()[-1]
