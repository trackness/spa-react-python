import logging
import sys
import uuid
from collections import Counter

import httpx2
import pytest
import structlog
from fastapi import APIRouter
from fastapi.testclient import TestClient
from opentelemetry.instrumentation.utils import suppress_instrumentation

from app.telemetry.logging import otlp_record

router = APIRouter()
BODIES = (
    "owner created",
    "library warning argument",
    "structlog failure",
    "stdlib failure",
)


@router.get("/test/logs")
def emit() -> dict[str, str]:
    log = structlog.get_logger("app.example")
    log.info("owner created", owner_id=3, name="Ada")
    logging.getLogger("tests.stdlib").warning("library warning %s", "argument")
    try:
        raise RuntimeError("database unavailable")
    except RuntimeError:
        log.exception("structlog failure", attempt=2)
        logging.getLogger("tests.stdlib").exception("stdlib failure")
    return {}


def test_records_are_exported_once_with_fields_and_exceptions(
    telemetry_apps, otlp_receiver
):
    app = telemetry_apps.build(router, **otlp_receiver.env("logs"))
    with TestClient(app) as client:
        client.get("/test/logs")
    records = otlp_receiver.log_records()
    counts = Counter(record.body.string_value for _, record in records)
    assert [counts[body] for body in BODIES] == [1, 1, 1, 1]
    by_body = {record.body.string_value: (scope, record) for scope, record in records}
    scope, created = by_body["owner created"]
    attributes = otlp_receiver.attributes(created.attributes)
    assert (
        scope,
        created.severity_text,
        attributes["owner_id"],
        attributes["structlog.name"],
    ) == ("app.example", "INFO", 3, "Ada")
    assert by_body["library warning argument"][0] == "tests.stdlib"
    for body in ("structlog failure", "stdlib failure"):
        failure = otlp_receiver.attributes(by_body[body][1].attributes)
        assert (failure["exception.type"], failure["exception.message"]) == (
            "RuntimeError",
            "database unavailable",
        )
        assert "Traceback" in str(failure["exception.stacktrace"])
    assert not any(
        key.startswith("otel")
        for _, record in records
        for key in otlp_receiver.attributes(record.attributes)
    )
    assert set(BODIES) <= {line["event"] for line in telemetry_apps.lines()}


@pytest.mark.parametrize(
    "log", [structlog.get_logger("app.example"), logging.getLogger("tests.stdlib")]
)
def test_a_requested_stack_is_exported_under_its_semantic_name(
    telemetry_apps, otlp_receiver, log
):
    app = telemetry_apps.build(**otlp_receiver.env("logs"))
    with TestClient(app):
        log.info("with stack", stack_info=True)
    (attributes,) = [
        otlp_receiver.attributes(record.attributes)
        for _, record in otlp_receiver.log_records()
        if record.body.string_value == "with stack"
    ]
    assert 'log.info("with stack", stack_info=True)' in str(
        attributes["code.stacktrace"]
    )
    assert "stack" not in attributes


def test_records_gain_no_opentelemetry_attributes(telemetry_apps):
    app = telemetry_apps.build(router)
    with TestClient(app):
        record = logging.getLogRecordFactory()("x", logging.INFO, "f", 1, "m", (), None)
    assert [name for name in vars(record) if name.startswith("otel")] == []


def test_container_output_continues_without_log_export(telemetry_apps):
    app = telemetry_apps.build(router)
    with TestClient(app) as client:
        client.get("/test/logs")
    assert app.state.telemetry.exporting == frozenset()
    assert set(BODIES) <= {line["event"] for line in telemetry_apps.lines()}


def test_uvicorn_records_are_exported_once_through_the_launcher(
    launcher, otlp_receiver
):
    marker = uuid.uuid4().hex
    launched = launcher(**otlp_receiver.env("logs"))
    httpx2.get(f"{launched.url}/healthz", params={"probe": marker})
    stdout = launched.stop()
    exported = [
        (scope, record)
        for scope, record in otlp_receiver.log_records()
        if marker in record.body.string_value
    ]
    (line,) = [record for record in stdout if marker in record["event"]]
    assert [scope for scope, _ in exported] == ["uvicorn.access"]
    assert exported[0][1].trace_id.hex() == line["trace_id"]
    assert ("uvicorn.error", "Application startup complete.") in {
        (scope, record.body.string_value)
        for scope, record in otlp_receiver.log_records()
    }


def test_records_produced_while_exporting_are_not_exported():
    assert (
        otlp_record(
            logging.makeLogRecord(
                {
                    "name": "opentelemetry.exporter.otlp.proto.http.trace_exporter",
                    "msg": "Failed",
                }
            )
        )
        is False
    )
    with suppress_instrumentation():
        assert (
            otlp_record(
                logging.makeLogRecord(
                    {
                        "name": "urllib3.connectionpool",
                        "msg": "Starting new HTTP connection",
                    }
                )
            )
            is False
        )
    assert isinstance(
        otlp_record(logging.makeLogRecord({"name": "app.example", "msg": "kept"})),
        logging.LogRecord,
    )


@pytest.mark.parametrize("form", ["true", "instance", "tuple"])
def test_every_exc_info_form_structlog_accepts_exports_the_exception(form):
    try:
        raise RuntimeError("database unavailable")
    except RuntimeError as error:
        exc_info = {"true": True, "instance": error, "tuple": sys.exc_info()}[form]
        exported = otlp_record(
            logging.makeLogRecord(
                {
                    "name": "app.example",
                    "msg": {"event": "failed", "exc_info": exc_info},
                    "_logger": None,
                }
            )
        )
    assert isinstance(exported, logging.LogRecord)
    assert isinstance(exported.exc_info, tuple)
    assert repr(exported.exc_info[1]) == "RuntimeError('database unavailable')"


class Unprintable:
    def __str__(self) -> str:
        raise RuntimeError("str failed")


@pytest.mark.parametrize(
    ("emit", "exported"),
    [
        (lambda: logging.getLogger("tests.stdlib").warning("malformed", 42), []),  # noqa: PLE1205 - the mistake under test
        (
            lambda: structlog.get_logger("app.example").info(
                "unprintable", value=Unprintable()
            ),
            [],
        ),
        (lambda: logging.getLogger("tests.stdlib").info({"rows": 3}), ["{'rows': 3}"]),
        (lambda: structlog.get_logger("app.example").info(owner_id=3), [""]),
    ],
    ids=["malformed-format", "unprintable-value", "plain-dict", "no-event"],
)
def test_a_logging_mistake_never_reaches_the_code_that_logged(
    telemetry_apps, otlp_receiver, monkeypatch, emit, exported
):
    # pytest's capture handler re-raises a malformed message before the otlp handler sees it.
    monkeypatch.setattr(logging, "raiseExceptions", False)
    app = telemetry_apps.build(**otlp_receiver.env("logs"))
    with TestClient(app):
        emit()
    bodies = [
        record.body.string_value
        for scope, record in otlp_receiver.log_records()
        if scope in ("tests.stdlib", "app.example")
    ]
    assert bodies == exported
