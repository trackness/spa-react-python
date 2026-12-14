import httpx2
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.settings import Settings

FORWARDED = {"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https"}


@pytest.mark.parametrize(
    ("host", "env", "trusted"),
    [
        ("127.0.0.1", {}, True),
        ("::1", {}, True),
        ("127.0.0.1", {"FORWARDED_ALLOW_IPS": "192.0.2.1"}, False),
        ("127.0.0.1", {"FORWARDED_ALLOW_IPS": ""}, False),
        ("127.0.0.1", {"FORWARDED_ALLOW_IPS": "*"}, True),
    ],
    ids=["default-ipv4", "default-ipv6", "replacement", "empty", "wildcard"],
)
def test_forwarded_headers_follow_the_trust_setting(launcher, host, env, trusted):
    launched = launcher(host=host, **env)
    response = httpx2.get(f"{launched.url}/healthz/", headers=FORWARDED)
    (access,) = [
        record
        for record in launched.stop()
        if record["logger"] == "uvicorn.access" and "/healthz/" in record["event"]
    ]
    netloc = launched.url.removeprefix("http://")
    assert response.status_code == 307
    assert (
        response.headers["location"]
        == f"{'https' if trusted else 'http'}://{netloc}/healthz"
    )
    assert access["event"].startswith("203.0.113.7:" if trusted else f"{host}:")


@pytest.mark.parametrize(
    ("env", "client_host"),
    [({}, "172.17.0.1"), ({"FORWARDED_ALLOW_IPS": "172.16.0.0/12"}, "203.0.113.7")],
    ids=["default", "named-network"],
)
def test_a_private_address_is_trusted_only_when_named(monkeypatch, env, client_host):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    app = FastAPI()

    @app.get("/")
    def echo(request: Request) -> str:
        assert request.client
        return request.client.host

    app.add_middleware(
        ProxyHeadersMiddleware, trusted_hosts=Settings().forwarded_allow_ips
    )
    with TestClient(app, client=("172.17.0.1", 50000)) as client:
        assert client.get("/", headers=FORWARDED).json() == client_host
