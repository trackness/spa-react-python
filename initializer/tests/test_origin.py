import subprocess

import pytest

import init_project
from init_project import InitError, names_github_directly, parse_origin, redact, ssh_hostname

TEMPLATE = ("trackness", "spa-react-python")
APP = ("example-owner", "example.app_name")


@pytest.mark.parametrize(("url", "identity"), [
    ("https://github.com/trackness/spa-react-python.git", TEMPLATE),
    ("https://github.com/Trackness/SPA-React-Python/", TEMPLATE),
    ("https://github.com/trackness/spa-react-python", TEMPLATE),
    ("git@github.com:trackness/spa-react-python.git", TEMPLATE),
    ("ssh://git@github.com/trackness/spa-react-python.git", TEMPLATE),
    ("github.com:Example-Owner/Example.App_Name", APP),
    ("git@ssh.github.com:Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git", APP),
    ("git@gh-work:Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@gh-work/Example-Owner/Example.App_Name.git", APP),
])
def test_parse_origin_accepts_github_forms(aliases, url, identity):
    assert parse_origin(url) == identity


@pytest.mark.parametrize("url", [
    "", "not a url", "/srv/git/r.git", "file:///srv/git/r.git",
    "https://gitlab.com/o/r.git", "git@gitlab.com:o/r.git", "ssh://git@gitlab.com/o/r.git",
    "https://github.com/onlyowner", "https://github.com/o/r/extra", "https://user@github.com/o/r.git",
    "git@-oProxyCommand=x:o/r.git",
])
def test_parse_origin_rejects_with_accepted_forms(aliases, url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert redact(url) in str(error.value)
    assert "https://github.com/<owner>/<repo>" in str(error.value)


@pytest.mark.parametrize("url", ["https://github.com/o/.git", ""], ids=["dot-git-only", "empty"])
def test_parse_origin_rejects_a_dot_git_only_repository_and_an_empty_origin(url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert str(error.value).startswith("origin:") and "https://github.com/<owner>/<repo>" in str(error.value)


def test_errors_never_echo_credentials(aliases):
    with pytest.raises(InitError) as error:
        parse_origin("https://x-access-token:ghs_secret@gitlab.com/o/r.git")
    assert "ghs_secret" not in str(error.value)
    assert "https://***@gitlab.com/o/r.git" in str(error.value)


def test_option_like_host_never_reaches_the_resolver(monkeypatch):
    monkeypatch.setattr(init_project, "ssh_hostname", lambda host: pytest.fail(f"resolver called with {host!r}"))
    with pytest.raises(InitError):
        parse_origin("git@-oProxyCommand=x:o/r.git")


def test_redact_masks_through_the_last_at_before_the_path():
    assert redact("https://u:p@ss@h/x") == "https://***@h/x"


def test_ssh_hostname_reads_the_resolved_configuration():
    assert ssh_hostname("Spa-Initializer-Probe.INVALID") == "spa-initializer-probe.invalid"


def test_ssh_hostname_gives_up_on_a_hanging_ssh(monkeypatch):
    def hang(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(init_project.subprocess, "run", hang)
    assert ssh_hostname("Gh-Work") == "gh-work"


def test_parse_origin_accepts_an_uppercase_https_host():
    assert parse_origin("https://GitHub.COM/Example-Owner/Example.App_Name.git") == APP


@pytest.mark.parametrize(("url", "direct"), [
    ("https://GitHub.COM/Example-Owner/Example.App_Name.git", True),
    ("git@github.com:Example-Owner/Example.App_Name.git", True),
    ("github.com:Example-Owner/Example.App_Name", True),
    ("ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git", True),
    ("git@gh-work:Example-Owner/Example.App_Name.git", False),
    ("ssh://git@gh-work/Example-Owner/Example.App_Name.git", False),
])
def test_only_a_literal_github_host_names_github_directly(url, direct):
    assert names_github_directly(url) is direct
