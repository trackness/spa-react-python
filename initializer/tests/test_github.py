import io
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from init_project import derive, git, main
from support import APP_ORIGIN, EXAMPLE_OWNER, EXAMPLE_REPO, TEMPLATE_ORIGIN, FakeTerminal, file_map, initialized, tree_digest

CREATE = f"repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} --template trackness/spa-react-python"
FULL = f"{EXAMPLE_OWNER}/{EXAMPLE_REPO}"  # the owner and repository parse_origin reads from APP_ORIGIN
RULESET = f"api repos/{FULL}/rulesets --input .github/required-checks.json"
POLICY = f"api repos/{FULL}/actions/policies --input .github/lockfile-policy.json"
DEPENDABOT = f"api -X PUT repos/{FULL}/vulnerability-alerts\napi -X PUT repos/{FULL}/automated-security-fixes\napi repos/{FULL}/automated-security-fixes --jq .enabled\n"
INITIALIZER_PRS = '.[] | select(any(.files[].path; startswith("initializer/"))) | .number'
LISTING = f"pr list --repo {FULL} --author app/dependabot --state open --json number,files --jq {INITIALIZER_PRS}"


def bare(path: Path) -> Path:
    """A local bare repository standing in for the one on GitHub."""
    git(path.parent, "init", "-q", "--bare", "--initial-branch=main", str(path))
    return path


def pushed(remote: Path, tmp_path: Path) -> dict[str, tuple[bytes, int]]:
    """The files of main in remote, in file_map()'s shape."""
    git(tmp_path, "clone", "-q", "--branch", "main", str(remote), str(tmp_path / "pushed"))
    return file_map(tmp_path / "pushed")


def clone_of_github(checkout: Path, tmp_path: Path, log: Path) -> Path:
    """Make checkout a clone of its GitHub repository whose pushes go to a local bare repository, which logs each push to log."""
    remote = bare(tmp_path / "remote.git")
    git(checkout, "push", "-q", str(remote), "main")  # the template's commit, as GitHub's template button makes it
    git(checkout, "config", "remote.origin.pushurl", str(remote))  # the fetch URL stays the GitHub URL init parses
    hook = remote / "hooks/post-receive"
    hook.write_text(f"#!/bin/sh\necho push >> {shlex.quote(str(log))}\n")
    hook.chmod(0o755)
    return remote


def test_the_listing_selects_only_the_pull_requests_that_touch_initializer():
    # gh evaluates --jq itself, so the fake cannot; jq runs the same filter over what gh pr list --json number,files returns
    prs = '[{"number": 3, "files": [{"path": "initializer/uv.lock"}]}, {"number": 5, "files": [{"path": "backend/uv.lock"}, {"path": "frontend/package.json"}]}, {"number": 7, "files": [{"path": "backend/uv.lock"}, {"path": "initializer/pyproject.toml"}]}]'
    assert subprocess.run(["jq", INITIALIZER_PRS], input=prs, capture_output=True, text=True, check=True).stdout == "3\n7\n"


