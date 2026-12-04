# AGENTS.md

This repository is the template. It is not an application; `task init` turns `template/` into one.

## Maintenance and verification

- The root `Taskfile.yml` is the entry point for maintenance and verification. `task --list` shows `init`, `test`, `verify` and `verify:image` with their descriptions. Scaffold changes that affect the image, `compose.yaml` or the packaged checks must also pass `task verify:image`, which needs Docker.
- Template CI runs exactly these tasks. After setup, a template CI job runs tasks; the one other step is the Linux browser-dependency step. Action pins are exact release tags and runner labels are explicit images, never `-latest`, which `task test` checks. Every action pin lives in a composite action under `.github/actions/` or `template/.github/actions/`, never in a workflow file, which `task test` checks.
- Verify scaffold changes under `template/` with `task verify`, which checks initialized application output. `task test` runs only the initializer's tests, so it is not enough on its own.

## Sentinels

- Application files use the sentinel identifiers `ghcr.io/spa-template-owner/spa-template-app`, `SPA Template App` and `spa-template-app`, never a real project's names.
- Apart from those sentinels, they never contain `spa-template` or `SPA Template`.
