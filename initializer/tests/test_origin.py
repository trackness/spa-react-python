import os

import pytest

from init_project import InitError, git, parse_origin, redact, run_steps

TEMPLATE = ("trackness", "spa-react-python")
APP = ("Example-Owner", "Example.App_Name")


@pytest.mark.parametrize(("url", "identity"), [
    ("https://github.com/trackness/spa-react-python.git", TEMPLATE),
    ("https://github.com/Example-Owner/Example.App_Name", APP),
    ("git@github.com:trackness/spa-react-python.git", TEMPLATE),
    ("ssh://git@github.com/Example-Owner/Example.App_Name.git", APP),
    ("ssh://git@ssh.github.com:443/Example-Owner/Example.App_Name.git", APP),
    ("git@gh-work:o/r.git", ("o", "r")),
    ("ssh://git@gh-work/o/r.git", ("o", "r")),
    ("git@gh-443:o/r.git", ("o", "r")),
    ("https://user@github.com/o/r.git", ("o", "r")),
    ("https://x-access-token:secret@github.com/o/r", ("o", "r")),
])
def test_parse_origin_accepts_github_forms(url, identity):
    assert parse_origin(url) == identity


@pytest.mark.parametrize("url", [
    "/srv/git/r.git", "https://gitlab.com/o/r.git", "git@gitlab.com:o/r.git", "https://github.com/onlyowner", "https://github.com/o/r/extra",
    "git@gl-work:o/r.git", "git@broken:o/r.git", "git@-oProxyCommand=x:o/r.git", "https://github.com/o/.git", "",
])
def test_parse_origin_rejects_with_accepted_forms(url):
    with pytest.raises(InitError) as error:
        parse_origin(url)
    assert redact(url) in str(error.value)
    assert "https://github.com/<owner>/<repo>" in str(error.value)


def test_errors_never_echo_credentials():
    with pytest.raises(InitError) as error:
        parse_origin("https://x-access-token:ghs_secret@gitlab.com/o/r.git")
    assert "ghs_secret" not in str(error.value)
    assert "https://***@gitlab.com/o/r.git" in str(error.value)


def test_redact_masks_through_the_last_at_before_the_path():
    assert redact("https://u:p@ss@h/x") == "https://***@h/x"


def test_a_password_before_an_ssh_host_is_refused_and_masked():
    with pytest.raises(InitError) as error:
        parse_origin("user:p@ss:word@github.com:o/r.git")
    assert "'***@github.com:o/r.git'" in str(error.value)
    assert "word" not in str(error.value)


@pytest.mark.parametrize("text", [
    "git@github.com:o/r.git", "fatal: 'git@github.com:o/r.git' does not appear to be a git repository", "git@github.com: Permission denied (publickey).",
])
def test_redact_keeps_an_ssh_origin_without_a_password(text):
    assert redact(text) == text


def test_parse_origin_accepts_an_uppercase_https_host():
    assert parse_origin("https://GitHub.COM/Example-Owner/Example.App_Name.git") == APP


def test_an_alias_is_refused_without_ssh(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(InitError):
        parse_origin("git@gh-work:o/r.git")


def fake_ssh_that_records(monkeypatch, tmp_path):
    ran = tmp_path / "ssh-ran"
    (tmp_path / "ssh").write_text(f"#!/bin/sh\ntouch {ran}\nprintf 'hostname github.com\\n'\n")
    (tmp_path / "ssh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    return ran


@pytest.mark.parametrize("url", [
    "git@github.com:o/r.git", "ssh://git@ssh.github.com:443/o/r.git", "git@GitHub.com:o/r.git", "https://user@github.com/o/r.git",
])
def test_github_hosts_never_run_ssh(monkeypatch, tmp_path, url):
    ran = fake_ssh_that_records(monkeypatch, tmp_path)
    assert parse_origin(url) == ("o", "r")
    assert not ran.exists()


@pytest.mark.parametrize("url", ["git@-oProxyCommand=x:o/r.git", "ssh://git@-oProxyCommand=x/o/r.git"])
def test_a_host_that_looks_like_an_option_is_refused_without_running_ssh(monkeypatch, tmp_path, url):
    ran = fake_ssh_that_records(monkeypatch, tmp_path)
    with pytest.raises(InitError):
        parse_origin(url)
    assert not ran.exists()


def test_failing_steps_never_print_credentials(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("URL", "https://SECRET@github.com")
    step = ["sh", "-c", "echo \"fatal: could not read Password for '$URL'\" >&2; exit 1"]
    assert run_steps(tmp_path, [step]) is None
    printed = capsys.readouterr().out
    assert "https://***@github.com" in printed
    assert "SECRET" not in printed


def test_a_failing_git_error_never_shows_credentials(monkeypatch, tmp_path):
    (tmp_path / "git").write_text("#!/bin/sh\necho \"fatal: could not read Password for 'https://SECRET@github.com'\" >&2\nexit 128\n")
    (tmp_path / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(InitError) as error:
        git(tmp_path, "push")
    assert "https://***@github.com" in str(error.value)
    assert "SECRET" not in str(error.value)
