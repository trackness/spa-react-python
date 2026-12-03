import re
from pathlib import Path

from support import REPO_ROOT

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*([\w.-]+/[\w.-]+)@(\S+)", re.MULTILINE)
EXACT_TAG = re.compile(r"v\d+\.\d+\.\d+")
DIRECTORIES = (
    REPO_ROOT / "template/.github/workflows",
    REPO_ROOT / "template/.github/actions/setup",
    REPO_ROOT / ".github/workflows",
    REPO_ROOT / ".github/actions/setup",
)


def pins(directory: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for workflow in sorted(directory.glob("*.yml")):
        for action, tag in USES.findall(workflow.read_text(encoding="utf-8")):
            found.setdefault(action, set()).add(tag)
    return found


def test_workflow_pins_are_exact_release_tags():
    found = [(action, tag) for directory in DIRECTORIES for action, tags in pins(directory).items() for tag in tags]
    assert found, "no action pins found"
    assert [f"{action}@{tag}" for action, tag in found if not EXACT_TAG.fullmatch(tag)] == []
    floating = [str(path.relative_to(REPO_ROOT)) for directory in DIRECTORIES for path in sorted(directory.glob("*.yml")) if "-latest" in path.read_text(encoding="utf-8")]
    assert floating == [], "runner labels and tags must name explicit images and releases (D0-12)"
