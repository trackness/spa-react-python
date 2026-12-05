import subprocess

import pytest


@pytest.mark.verify
def test_initialized_application_passes_its_checks(initialized_app, app_env):
    print(f"\nInitialized application: {initialized_app}")
    subprocess.run(["task", "setup"], cwd=initialized_app, env=app_env, check=True)
    subprocess.run(["task", "check"], cwd=initialized_app, env=app_env, check=True)


@pytest.mark.image
def test_initialized_application_passes_its_image_checks(initialized_app, app_env):
    print(f"\nInitialized application: {initialized_app}")
    subprocess.run(["task", "setup"], cwd=initialized_app, env=app_env, check=True)
    subprocess.run(["task", "image:check"], cwd=initialized_app, env=app_env, check=True)
