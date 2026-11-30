# spa-react-python: instructions for Claude

## Branches and pull requests

- A change reaches `main` only through a pull request raised from that branch.
- Never merge into `main` locally.
- After a pull request is merged, switch to `main` and fast-forward it to `origin/main`.

## Review findings

- Fix every review finding that can be fixed, including minor ones.
- Leave a minor finding unfixed only when fixing it would contradict an agreed requirement or cannot be done safely.
- In the handoff, list each finding left unfixed and the reason.

## Spec gaps

Before executing a plan, read `docs/SPEC-GAPS.md` if it exists; rows scoped to that plan are known conflicts.
