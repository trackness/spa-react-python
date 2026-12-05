import re
from pathlib import Path

GITHUB = Path(__file__).resolve().parents[3] / ".github"
WORKFLOWS = sorted((GITHUB / "workflows").glob("*.yml"))


def job(name: str) -> str:
    """One job of ci.yml: its key line and every line indented under it."""
    ci = (GITHUB / "workflows/ci.yml").read_text(encoding="utf-8")
    match = re.search(rf"^  {name}:\n(?:(?:    .*)?\n)+", ci, re.MULTILINE)
    assert match, f"ci.yml has no {name} job"
    return match.group(0)


def auto_merge_action() -> str:
    return (GITHUB / "actions/auto-merge/action.yml").read_text(encoding="utf-8")


def test_auto_merge_waits_for_every_check_in_the_same_run():
    assert "    needs: [checks, image]\n" in job("auto-merge")


def test_auto_merge_acts_only_on_dependabot_pull_requests():
    assert "    if: github.event.pull_request.user.login == 'dependabot[bot]'\n" in job(
        "auto-merge"
    )


def test_only_the_auto_merge_job_can_write():
    assert "\npermissions:\n  contents: read\n" in (
        GITHUB / "workflows/ci.yml"
    ).read_text(encoding="utf-8")
    assert "write" not in job("checks") + job("image")


def test_auto_merge_merges_only_the_commit_that_was_checked():
    assert '--match-head-commit "$HEAD_SHA"' in auto_merge_action()


def test_auto_merge_starts_the_release_it_would_otherwise_skip():
    assert "gh workflow run release.yml" in auto_merge_action()
    assert re.search(
        r"^  workflow_dispatch:",
        (GITHUB / "workflows/release.yml").read_text(encoding="utf-8"),
        re.MULTILINE,
    )


def test_workflow_files_hold_no_action_pins():
    # GITHUB_TOKEN cannot merge a change under .github/workflows, so a pin there is an update the auto-merge job cannot merge
    assert WORKFLOWS
    assert [
        path.name
        for path in WORKFLOWS
        if re.search(r"uses:\s*[\w.-]+/[\w.-]+@", path.read_text(encoding="utf-8"))
    ] == []
