import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.project import PROJECT_SLUG


def served(settings):
    with TestClient(create_app(settings)) as client:
        response = client.get("/runtime-config.js")
    assert (response.headers["content-type"], response.headers["cache-control"]) == (
        "text/javascript; charset=utf-8",
        "no-cache",
    )
    script = response.text.removeprefix("window.__RUNTIME_CONFIG__ = ")
    return json.loads(script.removesuffix(";\n"))["telemetry"]


def test_without_browser_destinations_the_endpoints_are_null(settings):
    assert served(settings) == {
        "logsEndpoint": None,
        "tracesEndpoint": None,
        "serviceName": f"{PROJECT_SLUG}-web",
    }


@pytest.mark.parametrize(
    ("env", "name"),
    [
        ({"OTEL_RESOURCE_ATTRIBUTES": "service.name=shop"}, "shop-web"),
        (
            {
                "OTEL_RESOURCE_ATTRIBUTES": "service.name=shop",
                "OTEL_SERVICE_NAME": "till",
            },
            "till-web",
        ),
    ],
)
def test_the_browser_gets_its_destinations_and_a_name_of_its_own(
    settings, monkeypatch, env, name
):
    destinations = {
        "FRONTEND_OTEL_LOGS_ENDPOINT": "https://otel.example.test/v1/logs",
        "FRONTEND_OTEL_TRACES_ENDPOINT": "https://otel.example.test/v1/traces",
    }
    for variable, value in {**env, **destinations}.items():
        monkeypatch.setenv(variable, value)
    assert served(settings) == {
        "logsEndpoint": destinations["FRONTEND_OTEL_LOGS_ENDPOINT"],
        "tracesEndpoint": destinations["FRONTEND_OTEL_TRACES_ENDPOINT"],
        "serviceName": name,
    }


def test_a_destination_with_credentials_stops_startup(settings, monkeypatch):
    monkeypatch.setenv(
        "FRONTEND_OTEL_LOGS_ENDPOINT", "https://user:SENTINEL@otel.example.test"
    )
    with pytest.raises(ValueError, match="must not carry credentials") as error:
        create_app(settings)
    assert "SENTINEL" not in str(error.value)
