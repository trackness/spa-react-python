# spa-react-python: instructions for Claude

## Branches and pull requests

- Never merge into `main` locally.
- After a pull request is merged, switch to `main` and fast-forward it to `origin/main`.

## Review findings

- Fix every review finding that can be fixed. Fix minor findings from a task's reviews in one pass after the last task, before the final review, and minor findings from the final review in one pass after it.
- In either pass, leave a minor finding unfixed only when fixing it would contradict an agreed requirement or cannot be done safely.
- In the handoff, list each finding left unfixed and the reason.
- Search the branch for other occurrences of the same bug and fix them all with it.
