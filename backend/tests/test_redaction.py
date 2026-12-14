import logging

import httpx2
import pytest

from app.logging import redact_query, redact_url


@pytest.mark.parametrize(
    ("query", "redacted"),
    [
        ("code=abc&state=xyz", "code=REDACTED&state=REDACTED"),
        ("next=%2Fowners&code=abc", "next=%2Fowners&code=REDACTED"),
        (
            "session_state=s&id_token=i&access_token=a&refresh_token=r&client_secret=c",
            "session_state=REDACTED&id_token=REDACTED&access_token=REDACTED&refresh_token=REDACTED&client_secret=REDACTED",
        ),
        (
            "AWSAccessKeyId=a&Signature=b&sig=c&X-Goog-Signature=d&X-Amz-Signature=e&X-Amz-Credential=f&X-Amz-Security-Token=g",
            "AWSAccessKeyId=REDACTED&Signature=REDACTED&sig=REDACTED&X-Goog-Signature=REDACTED&X-Amz-Signature=REDACTED&X-Amz-Credential=REDACTED&X-Amz-Security-Token=REDACTED",
        ),
        ("co%64e=abc", "co%64e=REDACTED"),
        ("code", "code"),
        ("codes=1&mode=dark", "codes=1&mode=dark"),
        ("", ""),
    ],
)
def test_redact_query(query, redacted):
    assert redact_query(query) == redacted


def test_redact_url_keeps_the_path_and_the_order():
    assert (
        redact_url("/auth/callback?state=s&code=c&next=/")
        == "/auth/callback?state=REDACTED&code=REDACTED&next=/"
    )
    assert redact_url("https://idp.test/a%20token") == "https://idp.test/a%20token"


@pytest.mark.parametrize(
    "url",
    ["/x%3Fcode=abc&keep=1", "/x%3fcode%3Dabc%26keep%3D1", "/x%3Fcode=abc?keep=1"],
)
def test_redact_url_finds_parameters_after_an_encoded_question_mark(url):
    assert redact_url(url).startswith("/x?code=REDACTED")
    assert redact_url(url).endswith("keep=1")


def test_the_access_log_through_the_launcher_redacts_code_and_state(launcher):
    launched = launcher()
    httpx2.get(f"{launched.url}/healthz?code=SENTINEL-CODE&state=SENTINEL-STATE&keep=1")
    records = launched.stop()
    (access,) = [
        record
        for record in records
        if record["logger"] == "uvicorn.access" and "keep=1" in record["event"]
    ]
    assert "/healthz?code=REDACTED&state=REDACTED&keep=1" in access["event"]
    assert "SENTINEL" not in launched.log.read_text(encoding="utf-8")


def test_records_of_another_shape_pass_through_unchanged(logs):
    logging.getLogger("uvicorn.access").info("no arguments")
    logging.getLogger("uvicorn.access").info("%(code)s", {"code": "kept"})
    logging.getLogger("httpx2").info("%s", "short")
    assert [record["event"] for record in logs()] == ["no arguments", "kept", "short"]


def test_the_outbound_request_log_line_is_redacted(logs):
    with httpx2.Client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200))
    ) as client:
        client.get("https://idp.test/token?code=SENTINEL-CODE&keep=1")
    (line,) = [record for record in logs() if record["logger"] == "httpx2"]
    assert "https://idp.test/token?code=REDACTED&keep=1" in line["event"]
