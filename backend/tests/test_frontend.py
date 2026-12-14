import pytest
import structlog
from fastapi.testclient import TestClient

from app.main import create_app

HTML = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}  # a browser navigation
ANY = {"Accept": "*/*"}  # how a browser loads a script


@pytest.fixture
def settings(settings, tmp_path):
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text(
        "<!doctype html><title>SPA</title>", encoding="utf-8"
    )
    (static / "assets/index-abc123.js").write_text("export {}", encoding="utf-8")
    return settings.model_copy(update={"static_dir": static})


@pytest.mark.parametrize(
    "path",
    ["/", "/nested/route", "/owners/ada.lovelace"],
    ids=["root", "nested", "dotted"],
)
def test_navigations_get_the_entry_html_with_no_cache(client, path):
    response = client.get(path, headers=HTML)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"
    assert "<title>SPA</title>" in response.text


def test_a_head_navigation_gets_the_entry_html_headers(client):
    response = client.head("/nested/route", headers=HTML)
    assert (response.status_code, response.headers["cache-control"]) == (
        200,
        "no-cache",
    )


def test_hashed_assets_are_served_without_no_cache(client):
    response = client.get("/assets/index-abc123.js", headers=ANY)
    assert response.status_code == 200
    assert "cache-control" not in response.headers


def test_a_missing_asset_is_a_problem_404(client):
    response = client.get("/assets/does-not-exist.js", headers=ANY)
    assert (response.status_code, response.headers["content-type"]) == (
        404,
        "application/problem+json",
    )


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_navigation_to_an_unknown_api_path_gets_the_api_404(client, method):
    response = client.request(method, "/api/does-not-exist", headers=HTML)
    assert (response.status_code, response.headers["content-type"]) == (
        404,
        "application/problem+json",
    )


def test_api_routing_keeps_its_normal_responses(client):
    redirect = client.get("/api/owners/", follow_redirects=False)
    assert redirect.status_code == 307
    assert redirect.headers["location"].endswith("/api/owners")
    assert client.post("/api/does-not-exist", json={}).status_code == 404
    not_allowed = client.delete("/api/owners")
    assert (not_allowed.status_code, not_allowed.headers["allow"]) == (405, "GET, POST")
    assert client.get("/healthz").json() == {"status": "ok"}
    asset = client.post("/assets/index-abc123.js", headers=ANY)
    assert (asset.status_code, asset.headers["allow"]) == (405, "GET, HEAD")


def test_the_frontend_changes_nothing_in_openapi_and_needs_static_dir(app, settings):
    plain = create_app(settings.model_copy(update={"static_dir": None}))
    try:
        assert app.openapi() == plain.openapi()
        assert TestClient(plain).get("/", headers=HTML).status_code == 404
    finally:
        plain.state.engine.dispose()
        plain.state.read_engine.dispose()


def test_docs_is_the_api_documentation_and_loads_the_schema_from_api(client):
    response = client.get("/docs", headers=HTML)
    assert response.status_code == 200
    assert "/api/openapi.json" in response.text


def test_fields_bound_in_an_async_route_reach_the_server(app):
    @app.get("/test/bound")
    async def bound() -> dict[str, str]:
        structlog.contextvars.bind_contextvars(marker="m1")
        return {}

    seen = []

    async def server(scope, receive, send):
        await app(scope, receive, send)
        if scope["type"] == "http":
            seen.append(structlog.contextvars.get_contextvars())

    with TestClient(server) as client:
        assert client.get("/test/bound").status_code == 200
    assert seen == [{"marker": "m1"}]


def test_a_mounted_app_that_sends_no_headers_is_accepted(app):
    async def bare(scope, receive, send):
        await send({"type": "http.response.start", "status": 204})
        await send({"type": "http.response.body"})

    app.mount("/bare", bare)
    assert TestClient(app).get("/bare/x").status_code == 204
