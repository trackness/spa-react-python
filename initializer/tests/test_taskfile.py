import json
import re
import subprocess

from support import REPO_ROOT


def test_task_list_describes_every_template_task():
    # Task colours its listing when CI is set, even when stdout is not a terminal
    listing = subprocess.run(["task", "--list", "--color=false"], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    assert {"init", "test", "verify", "verify:image"} <= set(re.findall(r"^\* (\S+?):\s+\S", listing, re.MULTILINE))


def task_names(flag: str) -> set[str]:
    listing = subprocess.run(["task", flag, "--json"], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    return {task["name"] for task in json.loads(listing)["tasks"]}


def test_every_task_has_a_description():
    # --list shows only tasks with a desc, so CI-14 holds for tasks later sub-projects add
    assert task_names("--list-all") <= task_names("--list")
