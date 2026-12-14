import pytest
import structlog
from pydantic import ValidationError

from app.project import PROJECT_SLUG
from app.telemetry.settings import TelemetrySettings

SIGNALS = ("traces", "metrics", "logs")


def active(settings: TelemetrySettings) -> set[str]:
    return {signal for signal in SIGNALS if settings.otlp_active(signal)}


def test_nothing_is_active_without_configuration():
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active, settings.service_name) == (
        set(),
        False,
        PROJECT_SLUG,
    )


def test_otlp_needs_an_explicit_endpoint(monkeypatch):
    for signal in SIGNALS:
        monkeypatch.setenv(f"OTEL_{signal.upper()}_EXPORTER", "otlp")
    assert active(TelemetrySettings()) == set()


@pytest.mark.parametrize(
    ("variable", "signals"),
    [
        ("OTEL_EXPORTER_OTLP_ENDPOINT", {"traces", "metrics", "logs"}),
        ("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", {"traces"}),
        ("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT", {"metrics"}),
        ("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", {"logs"}),
    ],
)
def test_an_endpoint_activates_its_signals(monkeypatch, variable, signals):
    monkeypatch.setenv(variable, "http://collector.test:4318")
    assert active(TelemetrySettings()) == signals


def test_lists_are_case_insensitive_none_disables_and_empty_means_unset(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.test:4318")
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "NONE")
    monkeypatch.setenv("OTEL_METRICS_EXPORTER", " Prometheus , OTLP ")
    monkeypatch.setenv("OTEL_LOGS_EXPORTER", "")
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active) == ({"metrics", "logs"}, True)


def test_prometheus_needs_no_endpoint(monkeypatch):
    monkeypatch.setenv("OTEL_METRICS_EXPORTER", "prometheus")
    settings = TelemetrySettings()
    assert (active(settings), settings.prometheus_active) == (set(), True)


def test_unknown_exporters_are_ignored_with_one_warning(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector.test:4318")
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "zipkin,otlp")
    monkeypatch.setenv("OTEL_LOGS_EXPORTER", "prometheus")
    with structlog.testing.capture_logs() as captured:
        settings = TelemetrySettings()
        assert active(settings) == {"traces", "metrics"}
    assert [
        (entry["variable"], entry["value"])
        for entry in captured
        if entry["event"] == "unknown OpenTelemetry exporter ignored"
    ] == [
        ("OTEL_TRACES_EXPORTER", "zipkin"),
        ("OTEL_LOGS_EXPORTER", "prometheus"),
    ]


def test_export_timeouts_default_to_five_seconds(monkeypatch):
    assert TelemetrySettings().otlp_timeout("traces") == 5.0
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TIMEOUT", "8")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_LOGS_TIMEOUT", "2.5")
    settings = TelemetrySettings()
    assert (settings.otlp_timeout("traces"), settings.otlp_timeout("logs")) == (
        8.0,
        2.5,
    )


@pytest.mark.parametrize(
    ("env", "name"),
    [
        ({}, PROJECT_SLUG),
        ({"OTEL_RESOURCE_ATTRIBUTES": "service.name=shop"}, "shop"),
        (
            {
                "OTEL_RESOURCE_ATTRIBUTES": "service.name=shop",
                "OTEL_SERVICE_NAME": "svc",
            },
            "svc",
        ),
        (
            {"OTEL_RESOURCE_ATTRIBUTES": "service.name=shop", "OTEL_SERVICE_NAME": ""},
            "shop",
        ),
    ],
    ids=["default", "resource-attribute", "service-name-wins", "empty-means-unset"],
)
def test_the_service_name_follows_the_standard_variables(monkeypatch, env, name):
    for variable, value in env.items():
        monkeypatch.setenv(variable, value)
    assert TelemetrySettings().service_name == name


@pytest.mark.parametrize(
    "url",
    [
        "https://user:token@otel.example.test/v1/logs",
        "/v1/logs",
        "ftp://otel.example.test/v1/logs",
    ],
    ids=["credentials", "relative", "scheme"],
)
def test_frontend_endpoints_must_be_public_absolute_urls(monkeypatch, url):
    monkeypatch.setenv("FRONTEND_OTEL_LOGS_ENDPOINT", url)
    with pytest.raises(ValidationError, match="FRONTEND_OTEL_LOGS_ENDPOINT") as error:
        TelemetrySettings()
    assert "token" not in str(error.value)
