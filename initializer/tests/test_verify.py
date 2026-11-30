import os
import subprocess

import pytest


@pytest.mark.verify
def test_initialized_application_passes_its_checks(initialized_app):
    print(f"\nInitialized application: {initialized_app}")
    # uv run's VIRTUAL_ENV names this project's environment, and an exported DATABASE_PATH would be migrated by setup.
    env = {name: value for name, value in os.environ.items() if name not in {"VIRTUAL_ENV", "DATABASE_PATH"}}
    subprocess.run(["task", "setup"], cwd=initialized_app, env=env, check=True)
    subprocess.run(["task", "check"], cwd=initialized_app, env=env, check=True)
