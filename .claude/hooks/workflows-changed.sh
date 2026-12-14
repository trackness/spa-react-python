#!/bin/sh
# After Claude edits a file under .github/: relock the actions and audit the workflows with zizmor, telling Claude what failed (exit 2).
if ! output=$(task --dir "$CLAUDE_PROJECT_DIR" actions:lock check:workflows 2>&1); then
  printf '%s\n' "$output" >&2
  exit 2
fi
