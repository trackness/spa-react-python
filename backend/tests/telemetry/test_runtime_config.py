import json

from fastapi.testclient import TestClient

from app.project import PROJECT_SLUG

PREFIX, SUFFIX = "window.__RUNTIME_CONFIG__ = ", ";\n"


def config(text: str) -> object:
    assert text.startswith(PREFIX)
    assert text.endswith(SUFFIX)
    return json.loads(text.removeprefix(PREFIX).removesuffix(SUFFIX))


def test_without_browser_destinations_the_config_is_null(client):
    response = client.get("/runtime-config.js")
    assert response.status_code == 200
    assert (response.headers["content-type"], response.headers["cache-control"]) == (
        "text/javascript; charset=utf-8",
        "no-cache",
    )
    assert config(response.text) == {
        "telemetry": {
            "logsEndpoint": None,
            "tracesEndpoint": None,
            "serviceName": PROJECT_SLUG,
        }
    }


def test_only_public_values_reach_the_browser(telemetry_apps):
    app = telemetry_apps.build(
        FRONTEND_OTEL_LOGS_ENDPOINT="https://otel.example.test/v1/logs",
        FRONTEND_OTEL_TRACES_ENDPOINT="https://otel.example.test/v1/traces",
        OTEL_SERVICE_NAME="shop",
        OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer%20SENTINEL-SECRET",
    )
    with TestClient(app) as client:
        response = client.get("/runtime-config.js")
    assert config(response.text) == {
        "telemetry": {
            "logsEndpoint": "https://otel.example.test/v1/logs",
            "tracesEndpoint": "https://otel.example.test/v1/traces",
            "serviceName": "shop",
        }
    }
    assert "SENTINEL" not in response.text


def test_a_resource_attribute_names_the_service_everywhere(telemetry_apps):
    app = telemetry_apps.build(OTEL_RESOURCE_ATTRIBUTES="service.name=shop")
    with TestClient(app) as client:
        served = config(client.get("/runtime-config.js").text)
    assert served == {
        "telemetry": {
            "logsEndpoint": None,
            "tracesEndpoint": None,
            "serviceName": "shop",
        }
    }
    resource = app.state.telemetry.tracer_provider.resource
    assert resource.attributes["service.name"] == "shop"


def test_the_route_is_not_part_of_the_api(app):
    assert "/runtime-config.js" not in app.openapi()["paths"]
