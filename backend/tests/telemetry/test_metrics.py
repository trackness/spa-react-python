from fastapi.testclient import TestClient


def test_otlp_metrics_arrive(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(**otlp_receiver.env("metrics"))
    with TestClient(app) as client:
        client.get("/healthz")
    assert otlp_receiver.paths() == {"/v1/metrics"}
    assert {
        "http.server.active_requests",
        "http.server.request.duration",
    } <= otlp_receiver.metric_names()


def test_prometheus_serves_the_same_instruments(telemetry_apps, otlp_receiver):
    app = telemetry_apps.build(
        **otlp_receiver.env("metrics"), OTEL_METRICS_EXPORTER="otlp,prometheus"
    )
    with TestClient(app) as client:
        client.get("/healthz")
        scrape = client.get("/metrics/")
        redirect = client.get("/metrics", follow_redirects=False)
    assert scrape.status_code == 200
    assert scrape.headers["content-type"].startswith("text/plain")
    assert "http_server_active_requests" in scrape.text
    assert "http_server_request_duration_seconds_count" in scrape.text
    assert "http.server.active_requests" in otlp_receiver.metric_names()
    assert redirect.status_code == 307
    assert redirect.headers["location"].endswith("/metrics/")
    assert not [path for path in app.openapi()["paths"] if path.startswith("/metrics")]


def test_prometheus_alone_needs_no_destination(telemetry_apps):
    app = telemetry_apps.build(OTEL_METRICS_EXPORTER="prometheus")
    with TestClient(app) as client:
        assert client.get("/metrics/").status_code == 200
    assert app.state.telemetry.exporting == frozenset({"prometheus"})


def test_no_metrics_endpoint_without_scraping(client):
    assert client.get("/metrics/").status_code == 404
