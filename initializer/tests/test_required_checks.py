import json
import shutil
import subprocess

from init_project import derive, main
from support import APP_ORIGIN, EXAMPLE_OWNER, EXAMPLE_REPO, file_map, initialized

CHECKS = ["checks", "image"]
POST = f"api repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/rulesets --input .github/required-checks.json"
COMMAND = f"`gh {POST}`"
POLICY = f"api repos/{EXAMPLE_OWNER}/{EXAMPLE_REPO}/actions/policies --input .github/lockfile-policy.json"
REPOSITORY_ADMIN = [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]


def contexts(ruleset: dict) -> list[str]:
    return [check["context"] for rule in ruleset["rules"] for check in rule["parameters"]["required_status_checks"]]


def test_in_place_task_init_posts_the_ruleset_to_origin(make_checkout, fake_gh):
    checkout = make_checkout(APP_ORIGIN)
    # the real task init, so this also proves the fake is first on its subprocess's PATH
    out = subprocess.run(["task", "init"], cwd=checkout, check=True, capture_output=True, text=True).stdout
    arguments, _, body = fake_gh.read_text(encoding="utf-8").partition("\n")
    assert arguments == POST
    ruleset, end = json.JSONDecoder().raw_decode(body)
    assert body[end:].startswith(f"\n{POLICY}\n")
    assert contexts(ruleset) == CHECKS
    assert {check["integration_id"] for rule in ruleset["rules"] for check in rule["parameters"]["required_status_checks"]} == {15368}  # GitHub Actions
    assert ruleset["bypass_actors"] == REPOSITORY_ADMIN
    assert "The default branch now requires the project's checks to pass before a merge" in out
    assert "`git push -u origin HEAD` failed (fatal: transport 'https' not allowed)" in out  # the test guard holds in task init's subprocess too


def test_in_place_task_init_requires_the_lockfile(make_checkout, fake_gh):
    checkout = make_checkout(APP_ORIGIN)
    out = subprocess.run(["task", "init"], cwd=checkout, check=True, capture_output=True, text=True).stdout
    after = fake_gh.read_text(encoding="utf-8").split(f"{POLICY}\n", 1)[1]
    policy, end = json.JSONDecoder().raw_decode(after)
    assert policy == json.loads((checkout / ".github/lockfile-policy.json").read_text(encoding="utf-8"))
    assert policy == {"name": "Require lockfile", "enforcement": "active", "conditions": {"workflow_path": {"include": [".github/workflows/*.yml"], "exclude": []}}, "rules": [{"type": "require_lockfile"}]}
    assert after[end:].startswith("\napi -X PUT ")  # then Dependabot alerts
    assert "Workflows now run only with their actions locked in .github/workflows/actions.lock." in out


def test_without_gh_the_checkout_is_initialized_and_the_command_printed(make_checkout, monkeypatch, capsys, fake_gh, tmp_path):
    checkout = make_checkout(APP_ORIGIN)
    expected = initialized(checkout, derive(EXAMPLE_OWNER, EXAMPLE_REPO))
    only_git = tmp_path / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("PATH", str(only_git))  # no system directory: GitHub's Ubuntu runners install gh beside git
    assert shutil.which("gh") is None
    assert main([], root=checkout) == 0
    assert file_map(checkout) == expected
    out = capsys.readouterr().out
    assert "gh is not installed" in out and COMMAND in out
    assert fake_gh.read_text(encoding="utf-8") == ""

