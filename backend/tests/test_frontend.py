import pytest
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
    (static / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return settings.model_copy(update={"static_dir": static})


@pytest.mark.parametrize(
    "path",
    ["/", "/nested/route", "/owners/ada.lovelace", "/assets/gone"],
    ids=["root", "nested", "dotted", "under-assets"],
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


def test_a_file_without_a_hash_in_its_name_is_revalidated(client):
    response = client.get("/favicon.svg", headers=ANY)
    assert (response.status_code, response.headers["cache-control"]) == (
        200,
        "no-cache",
    )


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
    assert client.delete("/api/owners").status_code == 405
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.post("/assets/index-abc123.js", headers=ANY).status_code == 405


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
