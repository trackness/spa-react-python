import httpx2
import pytest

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
