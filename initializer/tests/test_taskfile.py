import re
import subprocess

from support import REPO_ROOT


def test_task_list_describes_every_template_task():
    listing = subprocess.run(["task", "--list"], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    assert {"init", "test", "verify"} <= set(re.findall(r"^\* (\S+?):\s+\S", listing, re.MULTILINE))