def test_in_place_closes_the_initializer_dependabot_pull_requests_then_commits_and_pushes(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    monkeypatch.setenv("FAKE_GH_PRS", "3 7")  # what the listing prints: the pull requests that touch initializer/
    assert main([], root=checkout) == 0
    assert "Closed the Dependabot pull requests for initializer/ #3, #7." in capsys.readouterr().out
    log = fake_gh.read_text(encoding="utf-8")
    assert log.startswith(f"{RULESET}\n")
    assert log.endswith(f"\n{LISTING}\npr close 3 --repo {FULL}\npr close 7 --repo {FULL}\npush\n")
    assert git(remote, "log", "--format=%s", "main") == "feat: initial application\nchore: copy template checkout\n"
    assert pushed(remote, tmp_path) == expected


def test_in_place_a_failed_close_says_why_and_carries_on(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_PRS", "3 7")
    monkeypatch.setenv("FAKE_GH_FAIL_ON", "pr close")
    monkeypatch.setenv("FAKE_GH_STDERR", "GraphQL: Resource not accessible by integration (closePullRequest)\n")
    assert main([], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8").endswith(f"\npr close 3 --repo {FULL}\npr close 7 --repo {FULL}\npush\n")
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    out = capsys.readouterr().out
    assert "Resource not accessible by integration" in out
    assert f"gh pr close 3 --repo {FULL}" in out and f"gh pr close 7 --repo {FULL}" in out


def test_in_place_leaves_files_init_did_not_write_out_of_the_commit(make_checkout, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    (checkout / "backend/data").mkdir(parents=True)
    (checkout / "backend/data/dev.db").write_text("local\n")  # .gitignore ignores it
    assert main([], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert pushed(remote, tmp_path) == expected  # so not dev.db
    assert (checkout / "backend/data/dev.db").read_text() == "local\n"
    assert git(checkout, "status", "--porcelain", "--untracked-files=all") == ""


def test_in_place_commits_a_written_file_that_the_person_s_own_excludes_match(make_checkout, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    (checkout / ".git/info/exclude").write_text("compose.yaml\n")
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    assert b"ghcr.io/example-owner/example.app_name" in expected["compose.yaml"][0]
    assert main([], root=checkout) == 0
    assert pushed(remote, tmp_path) == expected


def test_in_place_turns_on_dependabot_alerts_and_security_updates(make_checkout, capsys, fake_gh, tmp_path):
    clone_of_github(checkout := make_checkout(APP_ORIGIN), tmp_path, fake_gh)
    assert main([], root=checkout) == 0
    assert f"\n{DEPENDABOT}{LISTING}\n" in fake_gh.read_text(encoding="utf-8")
    assert "Dependabot alerts and security updates are on." in capsys.readouterr().out


def test_in_place_security_updates_read_as_off_prints_the_command(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    clone_of_github(checkout := make_checkout(APP_ORIGIN), tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_SECURITY_UPDATES", "false")
    assert main([], root=checkout) == 0
    out = capsys.readouterr().out
    assert f"`gh api -X PUT repos/{FULL}/automated-security-fixes`" in out and "are on." not in out


def test_in_place_a_refused_ruleset_still_turns_on_dependabot(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    clone_of_github(checkout := make_checkout(APP_ORIGIN), tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_FAIL_ON", f"api repos/{FULL}/rulesets")
    monkeypatch.setenv("FAKE_GH_STDERR", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n")
    assert main([], root=checkout) == 0
    assert DEPENDABOT in fake_gh.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert f"`gh {RULESET}` failed" in out and "Dependabot alerts and security updates are on." in out


def test_in_place_a_refused_policy_still_turns_on_dependabot(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    clone_of_github(checkout := make_checkout(APP_ORIGIN), tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_FAIL_ON", f"api repos/{FULL}/actions/policies")
    monkeypatch.setenv("FAKE_GH_STDERR", "gh: Resource not accessible (HTTP 403)\n")
    assert main([], root=checkout) == 0
    assert DEPENDABOT in fake_gh.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert f"`gh {POLICY}` failed" in out and "Dependabot alerts and security updates are on." in out


def test_in_place_a_refused_ruleset_still_commits_and_pushes(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_STATUS", "1")  # every gh call fails, so the pull requests are not listed either
    monkeypatch.setenv("FAKE_GH_STDERR", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n")
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main([], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert fake_gh.read_text(encoding="utf-8").endswith(f"\n{LISTING}\npush\n")
    out = capsys.readouterr().out
    assert f"`gh {RULESET}` failed" in out and f"`gh pr list --repo {FULL}" in out and out.count("(HTTP 403)") == 4  # the ruleset's, the policy's, Dependabot's and the list's
    assert f"`gh {POLICY}` failed" in out
    assert f"`gh api -X PUT repos/{FULL}/vulnerability-alerts` failed" in out
    assert "pushed" in out


def test_in_place_failed_push_keeps_the_commit_and_prints_the_push(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGIN)  # no push URL: the test guard refuses https://github.com at once
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main([], root=checkout) == 0
    assert file_map(checkout) == expected
    assert git(checkout, "log", "-1", "--format=%s") == "feat: initial application\n"
    assert git(checkout, "status", "--porcelain") == ""
    out = capsys.readouterr().out
    assert "`git push -u origin HEAD` failed (fatal: transport 'https' not allowed)" in out
    assert out.endswith(":\ngit push -u origin HEAD\n")


def from_template(make_checkout, monkeypatch) -> Path:
    """A clone of the template, whose copy GitHub's template button makes is that clone, with gh signed in as EXAMPLE_OWNER."""
    checkout = make_checkout(TEMPLATE_ORIGIN)
    monkeypatch.setenv("FAKE_GH_LOGIN", EXAMPLE_OWNER)
    monkeypatch.setenv("FAKE_GH_TEMPLATE_CLONE_SOURCE", str(checkout))
    return checkout


@pytest.mark.parametrize(("args", "stdin", "visibility"), [
    (["--repo", EXAMPLE_REPO, "--visibility", "public"], io.StringIO(""), "public"),
    ([], FakeTerminal(f"{EXAMPLE_REPO}\nyes\nprivate\n"), "private"),
], ids=["flags", "prompts"])
def test_from_the_template_creates_the_repository_then_initializes_and_pushes_its_clone(make_checkout, monkeypatch, capsys, fake_gh, tmp_path, args, stdin, visibility):
    monkeypatch.setattr(sys, "stdin", stdin)
    checkout = from_template(make_checkout, monkeypatch)
    remote = bare(tmp_path / "remote.git")
    monkeypatch.setenv("FAKE_GH_REMOTE", str(remote))
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    before = tree_digest(checkout)
    assert main(args, root=checkout) == 0
    assert tree_digest(checkout) == before
    assert f"\n{CREATE} --{visibility} --clone\n{RULESET}\n" in fake_gh.read_text(encoding="utf-8")
    assert file_map(checkout.parent / EXAMPLE_REPO) == expected
    assert pushed(remote, tmp_path) == expected
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    if args == []:
        out = capsys.readouterr().out
        assert "repo: " in out and out.count("Visibility [public/private]: ") == 2


@pytest.mark.parametrize(("args", "stdin", "flag"), [
    ([], io.StringIO(""), "--repo"),
    ([], FakeTerminal(""), "--repo"),
    (["--repo", EXAMPLE_REPO], io.StringIO(""), "--visibility"),
], ids=["no-terminal", "end-of-input", "no-visibility"])
def test_from_the_template_a_missing_answer_names_its_flag(make_checkout, monkeypatch, capsys, fake_gh, args, stdin, flag):
    monkeypatch.setattr(sys, "stdin", stdin)
    checkout = from_template(make_checkout, monkeypatch)
    before = tree_digest(checkout.parent)
    assert main(args, root=checkout) == 1
    assert flag in capsys.readouterr().err
    assert tree_digest(checkout.parent) == before and "repo create" not in fake_gh.read_text(encoding="utf-8")


def without_gh(checkout, monkeypatch):
    only_git = checkout.parent / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("PATH", str(only_git))


@pytest.mark.parametrize(("setup", "repo", "message"), [
    (lambda c, m: m.delenv("FAKE_GH_LOGIN"), EXAMPLE_REPO, "gh is not signed in"),
    (without_gh, EXAMPLE_REPO, "gh is not installed. Install it from https://cli.github.com"),
    (lambda c, m: (c.parent / EXAMPLE_REPO).mkdir(), EXAMPLE_REPO, EXAMPLE_REPO),
    (None, "a..b", "--repo"),
    (None, "my__app", "--repo"),
], ids=["gh-not-signed-in", "gh-not-installed", "destination-exists", "invalid-repo", "invalid-slug"])
def test_from_the_template_rejections_create_nothing(make_checkout, monkeypatch, capsys, fake_gh, setup, repo, message):
    checkout = from_template(make_checkout, monkeypatch)
    if setup:
        setup(checkout, monkeypatch)
    before = tree_digest(checkout.parent)
    assert main(["--repo", repo, "--visibility", "private"], root=checkout) == 1
    assert message in capsys.readouterr().err
    assert tree_digest(checkout.parent) == before and "repo create" not in fake_gh.read_text(encoding="utf-8")


@pytest.mark.parametrize(("setup", "remaining"), [
    (lambda m: m.setenv("FAKE_GH_FAIL_ON", "repo create"), f"gh {CREATE} --private --clone"),
    (lambda m: m.setenv("FAKE_GH_TEMPLATE_CLONE_SOURCE", "/nonexistent"), f"git clone https://github.com/{EXAMPLE_OWNER}/{EXAMPLE_REPO}.git"),
], ids=["create-failed", "clone-failed"])
def test_from_the_template_a_failed_create_says_why_and_prints_what_remains(make_checkout, monkeypatch, capsys, setup, remaining):
    checkout = from_template(make_checkout, monkeypatch)
    monkeypatch.setenv("FAKE_GH_STDERR", "GraphQL: Name already exists on this account (createRepository)\n")
    setup(monkeypatch)
    assert main(["--repo", EXAMPLE_REPO, "--visibility", "private"], root=checkout) == 1
    err = capsys.readouterr().err
    assert ("Name already exists" if "FAKE_GH_FAIL_ON" in os.environ else "/nonexistent") in err
    assert f"\n{remaining}\ncd {EXAMPLE_REPO}\ntask init" in err
