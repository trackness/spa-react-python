import os

import pytest

from init_project import InitError, parse_origin, redact

TEMPLATE = ("trackness", "spa-react-python")
APP = ("Example-Owner", "Example.App_Name")


@pytest.mark.parametrize(("url", "identity"), [
    ("https://github.com/trackness/spa-react-python.git", TEMPLATE),
    ("https://github.com/Example-Owner/Example.App_Name", APP),
    ("git@github.com:trackness/spa-react-python.git", TEMPLATE),
    ("ssh://git@github.com/Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git", APP),
])
def test_parse_origin_accepts_github_forms(url, identity):
    assert parse_origin(url) == identity


@pytest.mark.parametrize("url", [
    "/srv/git/r.git", "https://gitlab.com/o/r.git", "git@gitlab.com:o/r.git", "https://github.com/onlyowner", "https://github.com/o/r/extra",
])
def test_parse_origin_rejects_with_accepted_forms(url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert redact(url) in str(error.value)
    assert "https://github.com/<owner>/<repo>" in str(error.value)


@pytest.mark.parametrize("url", ["git@gh-work:o/r.git", "ssh://git@gh-work/o/r.git"])
def test_parse_origin_rejects_an_ssh_alias_of_github(monkeypatch, tmp_path, url):
    # a fake ssh stands in for a ~/.ssh/config that resolves gh-work to github.com
    (tmp_path / "ssh").write_text("#!/bin/sh\necho 'hostname github.com'\n")
    (tmp_path / "ssh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert str(error.value).startswith("origin:") and "https://github.com/<owner>/<repo>" in str(error.value)


@pytest.mark.parametrize("url", ["https://github.com/o/.git", ""], ids=["dot-git-only", "empty"])
def test_parse_origin_rejects_a_dot_git_only_repository_and_an_empty_origin(url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert str(error.value).startswith("origin:") and "https://github.com/<owner>/<repo>" in str(error.value)


def test_errors_never_echo_credentials():
    with pytest.raises(InitError) as error:
        parse_origin("https://x-access-token:ghs_secret@gitlab.com/o/r.git")
    assert "ghs_secret" not in str(error.value)
    assert "https://***@gitlab.com/o/r.git" in str(error.value)


def test_redact_masks_through_the_last_at_before_the_path():
    assert redact("https://u:p@ss@h/x") == "https://***@h/x"


def test_parse_origin_accepts_an_uppercase_https_host():
    assert parse_origin("https://GitHub.COM/Example-Owner/Example.App_Name.git") == APP
