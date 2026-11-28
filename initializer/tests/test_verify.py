import subprocess

import pytest


@pytest.mark.verify
def test_initialized_application_passes_its_checks(initialized_app):
    print(f"\nInitialized application: {initialized_app}")
    subprocess.run(["task", "setup"], cwd=initialized_app, check=True)
    subprocess.run(["task", "check"], cwd=initialized_app, check=True)
