import json
import os
import re
import shutil
import subprocess

import init_project
from init_project import derive, main, render
from support import APP_ORIGINS, EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO, REPO_ROOT, TEMPLATE_ORIGIN, file_map

CHECKS = ["checks", "image"]
POST = "api repos/example-owner/example.app_name/rulesets --input .github/required-checks.json"
COMMAND = f"`gh {POST}`"
REPOSITORY_ADMIN = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]
ARGS = ["--name", EXAMPLE_NAME]


def contexts(ruleset: dict) -> list[str]:
    return [check["context"] for rule in ruleset["rules"] for check in rule["parameters"]["required_status_checks"]]


def test_in_place_task_init_posts_the_ruleset_to_origin(make_checkout, fake_gh):
    checkout = make_checkout(APP_ORIGINS["https"])
    # the real task init, so this also proves the fake is first on its subprocess's PATH
    out = subprocess.run(["task", "init", "--", *ARGS], cwd=checkout, check=True, capture_output=True, text=True).stdout
    arguments, _, body = fake_gh.read_text(encoding="utf-8").partition("\n")
    assert arguments == POST
    ruleset, end = json.JSONDecoder().raw_decode(body)
    assert body[end:].startswith("\npr list ")  # the next call records Dependabot's open pull requests
    assert contexts(ruleset) == CHECKS
    assert ruleset["bypass_actors"] == REPOSITORY_ADMIN
    assert "`main` now requires the project's checks to pass before a merge" in out
    assert "`git push -u origin HEAD` failed (fatal: transport 'https' not allowed)" in out  # the test guard holds in task init's subprocess too


def test_a_refusal_leaves_the_checkout_initialized_and_prints_the_command(make_checkout, monkeypatch, capsys, fake_gh):
    checkout = make_checkout(APP_ORIGINS["https"])
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    monkeypatch.setenv("FAKE_GH_STATUS", "1")
    monkeypatch.setenv("FAKE_GH_STDERR", 'gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)\n{"message":"second line"}\n')
    assert main(ARGS, root=checkout) == 0
    assert file_map(checkout) == expected
    out = capsys.readouterr().out
    assert "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)" in out and "second line" not in out
    assert COMMAND in out
    assert fake_gh.read_text(encoding="utf-8").startswith(f"{POST}\n")


def test_without_gh_the_checkout_is_initialized_and_the_command_printed(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    only_git = tmp_path / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("PATH", str(only_git))  # no system directory: GitHub's Ubuntu runners install gh beside git
    assert shutil.which("gh") is None
    assert main(ARGS, root=checkout) == 0
    assert file_map(checkout) == expected
    out = capsys.readouterr().out
    assert "gh is not installed" in out and COMMAND in out
    assert fake_gh.read_text(encoding="utf-8") == ""


def test_a_gh_that_does_not_answer_is_given_up(make_checkout, monkeypatch, capsys, tmp_path):
    checkout = make_checkout(APP_ORIGINS["https"])
    expected = render(checkout, derive(EXAMPLE_NAME, EXAMPLE_OWNER, EXAMPLE_REPO))
    stalled = tmp_path / "stalled"
    stalled.mkdir()
    (stalled / "gh").write_text("#!/bin/sh\nexec sleep 30\n")  # exec, so the timeout's kill stops the sleep itself
    (stalled / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stalled}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(init_project, "GH_TIMEOUT", 0.5)
    assert main(ARGS, root=checkout) == 0
    assert file_map(checkout) == expected
    out = capsys.readouterr().out
    assert "gh did not answer within 0.5 seconds" in out and COMMAND in out


def test_an_ssh_alias_origin_never_runs_gh_and_prints_the_command(make_checkout, aliases, capsys, fake_gh):
    checkout = make_checkout("git@gh-work:Example-Owner/Example.App_Name.git")
    assert main(ARGS, root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8") == ""
    out = capsys.readouterr().out
    assert COMMAND in out and "with gh signed in as the account that owns the repository" in out


def test_adjacent_never_runs_gh_and_prints_the_command(make_checkout, capsys, fake_gh):
    checkout = make_checkout(TEMPLATE_ORIGIN, dirname="template-clone")
    assert main([*ARGS, "--owner", EXAMPLE_OWNER, "--repo", EXAMPLE_REPO], root=checkout) == 0
    assert fake_gh.read_text(encoding="utf-8") == ""
    assert f"\ngh api repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/rulesets --input .github/required-checks.json\n" in capsys.readouterr().out


def test_the_ruleset_requires_exactly_the_checks_ci_reports():
    # a job reports its key as its check unless a name: or a matrix changes it, so each required job may have neither
    workflow = (REPO_ROOT / "template/.github/workflows/ci.yml").read_text(encoding="utf-8").partition("\njobs:\n")[2]
    jobs = dict(re.findall(r"^  ([\w-]+):\n((?:(?:    .*)?\n)*)", workflow, re.MULTILINE))
    assert set(CHECKS) <= jobs.keys()
    assert [job for job in CHECKS if re.search(r"^    (?:strategy|name):", jobs[job], re.MULTILINE)] == []
    assert contexts(json.loads((REPO_ROOT / "template/.github/required-checks.json").read_text(encoding="utf-8"))) == CHECKS
