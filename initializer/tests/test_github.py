import io
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

import init_project
from init_project import attempt, derive, git, main, render
from support import APP_ORIGINS, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, EXAMPLE_SLUG, TEMPLATE_ORIGIN, FakeTerminal, file_map

ADJACENT = ["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO]
IN_PLACE = ("example-owner", "example.app_name")  # the owner and repository parse_origin reads from APP_ORIGINS
FULL = "/".join(IN_PLACE)
RULESET = f"api repos/{FULL}/rulesets --input .github/required-checks.json"
LISTING = f"pr list --repo {FULL} --author app/dependabot --state open --json number --jq .[].number --search created:<T"
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def gh_log(log: Path) -> str:
    """The fake gh's log, with the time in the pull request search written as T."""
    return re.sub(rf"created:<{TIMESTAMP.pattern}", "created:<T", log.read_text(encoding="utf-8"))


@pytest.fixture
def no_terminal(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))


def bare(path: Path) -> Path:
    """A local bare repository standing in for the one on GitHub."""
    git(path.parent, "init", "-q", "--bare", "--initial-branch=main", str(path))
    return path


def log_pushes(remote: Path, log: Path) -> None:
    """From now on, each push to remote appends `push` to log and writes its UTC time to remote/pushed-at."""
    hook = remote / "hooks/post-receive"
    hook.write_text(f"#!/bin/sh\necho push >> {shlex.quote(str(log))}\ndate -u +%Y-%m-%dT%H:%M:%SZ > {shlex.quote(str(remote / 'pushed-at'))}\n")
    hook.chmod(0o755)


def pushed(remote: Path, tmp_path: Path, branch: str = "main") -> dict[str, tuple[bytes, int]]:
    """The files of branch in remote, in render()'s shape."""
    git(tmp_path, "clone", "-q", "--branch", branch, str(remote), str(tmp_path / "pushed"))
    return file_map(tmp_path / "pushed")


def commands(dest: Path, visibility: str) -> str:
    """The adjacent mode's GitHub work, as init prints it."""
    return "\n".join([
        f"gh repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} {visibility} --source {shlex.quote(str(dest))}",
        "git add -A -f",
        "git commit -m 'feat: initial application'",
        "git push -u origin main",
        f"gh api repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/rulesets --input .github/required-checks.json",
    ])


