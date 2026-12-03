import re
from pathlib import Path

from support import REPO_ROOT

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*([\w.-]+/[\w.-]+)@(\S+)", re.MULTILINE)
EXACT_TAG = re.compile(r"v\d+\.\d+\.\d+")
GITHUB_DIRECTORIES = (REPO_ROOT / "template/.github", REPO_ROOT / ".github")


def files(pattern: str) -> list[Path]:
    return [path for directory in GITHUB_DIRECTORIES for path in sorted(directory.glob(pattern))]


def test_action_pins_are_exact_release_tags():
    pins = [(action, tag) for path in files("actions/*/action.yml") for action, tag in USES.findall(path.read_text(encoding="utf-8"))]
    assert pins, "no action pins found"
    assert [f"{action}@{tag}" for action, tag in pins if not EXACT_TAG.fullmatch(tag)] == []


def test_workflow_files_hold_no_action_pins():
    # GITHUB_TOKEN cannot merge a change under .github/workflows, so a pin there is an update the auto-merge job cannot merge
    workflows = files("workflows/*.yml")
    assert workflows, "no workflow files found"
    assert [str(path.relative_to(REPO_ROOT)) for path in workflows if USES.search(path.read_text(encoding="utf-8"))] == []


def test_runner_labels_and_tags_are_explicit():
    floating = [str(path.relative_to(REPO_ROOT)) for path in files("workflows/*.yml") + files("actions/*/action.yml") if "-latest" in path.read_text(encoding="utf-8")]
    assert floating == [], "runner labels and tags must name explicit images and releases (D0-12)"
