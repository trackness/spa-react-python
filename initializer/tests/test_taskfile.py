import json
import subprocess

from support import REPO_ROOT


def task_names(flag: str) -> set[str]:
    listing = subprocess.run(["task", flag, "--json"], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    return {task["name"] for task in json.loads(listing)["tasks"]}


def test_every_task_has_a_description():
    # --list shows only tasks with a desc, so CI-14 holds for tasks later sub-projects add
    assert task_names("--list-all") <= task_names("--list")
