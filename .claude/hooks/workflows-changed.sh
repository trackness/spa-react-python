#!/bin/sh
# After Claude edits a file under .github/: relock the actions and audit the workflows with zizmor, telling Claude what failed (exit 2).
file=$(uv run --project "$CLAUDE_PROJECT_DIR/backend" --no-project python -c 'import json, sys; print(json.load(sys.stdin)["tool_input"].get("file_path", ""))')
case "$file" in
  "$CLAUDE_PROJECT_DIR"/.github/*) ;;
  *) exit 0 ;;
esac
cd "$CLAUDE_PROJECT_DIR" || exit 0
if ! output=$(task actions:lock check:workflows 2>&1); then
  printf '%s\n' "$output" >&2
  exit 2
fi