def clone_of_github(checkout: Path, tmp_path: Path, log: Path) -> Path:
    """Make checkout a clone of its GitHub repository whose pushes go to a local bare repository, which logs each push to log."""
    remote = bare(tmp_path / "remote.git")
    git(checkout, "push", "-q", str(remote), "main")  # the template's commit, as GitHub's template button makes it
    git(checkout, "config", "remote.origin.pushurl", str(remote))  # the fetch URL stays the GitHub URL init parses
    git(checkout, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(checkout, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")  # as git clone records origin's default branch
    log_pushes(remote, log)
    return remote


def test_a_missing_owner_is_the_gh_login(make_checkout, monkeypatch, no_terminal, fake_gh):
    monkeypatch.setenv("FAKE_GH_LOGIN", EXAMPLE_OWNER)
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main(["--name", EXAMPLE_NAME, "--repo", EXAMPLE_REPO], root=checkout) == 0
    assert file_map(checkout.parent / EXAMPLE_SLUG) == expected
    assert fake_gh.read_text(encoding="utf-8") == "api user --jq .login\n"


def test_a_given_owner_never_asks_gh(make_checkout, monkeypatch, fake_gh):
    monkeypatch.setenv("FAKE_GH_LOGIN", "someone-else")
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main([*ADJACENT, "--github", "no"], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8") == ""


@pytest.mark.parametrize("name", ["My App", "My  App"])
def test_a_missing_repo_is_the_name_with_dashes(make_checkout, no_terminal, name):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    expected = render(checkout, derive(name, EXAMPLE_OWNER, "my-app"))
    assert main(["--name", name, "--owner", EXAMPLE_OWNER], root=checkout) == 0
    assert file_map(checkout.parent / "my-app") == expected


def test_a_name_that_makes_no_repository_name_falls_back_to_asking(make_checkout, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", FakeTerminal(f"{EXAMPLE_REPO}\nno\n"))
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main(["--name", EXAMPLE_NAME, "--owner", EXAMPLE_OWNER], root=checkout) == 0  # GitHub allows no "é" in "example-café-app"
    captured = capsys.readouterr()
    assert "could not be turned into a repository name" in captured.err and "repo: " in captured.out
    assert (checkout.parent / EXAMPLE_SLUG).is_dir()


def test_github_public_creates_the_repository_pushes_the_first_commit_then_requires_the_checks(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    remote = bare(tmp_path / "remote.git")
    log_pushes(remote, fake_gh)
    monkeypatch.setenv("FAKE_GH_REMOTE", str(remote))
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main([*ADJACENT, "--github", "public"], root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert fake_gh.read_text(encoding="utf-8").startswith(f"repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} --public --source {dest}\npush\napi repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/rulesets --input .github/required-checks.json\n")
    assert git(remote, "log", "--format=%s", "main") == "feat: initial application\n"
    assert pushed(remote, tmp_path) == expected
    out = capsys.readouterr().out
    assert f"https://github.com/{EXAMPLE_OWNER}/{EXAMPLE_REPO}" in out and "`main` now requires the project's checks to pass before a merge" in out


def test_github_public_commits_a_written_file_that_the_person_s_own_excludes_match(make_checkout, monkeypatch, fake_gh, tmp_path):
    remote = bare(tmp_path / "remote.git")
    monkeypatch.setenv("FAKE_GH_REMOTE", str(remote))
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    (tmp_path / "excludes").write_text(".python-version\n")
    git(tmp_path, "config", "--global", "core.excludesFile", str(tmp_path / "excludes"))  # the isolated global config stands in for the person's
    assert main([*ADJACENT, "--github", "public"], root=checkout) == 0
    assert "backend/.python-version" in expected and pushed(remote, tmp_path) == expected


def test_without_github_or_a_terminal_nothing_is_done_on_github_and_the_commands_are_printed(make_checkout, no_terminal, capsys, fake_gh):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main(ADJACENT, root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert fake_gh.read_text(encoding="utf-8") == ""
    assert git(dest, "rev-list", "--all") == ""
    assert commands(dest, "--private") in capsys.readouterr().out


def test_the_github_question_is_asked_again_until_answered(make_checkout, monkeypatch, capsys, fake_gh):
    monkeypatch.setattr(sys, "stdin", FakeTerminal("yes\nno\n"))
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main(ADJACENT, root=checkout) == 0
    assert capsys.readouterr().out.count(f"Create github.com/{EXAMPLE_OWNER}/{EXAMPLE_REPO}? [public/private/no]: ") == 2
    assert fake_gh.read_text(encoding="utf-8") == ""


def test_a_failed_repository_creation_keeps_the_application_and_prints_what_remains(make_checkout, monkeypatch, capsys, fake_gh):
    monkeypatch.setenv("FAKE_GH_STATUS", "1")
    monkeypatch.setenv("FAKE_GH_STDERR", "GraphQL: Name already exists on this account (createRepository)\nsecond line\n")
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    assert main([*ADJACENT, "--github", "private"], root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert file_map(dest) == expected
    assert git(dest, "rev-list", "--all") == ""
    assert fake_gh.read_text(encoding="utf-8") == f"repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} --private --source {dest}\n"
    out = capsys.readouterr().out
    assert "(GraphQL: Name already exists on this account (createRepository))" in out and "second line" not in out
    assert commands(dest, "--private") in out


def test_in_place_without_a_name_uses_the_repository_name(make_checkout, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", FakeTerminal(""))  # a terminal, so a question would be asked if init had one
    checkout = make_checkout(APP_ORIGINS["https"])
    expected = render(checkout, derive("example.app_name", *IN_PLACE))
    assert main([], root=checkout) == 0
    assert file_map(checkout) == expected
    assert "name: " not in capsys.readouterr().out


def test_in_place_commits_pushes_and_then_closes_the_template_dependabot_pull_requests(make_checkout, monkeypatch, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    expected = render(checkout, derive(EXAMPLE_NAME, *IN_PLACE))
    monkeypatch.setenv("FAKE_GH_PRS", "3 7")
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    log = gh_log(fake_gh)
    assert log.startswith(f"{RULESET}\n")
    assert log.endswith(f"\n{LISTING}\npush\npr close 3 --repo {FULL}\npr close 7 --repo {FULL}\n")  # listed before the push, closed after it
    assert git(remote, "log", "--format=%s", "main") == "feat: initial application\nchore: copy template checkout\n"
    assert pushed(remote, tmp_path) == expected


@pytest.mark.parametrize(("numbers", "ending"), [
    ("3", f"`initialize` is not origin's default branch, so no pull request was closed; what remains is merging it into the default branch, then running:\ngh pr close 3 --repo {FULL}\n"),
    ("", "`initialize` is not origin's default branch, so what remains is merging it into the default branch.\n"),
], ids=["pull-requests-recorded", "none-recorded"])
def test_in_place_on_a_branch_that_is_not_the_default_closes_nothing(make_checkout, monkeypatch, capsys, fake_gh, tmp_path, numbers, ending):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    git(checkout, "switch", "-q", "-c", "initialize")
    monkeypatch.setenv("FAKE_GH_PRS", numbers)
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert gh_log(fake_gh).endswith(f"\n{LISTING}\npush\n")
    assert git(remote, "log", "-1", "--format=%s", "initialize") == "feat: initial application\n"
    assert git(checkout, "rev-parse", "--abbrev-ref", "initialize@{upstream}") == "origin/initialize\n"  # a new work branch tracks what was pushed
    assert capsys.readouterr().out.endswith(ending)


def test_in_place_with_an_ssh_alias_commits_and_pushes_without_gh(make_checkout, aliases, capsys, fake_gh, tmp_path):
    checkout = make_checkout("git@gh-work:Example-Owner/Example.App_Name.git")
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8") == "push\n"  # the push hook's line, and none from gh
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    out = capsys.readouterr().out
    # run after the push, the list must leave out the application's own Dependabot pull requests, which open only after it
    listing = re.search(rf"`gh pr list --repo {re.escape(FULL)} --author app/dependabot --state open --json number --jq '\.\[\]\.number' --search 'created:<({TIMESTAMP.pattern})'`", out)
    assert listing and listing[1] <= (remote / "pushed-at").read_text(encoding="utf-8").strip()
    assert "only those opened before this push are the template's" in out and f"`gh pr close <number> --repo {FULL}`" in out


def test_in_place_leaves_files_init_did_not_write_out_of_the_commit(make_checkout, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    (checkout / "template/backend/data").mkdir(parents=True)
    (checkout / "template/backend/data/dev.db").write_text("local\n")  # template/.gitignore ignores it; the application's .gitignore will not
    expected = render(checkout, derive(EXAMPLE_NAME, *IN_PLACE))
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert pushed(remote, tmp_path) == expected  # exactly the rendered files, so not dev.db
    assert git(checkout, "status", "--porcelain", "--untracked-files=all") == "?? template/backend/data/dev.db\n"
    assert "The commit leaves out template/backend/data/dev.db, which init did not write." in capsys.readouterr().out


def test_in_place_commits_a_written_file_that_the_person_s_own_excludes_match(make_checkout, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    (checkout / ".git/info/exclude").write_text(".python-version\n")
    expected = render(checkout, derive(EXAMPLE_NAME, *IN_PLACE))
    assert "backend/.python-version" in expected
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert pushed(remote, tmp_path) == expected


def test_in_place_a_refused_ruleset_still_commits_and_pushes(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    monkeypatch.setenv("FAKE_GH_STATUS", "1")  # every gh call fails, so the pull requests are not listed either
    monkeypatch.setenv("FAKE_GH_STDERR", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n")
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert git(remote, "log", "-1", "--format=%s", "main") == "feat: initial application\n"
    assert gh_log(fake_gh).endswith(f"\n{LISTING}\npush\n")
    out = capsys.readouterr().out
    assert f"`gh {RULESET}` failed (gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403))" in out
    assert "Committed the initialization and pushed it to origin's main." in out


def test_in_place_a_rejected_push_gives_git_s_reason_and_closes_nothing(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    remote = clone_of_github(checkout, tmp_path, fake_gh)
    tree = git(remote, "rev-parse", "main^{tree}").strip()
    git(remote, "update-ref", "refs/heads/main", git(remote, "commit-tree", tree, "-p", "main", "-m", "docs: a change made on GitHub").strip())
    monkeypatch.setenv("FAKE_GH_PRS", "3")
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    log = fake_gh.read_text(encoding="utf-8")
    assert "\npush\n" not in log and "pr close" not in log
    out = capsys.readouterr().out
    assert "`git push -u origin HEAD` failed (! [rejected]" in out  # git's first line is "To <url>", which gives no reason
    assert out.endswith(f":\ngit push -u origin HEAD\ngh pr close 3 --repo {FULL}\n")


def test_a_failed_first_push_skips_the_ruleset(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    monkeypatch.setenv("FAKE_GH_REMOTE", str(tmp_path / "missing.git"))
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main([*ADJACENT, "--github", "public"], root=checkout) == 0
    dest = checkout.parent / EXAMPLE_SLUG
    assert fake_gh.read_text(encoding="utf-8") == f"repo create {EXAMPLE_OWNER}/{EXAMPLE_REPO} --public --source {dest}\n"
    assert git(dest, "log", "--format=%s") == "feat: initial application\n"
    assert capsys.readouterr().out.endswith(f":\ngit push -u origin main\ngh api repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/rulesets --input .github/required-checks.json\n")


def test_only_a_push_waits_longer_than_the_other_calls(monkeypatch, tmp_path):
    timeouts = []

    def run(command, **kwargs):
        timeouts.append(kwargs["timeout"])
        return subprocess.CompletedProcess(command, 0, b"", b"")

    monkeypatch.setattr(init_project.subprocess, "run", run)
    attempt(tmp_path, ["git", "push", "-u", "origin", "HEAD"])
    attempt(tmp_path, ["git", "commit", "-m", "feat: initial application"])
    attempt(tmp_path, ["gh", "api", "user", "--jq", ".login"])
    assert timeouts == [120, 30, 30]


def test_in_place_failed_push_keeps_the_commit_and_prints_the_push(make_checkout, capsys):
    checkout = make_checkout(APP_ORIGINS["https"])  # no push URL: the test guard refuses https://github.com at once
    expected = render(checkout, derive(EXAMPLE_NAME, *IN_PLACE))
    assert main(["--name", EXAMPLE_NAME], root=checkout) == 0
    assert file_map(checkout) == expected
    assert git(checkout, "log", "-1", "--format=%s") == "feat: initial application\n"
    assert git(checkout, "status", "--porcelain") == ""
    out = capsys.readouterr().out
    assert "`git push -u origin HEAD` failed (fatal: transport 'https' not allowed)" in out
    assert out.endswith(":\ngit push -u origin HEAD\n")
