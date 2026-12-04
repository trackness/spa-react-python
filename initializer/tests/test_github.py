import io
import os
import shlex
import sys
from pathlib import Path

import pytest

from init_project import derive, git, main, render
from support import APP_ORIGINS, EXAMPLE_OWNER, EXAMPLE_REPO, TEMPLATE_ORIGIN, FakeTerminal, file_map, tree_digest

CREATE = f"repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} --template trackness/spa-react-python"
IN_PLACE = (EXAMPLE_OWNER, EXAMPLE_REPO)  # the owner and repository parse_origin reads from APP_ORIGINS
FULL = "/".join(IN_PLACE)
RULESET = f"api repos/{FULL}/rulesets --input .github/required-checks.json"
LISTING = f"pr list --repo {FULL} --author app/dependabot --state open --json number --jq .[].number"


def bare(path: Path) -> Path:
    """A local bare repository standing in for the one on GitHub."""
    git(path.parent, "init", "-q", "--bare", "--initial-branch=main", str(path))
    return path


def log_pushes(remote: Path, log: Path) -> None:
    """From now on, each push to remote appends `push` to log."""
    hook = remote / "hooks/post-receive"
    hook.write_text(f"#!/bin/sh\necho push >> {shlex.quote(str(log))}\n")
    hook.chmod(0o755)


def pushed(remote: Path, tmp_path: Path, branch: str = "main") -> dict[str, tuple[bytes, int]]:
    """The files of branch in remote, in render()'s shape."""
    git(tmp_path, "clone", "-q", "--branch", branch, str(remote), str(tmp_path / "pushed"))
    return file_map(tmp_path / "pushed")


def clone_of_github(checkout: Path, tmp_path: Path, log: Path) -> Path:
    """Make checkout a clone of its GitHub repository whose pushes go to a local bare repository, which logs each push to log."""
    remote = bare(tmp_path / "remote.git")
    git(checkout, "push", "-q", str(remote), "main")  # the template's commit, as GitHub's template button makes it
    git(checkout, "config", "remote.origin.pushurl", str(remote))  # the fetch URL stays the GitHub URL init parses
    log_pushes(remote, log)
    return remote


def test_in_place_without_a_name_uses_the_repository_name(make_checkout, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", FakeTerminal(""))  # a terminal, so a question would be asked if init had one
    checkout = make_checkout(APP_ORIGINS["https"])
    expected = render(checkout, derive(EXAMPLE_REPO, *IN_PLACE))  # the repository name exactly as in origin
    assert main([], root=checkout) == 0
    assert file_map(checkout) == expected
    assert "name: " not in capsys.readouterr().out


def test_in_place_closes_the_template_dependabot_pull_requests_then_commits_and_pushes(make_checkout, monkeypatch, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    expected = render(checkout, derive(EXAMPLE_REPO, *IN_PLACE))
    monkeypatch.setenv("FAKE_GH_PRS", "3 7")
    assert main([], root=checkout) == 0
    log = fake_gh.read_text(encoding="utf-8")
    assert log.startswith(f"{RULESET}\n")
    assert log.endswith(f"\n{LISTING}\npr close 3 --repo {FULL}\npr close 7 --repo {FULL}\npush\n")
    assert git(remote, "log", "--format=%s", "main") == "feat: initial application\nchore: copy template checkout\n"
    assert pushed(remote, tmp_path) == expected


def test_in_place_on_a_branch_that_is_not_the_default_still_closes_the_template_dependabot_pull_requests(make_checkout, monkeypatch, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    git(checkout, "switch", "-q", "-c", "initialize")
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main([], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8").endswith(f"\n{LISTING}\npr close 3 --repo {FULL}\npush\n")
    assert git(remote, "log", "-1", "--format=%s", "initialize") == "feat: initial application\n"
    assert git(checkout, "rev-parse", "--abbrev-ref", "initialize@{upstream}") == "origin/initialize\n"  # a new work branch tracks what was pushed


def test_in_place_a_failed_close_says_why_and_carries_on(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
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
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    (checkout / "template/backend/data").mkdir(parents=True)
    (checkout / "template/backend/data/dev.db").write_text("local\n")  # template/.gitignore ignores it; the application's .gitignore will not
    expected = render(checkout, derive(EXAMPLE_REPO, *IN_PLACE))
    assert main([], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert pushed(remote, tmp_path) == expected  # exactly the rendered files, so not dev.db
    assert git(checkout, "status", "--porcelain", "--untracked-files=all") == "?? template/backend/data/dev.db\n"


def test_in_place_commits_a_written_file_that_the_person_s_own_excludes_match(make_checkout, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    (checkout / ".git/info/exclude").write_text(".python-version\n")
    expected = render(checkout, derive(EXAMPLE_REPO, *IN_PLACE))
    assert "backend/.python-version" in expected
    assert main([], root=checkout) == 0
    assert pushed(remote, tmp_path) == expected


def test_in_place_a_refused_ruleset_still_commits_and_pushes(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_STATUS", "1")  # every gh call fails, so the pull requests are not listed either
    monkeypatch.setenv("FAKE_GH_STDERR", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n")
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main([], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert fake_gh.read_text(encoding="utf-8").endswith(f"\n{LISTING}\npush\n")
    out = capsys.readouterr().out
    assert f"`gh {RULESET}` failed" in out and f"`gh pr list --repo {FULL}" in out and out.count("(HTTP 403)") == 2  # the ruleset's and the list's
    assert "pushed" in out


def test_in_place_a_rejected_push_gives_git_s_reason_after_the_pull_requests_are_closed(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    tree = git(remote, "rev-parse", "main^{tree}").strip()
    git(remote, "update-ref", "refs/heads/main", git(remote, "commit-tree", tree, "-p", "main", "-m", "docs: a change made on GitHub").strip())
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main([], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8").endswith(f"\npr close 3 --repo {FULL}\n")  # and no push
    out = capsys.readouterr().out
    assert "`git push -u origin HEAD` failed" in out and "! [rejected]" in out
    assert "\ngit push -u origin HEAD\n" in out and "gh pr close" not in out


def test_in_place_failed_push_keeps_the_commit_and_prints_the_push(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])  # no push URL: the test guard refuses https://github.com at once
    expected = render(checkout, derive(EXAMPLE_REPO, *IN_PLACE))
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
    expected = render(checkout, derive(EXAMPLE_REPO, EXAMPLE_OWNER, EXAMPLE_REPO))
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


@pytest.mark.parametrize(("setup", "repo", "message"), [
    (lambda c, m: m.delenv("FAKE_GH_LOGIN"), EXAMPLE_REPO, "gh is not signed in"),
    (lambda c, m: (c.parent / EXAMPLE_REPO).mkdir(), EXAMPLE_REPO, EXAMPLE_REPO),
    (None, "a..b", "--repo"),
    (None, "my__app", "--repo"),
], ids=["gh-not-signed-in", "destination-exists", "invalid-repo", "invalid-slug"])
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
