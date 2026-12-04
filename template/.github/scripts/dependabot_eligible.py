"""Decide whether a Dependabot pull request may be auto-merged (CI-17).

Reads the JSON list in UPDATED_DEPENDENCIES_JSON, which is the `updated-dependencies-json` output of
dependabot/fetch-metadata. Every update in the pull request must be a patch or minor update, so a
grouped pull request with one major or unclassifiable update stays open for review. The single
`update-type` output is never used: it reports only the highest classified level and ignores
updates without one.

Exit status 0: eligible. Exit status 1: one line per reason is printed to stdout and the pull
request stays open. Standard library only, because the workflow runs it on the runner's own python3.
"""

import json
import os
import sys

ELIGIBLE = frozenset({"version-update:semver-patch", "version-update:semver-minor"})


def reasons(updates: object) -> list[str]:
    if not isinstance(updates, list):
        return ["the metadata is not a list of updates"]
    if not updates:
        return ["no updates in the metadata"]
    found = []
    for update in updates:
        name = update.get("dependencyName", "an update") if isinstance(update, dict) else "an update"
        update_type = update.get("updateType") if isinstance(update, dict) else None
        if not update_type:
            found.append(f"{name}: no update type, so it cannot be classified")
        elif update_type not in ELIGIBLE:
            found.append(f"{name}: {update_type} is not a patch or minor update")
    return found


def main() -> int:
    metadata = os.environ.get("UPDATED_DEPENDENCIES_JSON")
    if not metadata:
        found = ["UPDATED_DEPENDENCIES_JSON is unset or empty"]
    else:
        try:
            found = reasons(json.loads(metadata))
        except ValueError:
            found = ["UPDATED_DEPENDENCIES_JSON is not valid JSON"]
    for reason in found:
        print(reason)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
