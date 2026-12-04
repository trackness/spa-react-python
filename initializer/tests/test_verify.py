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
    # image:check must use its own Compose project and URLs whatever the caller's shell exports, and each of these values fails the run if image:check honours it
    hostile = {"COMPOSE_PROJECT_NAME": "Not-The-Check-Project", "COMPOSE_FILE": "/nonexistent/compose.yaml", "BASE_URL": "http://127.0.0.1:9", "API_BASE_URL": "http://127.0.0.1:9"}
    subprocess.run(["task", "setup"], cwd=initialized_app, env=app_env, check=True)
    subprocess.run(["task", "image:check"], cwd=initialized_app, env={**app_env, **hostile}, check=True)
