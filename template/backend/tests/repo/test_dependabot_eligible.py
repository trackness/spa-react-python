import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / ".github/scripts/dependabot_eligible.py"
PATCH = "version-update:semver-patch"
MINOR = "version-update:semver-minor"
MAJOR = "version-update:semver-major"


def run(metadata: str | None) -> subprocess.CompletedProcess[str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key != "UPDATED_DEPENDENCIES_JSON"
    }
    if metadata is not None:
        env["UPDATED_DEPENDENCIES_JSON"] = metadata
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def update(
    name: str, update_type: str | None, prev: str = "1.4.2", new: str = "1.4.3"
) -> dict[str, str]:
    entry = {"dependencyName": name, "prevVersion": prev, "newVersion": new}
    if update_type is not None:
        entry["updateType"] = update_type
    return entry


@pytest.mark.parametrize(
    "updates",
    [
        [update("fastapi", PATCH)],
        [update("vite", MINOR, "8.3.8", "8.4.0")],
        [update("@opentelemetry/browser-sdk", MINOR, "0.9.1", "0.10.0")],
        [update("fastapi", PATCH), update("vite", MINOR, "8.3.8", "8.4.0")],
    ],
    ids=["patch", "minor", "minor-on-0.x", "group-of-patch-and-minor"],
)
def test_patch_and_minor_updates_are_eligible(updates):
    result = run(json.dumps(updates))
    assert (result.returncode, result.stdout) == (0, "")


@pytest.mark.parametrize(
    ("updates", "reason"),
    [
        ([update("fastapi", MAJOR, "1.4.2", "2.0.0")], "fastapi"),
        ([update("left-pad", "")], "left-pad"),
        ([update("left-pad", None)], "left-pad"),
        (
            [update("fastapi", PATCH), update("react", MAJOR, "19.3.1", "20.0.0")],
            "react",
        ),
        ([update("fastapi", PATCH), update("left-pad", "")], "left-pad"),
        ([], "no updates"),
    ],
    ids=[
        "major",
        "empty-update-type",
        "missing-update-type",
        "group-with-a-major",
        "group-with-an-unclassified-update",
        "empty-list",
    ],
)
def test_any_other_update_keeps_the_pull_request_open(updates, reason):
    result = run(json.dumps(updates))
    assert result.returncode == 1
    assert reason in result.stdout


@pytest.mark.parametrize(
    "metadata",
    [None, "", "not json", json.dumps({"updateType": PATCH})],
    ids=["unset", "empty", "not-json", "not-a-list"],
)
def test_missing_or_malformed_metadata_keeps_the_pull_request_open(metadata):
    assert run(metadata).returncode == 1
