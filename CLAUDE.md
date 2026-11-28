# spa-react-python: instructions for Claude

## Branches and pull requests

Make every change on a feature branch. It reaches `main` only through a pull request raised from that branch. Never commit to `main` and never merge into it locally.

## Review findings

Fix every review finding that can be fixed, including minor ones, not only Critical and Important. Leave a minor finding unfixed only when fixing it would contradict an agreed requirement or cannot be done safely. In the handoff, list each finding left unfixed and the reason.

## Spec gaps

Before executing a plan, read `docs/SPEC-GAPS.md` if it exists; rows scoped to that plan are known conflicts.
