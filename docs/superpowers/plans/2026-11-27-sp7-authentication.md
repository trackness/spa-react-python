# SP7 — Authentication Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every generated application ships a working OpenID Connect sign-in through Authlib that is off until configured: signed-cookie sessions with CSRF protection, a deny-by-default access policy, a protected example behind TanStack Router's authenticated-route pattern, session-state isolation in the SPA, and an identity-provider fixture whose sentinel credentials are proven absent from logs, telemetry and container output.

**Architecture:** A feature package, `backend/app/auth/` (D7-01), holds `AuthSettings`, the Authlib client and `SessionMiddleware` registration (`add_auth`), the CSRF dependency and its OpenAPI documentation (D7-03), the current-user and policy dependencies (D7-04) and the browser and API routes (D7-02). `create_app` wires it in. The SPA's `frontend/src/auth/` adds the client's CSRF header, a session guard on the query caches, the access components and the navigation; `src/routes/_authenticated.tsx` is the pathless layout route and the protected example lives beneath it (D7-05). A test-only provider, `backend/tests/auth/idp.py`, runs on a thread for pytest and as the `idp` service of a second, authentication-enabled Compose run inside `task image:check` (D7-06).

**Tech Stack:** Authlib's Starlette OAuth client (Authlib 1.x, with `joserfc`), Starlette `SessionMiddleware` with `itsdangerous`, FastAPI dependencies and OpenAPI override, pydantic-settings, the standard library's `secrets` and `urllib.parse`; Hey API's generated fetch client and TanStack Query options, TanStack Query's caches, TanStack Router file routes, `beforeLoad` and `redirect`; Vitest (Node and Browser Mode), Playwright Test with route interception and multi-page contexts; Docker Compose; and SP2–SP6's stack (CPython 3.15, uv, FastAPI, Uvicorn, structlog, OpenTelemetry, Node.js 26 LTS, pnpm, TypeScript 7, Vite, Task).

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp7-authentication-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Before starting, read both designs and the "Interfaces for later sub-projects" sections of the SP1–SP6 plans. This plan implements what the designs decide and cites their decisions and evidence by ID. Where verifying the selected releases showed that the design's wording needs a change to deliver its outcome, the plan keeps the outcome and says what it does instead; the SP7 design records those decisions.

**Prerequisite:** SP6 (Scheduled jobs) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → SP4 → SP5 → SP6 → SP7 → SP8). This plan starts from SP6's finished state, in which all of the following pass:

- SP2's `create_app`, the launcher, the Problem Details handlers and `error_responses`;
- SP3's generated client, `task api:generate`, `check:api` and `check:dev`;
- SP4's image and `task image:check` (Playwright `5 passed`, the contract tests, pytest `11 passed`) and `task verify:image`;
- SP5's redaction, the `otlp_receiver` fixture and the browser receiver;
- SP6's scheduler in the lifespan;
- SP1's `task test` and `task verify`.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP7 owns BE-48, BE-49, BE-50, BE-51, BE-52, BE-53, BE-54, BE-55, FE-57, FE-58, FE-59 and FE-60. As D0-11's table assigns, it also completes CI-12 and FE-35, which SP3 owns: first-run verification without identity-provider configuration, and authenticated navigation. It also finishes the authentication parts that earlier handoffs left outstanding: PC-11's authentication endpoints and PC-02's external identity providers (SP4), and BE-25 and FE-41 in real authentication flows (SP5). Those units stay their owners'.
- D0-02: SP7 starts from SP6's finished state and keeps every earlier check green. `task test`, `task verify`, `task --dir template check` and `task --dir template image:check` pass at the end of every task.
- D0-11: acceptance runs through the application's own tasks in output that the template materializes: `task verify` (setup and check) and `task verify:image` (setup and `image:check`). The handoff lists the checks run, their results, and every verification not yet possible, with its consequence (IC-05).
- D0-12: this plan adds three runtime dependencies with `uv add` in Task 1: `authlib`, `itsdangerous`, and `joserfc`, the JOSE library Authlib uses and whose errors the callback catches (D7-01, E7-05). Each is the then-current stable release, verified against that release's documentation and source, and recorded in `backend/pyproject.toml` and `backend/uv.lock`. SP7 adds no npm dependency. The plan names no version beyond CPython 3.15, Node.js 26 LTS and TypeScript 7. The versions in its Evidence are observations, not pins.
- D0-13: every ID resolves.

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| IN-01 |  |  |  | These requirements define the reusable template repository [`trackness/spa-react-python`](https://github.com/trackness/spa-react-python) and the React SPA and FastAPI application it generates. The backend, frontend and production container requirements apply to the generated application. The template repository also supplies the initializer and runs its own pull-request checks. |  |
| IC-01 |  |  |  | Support project creation and local development on macOS and Linux. Verify dependency setup, development server startup and shutdown, and project checks on both operating systems. Run each backend and frontend suite once per supported development operating system; do not repeat those suites for production-image architecture smoke tests. Cross-platform verification runs in the project's CI (Continuous integration › Checks); a contributor verifies locally on their own operating system. |  |
| IC-02 |  |  |  | Use the current stable release of every tool, runtime, library, base image, GitHub Action and CI runner, verified when it is selected, and the current recommended configuration and APIs of each. Keep them mutually compatible so new projects start on a supported stack. |  |
| IC-03 |  |  |  | Across the entire project, follow the official conventions for the tools and versions in use, including how they work together. When maintainers document an integration, use that pattern. When they provide no guidance for a combination, prefer established practice demonstrated in maintained projects using the same tools. Depart from an applicable convention only when there is a concrete reason specific to the project. |  |
| IC-04 |  |  |  | Verify technical claims before relying on them. This applies to package and API availability, version compatibility, configuration, integration patterns and runtime behaviour. Neither these requirements nor their reference links constitute verification. Check upstream documentation for the versions actually selected, and exercise behaviour through the required tests. Record resolved versions in the project’s normal dependency files. |  |
| IC-05 |  |  |  | Do not substitute assumptions, recollection, passing unrelated tests or an intention to check later for verification. Do not describe anything as verified unless you performed the relevant check. In the implementation handoff, identify the checks performed and their results, and state any verification you could not complete and its consequence. Do not claim completion while required verification remains outstanding. |  |
| IC-06 |  |  |  | Treat agreed requirements as binding. If verification reveals an error, contradiction or unsupported requirement, report the evidence and proposed correction before deviating. Do not silently omit functionality, weaken checks or introduce a workaround merely to complete the implementation. |  |
| IC-07 |  |  |  | Implement features as cohesive modules with explicit integration points and limited coupling. Apply this across the backend, frontend, development tooling and deployment configuration. A consuming project must be able to remove an unneeded feature by deleting its implementation and tests and adjusting its documented wiring, configuration and dependencies, without rewriting unrelated features. Keep feature-specific settings, routes, UI, tasks and deployment entries easy to identify. Follow each tool’s normal integration patterns; do not introduce a generic plugin framework, custom dependency container or generation-option matrix solely to make features removable. |  |
| CI-14 | Development | Taskfile | Task discovery | Give public tasks descriptions so `task --list` shows a developer or agent what each does. | [Task guide](https://taskfile.dev/docs/guide/) |
| BE-50 | Authentication | OpenID Connect | Removal | Keep authentication-specific code and its wiring removable without rewriting unrelated application code. |  |

Project-wide rules that follow from these:

- **Prerequisites for the implementer:** the same as SP4–SP6 (git, Task, uv, pnpm, Docker with Compose 2.24.0 or later). `image:check` now also needs ports 9400 (the fixture provider) and 9401 (the browser-telemetry receiver) free, besides 8000.
- **Commands:** every command in this plan is one command, run from the repository root. Backend commands use `uv run --directory template/backend …` or `uv add --directory template/backend …`, frontend commands `pnpm --dir template/frontend …`, application tasks `task --dir template …`. Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** SP7 adds one sentinel use, the Compose project name `spa-template-app-check` in `image:check:auth` (Task 9), exactly as SP4's `image:check` has it. The test sentinels are strings beginning `SENTINEL-`; they are not template sentinels, and nothing SP7 writes contains `spa-template` or `SPA Template` in another form.
- **Tests:** SP2's rules hold: test modules never import each other or `conftest.py`, and shared behaviour is a fixture. SP2's autouse `isolated_environment` additionally removes every `AUTH_*` variable (Task 1), as SP6 does for `SCHEDULER_*`. The provider fixture is loaded by `backend/tests/auth/conftest.py` with `importlib.util`, because `--import-mode=importlib` puts no test directory on `sys.path` (E7-11).
- **Generated client:** every task that changes the OpenAPI schema runs `task --dir template api:generate` before its checks and commits `frontend/openapi.json` and `frontend/src/client/` with the change (FE-12).
- **Formatting:** code blocks fix content, not layout; run `task --dir template format` before `task --dir template check`.
- **Commits:** each task ends green: `task --dir template check`, `task test`, `task verify` and `task --dir template image:check`.

## Review Focus

These are the inputs the designs imply but no unit's own check exercises, ordered by how likely they are to bite a developer or an operator. Each line names the test that pins it.

- **A `next` value that only looks local,** such as `/\evil.test` or `/` followed by a tab and `/evil.test` (browsers drop tabs from URLs, leaving `//evil.test`): sign-in must land on `/`. Pinned by `test_next_must_stay_on_this_origin` (Task 2).
- **A CSRF header carrying non-ASCII bytes:** `secrets.compare_digest` raises `TypeError` for non-ASCII `str` (E7-10), which would be a 500. It must be a 403. Pinned by `test_a_signed_in_unsafe_request_needs_the_session_token` (Task 3).
- **"Sign out" pressed after the session expired:** the browser no longer sends the cookie, so the form's token matches nothing. The user must land on `/`, not on a 403 page. Pinned by `test_signing_out_without_a_session_just_returns_to_root` (Task 4, D7-02).
- **A misconfigured secret at startup:** pydantic's validation errors include the whole input by default, secrets included (E7-09). The error must name the variable and never print its value, in `create_app` and through the launcher. Pinned by `test_enabled_without_required_settings_stops_create_app` and `test_the_launcher_stops_before_serving_without_printing_secrets` (Task 1).
- **Blank `AUTH_…=` lines** in `backend/.env` or a deployment's `.env`, as a copied template leaves them, with authentication off: startup must succeed. Pinned by `test_blank_auth_values_leave_authentication_off` (Task 1).

## File structure

Paths are relative to `template/`.

| Path | Responsibility | Task |
|---|---|---|
| `backend/app/auth/__init__.py`, `backend/app/auth/settings.py` | The package; `AuthSettings` (D7-01) | 1 |
| `backend/app/auth/setup.py` | `add_auth`: settings on `app.state`, Authlib's logger, the OAuth client and `SessionMiddleware`, the CSRF documentation, the router (D7-01) | 1, 2, 3 |
| `backend/app/auth/session.py` | `User`, `AuthSession`, `oidc_client`/`OidcDep`, `current_user`/`CurrentUserDep` (D7-02) | 2 |
| `backend/app/auth/routes.py` | `/auth/login`, `/auth/callback`, `/auth/logout`, `/auth/logged-out`, `/api/auth/session`, `/api/me`, `/api/protected-example` (D7-02) | 2, 4, 5 |
| `backend/app/auth/csrf.py` | `require_csrf_token`, `csrf_protection`, `tokens_match`, `document_csrf_failures` (D7-03) | 3 |
| `backend/app/auth/policy.py` | `is_allowed`, `get_policy`, `PolicyDep` (D7-04) | 5 |
| `backend/app/main.py` | Imports, the CSRF dependency, `add_auth` | 1, 3 |
| `backend/app/frontend.py` | The reserved `/auth/` prefix | 5 |
| `backend/app/logging.py`, `backend/tests/test_redaction.py` | `id_token_hint` in the redacted parameters (core) | 4 |
| `backend/pyproject.toml`, `backend/uv.lock` | `authlib`, `itsdangerous`, `joserfc` | 1 |
| `backend/tests/conftest.py` | The `AUTH_*` isolation in `isolated_environment` | 1 |
| `backend/tests/test_openapi.py` | `create_owner` documents the CSRF 403 | 3 |
| `backend/tests/auth/idp.py` | The test-only provider (D7-06) | 2 |
| `backend/tests/auth/conftest.py` | `idp`, `auth_env`, `app`, `client` (with the sentinel scan), `sign_in`, `read_session` | 2, 6 |
| `backend/tests/auth/test_settings.py`, `test_login.py`, `test_csrf.py`, `test_logout.py`, `test_access.py` | The feature's backend tests | 1–5 |
| `backend/tests/workflow/test_dev.py` | `check:dev`'s first-run authentication assertions (CI-12) | 8 |
| `backend/tests/packaged/compose.auth.yaml` | The authentication-enabled Compose run with the `idp` service (D7-06) | 9 |
| `Taskfile.yml` | The internal `image:check:auth` and its call from `image:check` | 9 |
| `frontend/openapi.json`, `frontend/src/client/` | Regenerated | 2, 3, 5 |
| `frontend/src/auth/login.ts`, `csrf.ts`, `session-guard.ts`, `csrf.test.ts`, `session-guard.test.ts` | The CSRF header, the session guard and their unit tests (D7-03, D7-05) | 7 |
| `frontend/src/auth/access.tsx`, `nav.tsx`, `auth.test.tsx` | Access components, navigation and their browser tests (D7-05) | 8 |
| `frontend/src/routes/_authenticated.tsx`, `frontend/src/routes/_authenticated/protected-example.tsx` | The layout route and the protected example (D7-05) | 8 |
| `frontend/src/main.tsx`, `frontend/vite.config.ts` | The CSRF hook, the session guard's cache callbacks and the `/auth/` proxy | 7 |
| `frontend/src/routes/__root.tsx`, `frontend/src/routeTree.gen.ts` | Sign-out and the protected-example link; the regenerated tree | 8 |
| `frontend/src/telemetry/redact.ts`, `frontend/src/telemetry/redact.test.ts` | `id_token_hint` in the redacted parameters | 4 |
| `frontend/playwright.config.ts`, `frontend/e2e/auth/auth.spec.ts`, `frontend/e2e/packaged/smoke.spec.ts` | The `auth` project and its tests; the auth-off check | 9 |
| `README.md`, `AGENTS.md.tmpl` | `## Authentication` sections (D7-07) | 10 |

---

### Task 1: Authentication settings, dependencies and startup validation

**Decisions:**

- D7-01: `AuthSettings` with the prefix `AUTH_` and the design's fields and defaults; the validator; `create_app` registers the Authlib client named `oidc` and `SessionMiddleware` only when enabled; Authlib's logger at WARNING; the dependencies `authlib`, `itsdangerous` and `joserfc`.
- D0-06: one feature package.
- D0-08: a feature settings class read from the environment only, into which `get_settings()` loads `backend/.env` in development, loaded and validated by `create_app`.
- D0-12: dependency selection.
- D2-01: `create_app` is the integration point.
- D2-03: an invalid setting stops the launcher before Uvicorn serves.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-48 | Authentication | OpenID Connect | Integration | Include Authlib as a runtime dependency and a working OpenID Connect integration in every generated application. Follow Authlib’s documented FastAPI integration. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) |
| BE-52 | Authentication | OpenID Connect | Configuration and enforcement | Preserve first-run startup without provider credentials: authentication is disabled until explicitly enabled by configuration. When enabled, validate required provider and session configuration at startup, enforce access on protected routes and never fall back to unauthenticated access on configuration or provider failure. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) |

**Files:**

- Create: `template/backend/app/auth/__init__.py` (empty), `template/backend/app/auth/settings.py`, `template/backend/app/auth/setup.py`, `template/backend/tests/auth/test_settings.py`
- Modify: `template/backend/pyproject.toml`, `template/backend/uv.lock`, `template/backend/app/main.py`, `template/backend/tests/conftest.py`

**Interfaces:**

- Consumes: SP2's `create_app`, `add_problem_details`, `add_outbound_error_handlers`, the `settings` and `launcher_env` fixtures and the autouse `isolated_environment`.
- Produces:
  - `app.auth.settings.AuthSettings(BaseSettings)` with `model_config = SettingsConfigDict(env_prefix="AUTH_", env_ignore_empty=True, hide_input_in_errors=True)` and these fields: `enabled: bool = False`, `server_metadata_url: HttpUrl | None = None`, `client_id: str | None = None`, `client_secret: SecretStr | None = None`, `session_secret: SecretStr | None = None`, `scopes: str = "openid profile email"`, `session_max_age: PositiveInt = 28800`, `session_https_only: bool = True`.
    - `env_ignore_empty=True`: a blank `AUTH_…=` variable means unset (E5-15, E7-09). `load_dotenv` in development and Compose's `env_file` in a deployment both turn a blank line of a copied `.env` into one, so it starts with authentication off.
    - `hide_input_in_errors=True`: without it pydantic prints the whole input, secrets included, in every validation error (E7-09).
    - A `model_validator(mode="after")` that does nothing when `enabled` is false. Otherwise it raises `ValueError` naming, in this order: `authentication is enabled but <AUTH_… names, comma-separated> is not set` for every one of the four required fields that is `None`; `AUTH_SESSION_SECRET must be at least 32 bytes` when its UTF-8 encoding is shorter; `AUTH_SCOPES must include openid` when the space-separated scopes lack it (without `openid` Authlib requests no ID token, E7-05).
  - `app.auth.setup.add_auth(app: FastAPI, settings: AuthSettings) -> None`:
    1. `app.state.auth_settings = settings`.
    2. `logging.getLogger("authlib").setLevel(logging.WARNING)`, with the comment that Authlib's debug lines can carry tokens (E7-05).
    3. If `settings.enabled`: `app.state.oidc = OAuth().register("oidc", server_metadata_url=str(settings.server_metadata_url), client_id=settings.client_id, client_secret=<secret value>, client_kwargs={"scope": settings.scopes})`, which returns the registered `StarletteOAuth2App` (E7-05); then `app.add_middleware(SessionMiddleware, secret_key=<session secret value>, max_age=settings.session_max_age, same_site="lax", https_only=settings.session_https_only)` (E7-01). Two `assert … is not None` lines narrow the secrets for ty; the validator guarantees them.
    4. Disabled: neither is registered, and `app.state.oidc` does not exist.
  - In `app/main.py`: `from app.auth.settings import AuthSettings`, `from app.auth.setup import add_auth`, and `add_auth(app, AuthSettings())` right after `add_outbound_error_handlers(app)` and before the first `include_router`. SP7 enters nothing into the lifespan.
  - In `tests/conftest.py`, at the end of `isolated_environment`, after SP6's `SCHEDULER_*` deletion:

```python
    for name in [name for name in os.environ if name.startswith("AUTH_")]:
        monkeypatch.delenv(name)
```

- [ ] **Step 1: Add the dependencies**

Run: `uv add --directory template/backend authlib itsdangerous joserfc`

Expected: the newest stable releases are added to `dependencies`; uv excludes pre-releases such as Authlib's `1.10.0b1` (E7-05).

Run: `uv tree --directory template/backend --no-dev --depth 1`

Expected: `authlib`, `itsdangerous` and `joserfc` among the runtime dependencies (BE-48, BT-03).

- [ ] **Step 2: Write the failing tests** in `template/backend/tests/auth/test_settings.py`

The tests build their own applications, because Task 2's `tests/auth/conftest.py` makes the directory's `app` fixture authentication-enabled.

```python
import logging
import subprocess
import sys

import pytest
from pydantic import ValidationError
from starlette.middleware.sessions import SessionMiddleware

from app.auth.settings import AuthSettings
from app.main import create_app

ENABLED = {
    "AUTH_ENABLED": "true",
    "AUTH_SERVER_METADATA_URL": "https://idp.test/.well-known/openid-configuration",
    "AUTH_CLIENT_ID": "client",
    "AUTH_CLIENT_SECRET": "SENTINEL-CLIENT-SECRET",
    "AUTH_SESSION_SECRET": "SENTINEL-SESSION-SECRET-long-enough-for-32-bytes",
}


def session_middleware(app):
    return [middleware for middleware in app.user_middleware if middleware.cls is SessionMiddleware]


def test_authentication_is_off_until_enabled(settings):
    app = create_app(settings)
    assert app.state.auth_settings.enabled is False
    assert session_middleware(app) == []
    assert not hasattr(app.state, "oidc")
    assert logging.getLogger("authlib").level == logging.WARNING
    app.state.engine.dispose()


def test_enabling_registers_the_oidc_client_and_the_session_cookie(settings, monkeypatch):
    for name, value in ENABLED.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("AUTH_SESSION_MAX_AGE", "600")
    app = create_app(settings)
    assert (app.state.oidc.name, app.state.oidc.client_id, app.state.oidc.client_kwargs) == ("oidc", "client", {"scope": "openid profile email"})
    (middleware,) = session_middleware(app)
    assert middleware.kwargs == {"secret_key": ENABLED["AUTH_SESSION_SECRET"], "max_age": 600, "same_site": "lax", "https_only": True}
    app.state.engine.dispose()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"AUTH_CLIENT_SECRET": None}, "AUTH_CLIENT_SECRET is not set"),
        ({"AUTH_SERVER_METADATA_URL": None, "AUTH_CLIENT_ID": None}, "AUTH_SERVER_METADATA_URL, AUTH_CLIENT_ID is not set"),
        ({"AUTH_SESSION_SECRET": "SENTINEL-short"}, "AUTH_SESSION_SECRET must be at least 32 bytes"),
        ({"AUTH_SCOPES": "profile email"}, "AUTH_SCOPES must include openid"),
    ],
    ids=["missing-secret", "missing-provider", "short-session-secret", "no-openid-scope"],
)
def test_enabled_without_required_settings_stops_create_app(settings, monkeypatch, change, message):
    for name, value in (ENABLED | change).items():
        if value is not None:
            monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError, match=message) as caught:
        create_app(settings)
    assert "SENTINEL" not in str(caught.value)


def test_the_launcher_stops_before_serving_without_printing_secrets(launcher_env, tmp_path):
    env = launcher_env(AUTH_ENABLED="true", AUTH_CLIENT_SECRET="SENTINEL-CLIENT-SECRET", AUTH_SESSION_SECRET="SENTINEL-short")
    result = subprocess.run([sys.executable, "-m", "app.launcher"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60, check=False)
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "AUTH_SERVER_METADATA_URL" in output
    assert "SENTINEL" not in output
    assert "Uvicorn running" not in output


def test_blank_auth_values_leave_authentication_off(monkeypatch):
    for name in ("AUTH_ENABLED", "AUTH_CLIENT_SECRET", "AUTH_SERVER_METADATA_URL"):
        monkeypatch.setenv(name, "")  # what load_dotenv or Compose's env_file sets for a blank line
    monkeypatch.setenv("AUTH_SCOPES", "openid")
    settings = AuthSettings()
    assert (settings.enabled, settings.client_secret, settings.server_metadata_url, settings.scopes) == (False, None, None, "openid")
```

What the tests prove:

- First-run startup without provider credentials, with neither the client nor the session middleware registered (BE-52).
- The documented FastAPI integration: one Authlib client from the discovery URL and Starlette's session middleware with the design's cookie options (BE-48, E7-01).
- Validation at startup, through `create_app` and through the real launcher, which exits non-zero before Uvicorn serves (BE-52, D2-03), and that no secret is echoed (Review Focus).
- D0-08's environment source: blank `AUTH_…=` variables, which `load_dotenv` and Compose's `env_file` set from a copied `.env`, count as unset.

- [ ] **Step 3: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/auth/test_settings.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.auth'`.

- [ ] **Step 4: Implement `AuthSettings`, `add_auth`, the `create_app` lines and the isolation block**

Exactly as the Interfaces block gives them.

- [ ] **Step 5: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/auth/test_settings.py -v`

Expected: all pass. The launcher's process ends with the uncaught `ValidationError` traceback on stderr, naming the variables but no value, and exit status 1 (E7-09).

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; `check:api` shows no diff, because no route was added.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: Playwright `5 passed`, the contract tests passing, pytest `11 passed`. The image now installs the three packages, with authentication off.

- [ ] **Step 7: Commit**

```bash
git add template/backend/pyproject.toml template/backend/uv.lock template/backend/app/auth template/backend/app/main.py template/backend/tests/conftest.py template/backend/tests/auth/test_settings.py
```

```bash
git commit -m "feat(auth): add authentication settings validated at startup"
```

---

### Task 2: The identity-provider fixture, sign-in and the session API

**Decisions:**

- D7-02: `GET /auth/login?next=…`, `GET /auth/callback`, `GET /api/auth/session` (`get_session`) and `GET /api/me` (`get_current_user`); the `next` rule; the fresh session; 400 and 502 with no session on failure.
- D7-06: the fixture provider and its sentinels, served by Uvicorn on a thread with its access log off.
- D7-01: the registered client and the session cookie.
- D0-07: `/auth/…` routes are excluded from OpenAPI, `/api/…` routes are in it.
- D2-04: errors are Problem Details through SP2's `HTTPException` handler.
- D2-05: operation IDs are function names, every operation is tagged and declares its error statuses.
- D2-08: an unreachable provider is a 502 through SP2's httpx2 handlers (E7-04).
- D3-05: `task api:generate` regenerates the committed schema and client.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-48 | Authentication | OpenID Connect | Integration | Include Authlib as a runtime dependency and a working OpenID Connect integration in every generated application. Follow Authlib’s documented FastAPI integration. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) |
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-52 | Authentication | OpenID Connect | Configuration and enforcement | Preserve first-run startup without provider credentials: authentication is disabled until explicitly enabled by configuration. When enabled, validate required provider and session configuration at startup, enforce access on protected routes and never fall back to unauthenticated access on configuration or provider failure. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) |
| BE-55 | Authentication | OpenID Connect | Verification | Test the implemented flows and failure cases with a controlled identity-provider fixture rather than requiring a real provider account. Extend the existing authentication fixture with sentinel credentials, tokens and authorization codes; verify their absence from generated frontend and backend logs and traces, including container output. Check container output from the running packaged image after the login flow’s callback, carrying a sentinel authorization code, has passed through its launcher-started Uvicorn server, because in-process TestClient requests bypass Uvicorn’s access log. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) · [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |

**Files:**

- Create: `template/backend/tests/auth/idp.py`, `template/backend/tests/auth/conftest.py`, `template/backend/app/auth/session.py`, `template/backend/app/auth/routes.py`, `template/backend/tests/auth/test_login.py`
- Modify: `template/backend/app/auth/setup.py`, `template/frontend/openapi.json`, `template/frontend/src/client/` (generated)

**Interfaces:**

- Consumes: Task 1's `AuthSettings`, `add_auth` and `app.state.oidc`; SP2's `HTTPException` handler, the httpx2 handlers, `error_responses`, and the `settings`, `app` and `logs` fixtures.
- Produces, in `tests/auth/idp.py` (test-only; it imports only runtime dependencies, so the image can run it, D7-06):
  - Constants: `CLIENT_ID = "fixture-client"`, `CLIENT_SECRET = "SENTINEL-CLIENT-SECRET-c41d7e9a"`, `SESSION_SECRET = "SENTINEL-SESSION-SECRET-7f2b9c4e1a6d8f3b5e0c2a9d"` (the application's session secret in every test run, so the scans look for it too), `ACCESS_TOKEN = "SENTINEL-ACCESS-TOKEN-93b1f0d6"`, `CODE_PREFIX = "SENTINEL-CODE-"`, and `USERS = {"a": {"sub": "user-a", "name": "Ada Fixture", "email": "ada@example.test"}, "b": {"sub": "user-b", "name": "Bea Fixture", "email": "bea@example.test"}}`.
  - `class Provider` with `__init__(self, browser_url: str, server_url: str, *, end_session: bool = True)`, the attributes `end_session`, `key` (`joserfc.jwk.RSAKey.generate_key(2048, parameters={"kid": "fixture", "use": "sig", "alg": "RS256"})`), `codes: dict[str, dict[str, str]]`, `issued: list[str]` (every ID token it issued) and `app`, a Starlette application with these routes, each an `async` method:
    - `GET /.well-known/openid-configuration`: `issuer` and `token_endpoint`, `jwks_uri` at `server_url`; `authorization_endpoint` at `browser_url`; `response_types_supported: ["code"]`, `subject_types_supported: ["public"]`, `id_token_signing_alg_values_supported: ["RS256"]`; and `end_session_endpoint` at `browser_url` only while `end_session` is true, read per request.
    - `GET /authorize`: the user is the `idp_user` cookie (`a` by default, `b` for the second user); it stores `{user, nonce, redirect_uri}` under `CODE_PREFIX + secrets.token_hex(8)` and redirects (302) to `redirect_uri` with `code` and `state`.
    - `POST /token`: the body is parsed with `urllib.parse.parse_qs`, because Starlette's form parser needs `python-multipart`, which the application does not have; it requires `Authorization: Basic base64("fixture-client:" + CLIENT_SECRET)` (Authlib's default `client_secret_basic`) or answers 401 `{"error": "invalid_client"}`; it pops the code and requires the same `redirect_uri` or answers 400 `{"error": "invalid_grant"}`; otherwise it signs `{iss: server_url, aud: CLIENT_ID, iat, exp: iat + 300, nonce, **USERS[user]}` with `joserfc.jwt.encode({"alg": "RS256", "kid": "fixture"}, claims, key)`, appends it to `issued`, and answers `{"access_token": ACCESS_TOKEN, "token_type": "Bearer", "expires_in": 300, "id_token": …}`.
    - `GET /jwks`: `{"keys": [key.as_dict(private=False)]}`.
    - `GET /end-session`: requires an `id_token_hint` it issued (else 400) and redirects (302) to `post_logout_redirect_uri` with `state`.
    - `GET /issued`: `issued` as JSON, for the packaged scan (Task 9).
  - `main() -> None`, guarded by `if __name__ == "__main__":`, runs `uvicorn.run(Provider(<IDP_BROWSER_URL>, <IDP_SERVER_URL>).app, host="0.0.0.0", port=<IDP_PORT>, access_log=False)`; the variables default to `http://127.0.0.1:9400`, `http://127.0.0.1:9400` and `9400`.
- Produces, in `tests/auth/conftest.py`:
  - Module level: the provider module loaded as `idp_module` with `importlib.util.spec_from_file_location("idp", Path(__file__).with_name("idp.py"))`, `module_from_spec` and `exec_module` (two `assert`s narrow the spec and its loader for ty), because `--import-mode=importlib` makes `import idp` fail (E7-11).
  - A dataclass `Idp` with `url: str`, `provider: Any` and `cookies: list[str]` (session-cookie values seen, for the scan).
  - `idp`: picks a free port, starts `uvicorn.Server(uvicorn.Config(provider.app, host="127.0.0.1", port=port, access_log=False, log_config=None))` with `server.run` on a daemon thread, waits up to 10 s for `server.started`, yields `Idp(url, provider, [])`, then sets `should_exit` and joins the thread. `access_log=False` keeps the provider's own request lines out of the logs the scan reads (D7-06), and `log_config=None` keeps its records on SP2's pipeline.
  - `auth_env`: sets `AUTH_ENABLED=true`, `AUTH_SERVER_METADATA_URL=<idp.url>/.well-known/openid-configuration`, `AUTH_CLIENT_ID`, `AUTH_CLIENT_SECRET`, `AUTH_SESSION_SECRET` from the module's constants, and `AUTH_SESSION_HTTPS_ONLY=false`, because `TestClient` talks to `http://testserver` and a `Secure` cookie would never come back. Task 6 adds the telemetry variables here.
  - `app(auth_env, app)`: overrides SP2's fixture for this directory and returns the parent's application, now authentication-enabled. pytest resolves a same-named parent fixture, and SP2's `logs` and `sessions` then use this one (E7-21).
  - `client(app, logs, idp)`: yields `TestClient(app, follow_redirects=False)` entered as a context manager. Task 6 adds the scan after it exits.
  - `sign_in`: returns `run(client: TestClient, user: str = "a", next: str | None = None) -> httpx2.Response`. It GETs `/auth/login` (with `next` when given) and asserts 302; GETs the `Location` with `httpx2.get(…, cookies={"idp_user": user})` and asserts 302; GETs that `Location` with `client` and returns the response; and appends `client.cookies.get("session")` to `idp.cookies` when set.
  - `read_session`: returns `read(client: TestClient) -> dict[str, Any]`, the session cookie's payload, `json.loads(base64.b64decode(value.split(".")[0]))`, or `{}` without a cookie. Starlette's cookie is base64 JSON, signed but readable (E7-01).
- Produces, in `app.auth.session`:
  - `User(BaseModel)`: `sub: str`, `name: str | None = None`, `email: str | None = None`.
  - `AuthSession(BaseModel)` with `model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)` (`to_camel` from `pydantic.alias_generators`): `enabled: bool`, `authenticated: bool`, `user: User | None = None`, `csrf_token: str | None = None`, `expires_at: int | None = None`. FastAPI serializes and documents it as `{enabled, authenticated, user, csrfToken, expiresAt}` (E7-08).
  - `oidc_client(request: Request) -> StarletteOAuth2App`: raises `HTTPException(403, "Authentication is disabled.")` when `request.app.state.auth_settings.enabled` is false, otherwise returns `request.app.state.oidc`; `OidcDep = Annotated[StarletteOAuth2App, Depends(oidc_client)]`.
  - `current_user(request: Request) -> User`: 403 `Authentication is disabled.` when disabled; `HTTPException(401, "Sign in first.")` when the session has no `user` or its `expires_at` is not in the future (`time.time()`); otherwise `User(**session["user"])`. `CurrentUserDep = Annotated[User, Depends(current_user)]`.
- Produces, in `app.auth.routes`: `router = APIRouter(tags=["auth"])`, a module-level `logger = structlog.get_logger(__name__)`, and:
  - `local_path(value: str | None) -> str`: `value` when it starts with `/`, does not start with `//` or `/\`, and contains no character below U+0020 and no U+007F; otherwise `"/"`. A string starting with `/` cannot carry a scheme. Browsers remove tabs and newlines from URLs, so `/` + tab + `/evil.test` would become `//evil.test` (Review Focus).
  - `login(request: Request, oidc: OidcDep, next: str | None = None) -> RedirectResponse` at `GET /auth/login`, `include_in_schema=False`: `response = await oidc.authorize_redirect(request, request.url_for("callback"))`, then `request.session["next"] = local_path(next)`, then `return response`. Storing `next` only after the provider's metadata has loaded means a 502 sets no cookie (E7-11).
  - `callback(request: Request, oidc: OidcDep) -> RedirectResponse` at `GET /auth/callback`, `include_in_schema=False`. It calls `await oidc.authorize_access_token(request)` inside `try`; on `OAuthError` (from `authlib.integrations.starlette_client`) or `JoseError` (from `joserfc.errors`) it logs `logger.warning("sign-in failed", error=exc.error)` and raises `HTTPException(400, "Sign-in failed.")` from it. Both classes carry a short `error` code and no token (E7-05). httpx2 failures propagate to SP2's handlers, so an unreachable provider is 502 or 504. On success:
    1. `next_path = request.session.get("next", "/")`.
    2. `request.session.clear()`, so nothing from before sign-in survives (E7-02, login CSRF and fixation).
    3. `request.session.update(user=User.model_validate(dict(token["userinfo"])).model_dump(), id_token=token["id_token"], csrf_token=secrets.token_urlsafe(32), expires_at=int(time.time()) + request.app.state.auth_settings.session_max_age)`.
    4. `return RedirectResponse(next_path, status_code=303)`.
  - `get_session(request: Request) -> AuthSession` at `GET /api/auth/session`, always 200. The session is `request.scope.get("session") or {}`, because the middleware is absent when authentication is disabled and `request.session` would raise (E7-07). Authenticated means a `user` and a future `expires_at`; then it returns every field, otherwise `AuthSession(enabled=<setting>, authenticated=False)`.
  - `get_current_user(user: CurrentUserDep) -> User` at `GET /api/me`, `responses=error_responses(401, 403)`.
  - `add_auth` now calls `app.include_router(routes.router)` for every configuration, so the schema never depends on settings (D2-05).

- [ ] **Step 1: Write the provider, the fixtures and the failing tests**

Write `tests/auth/idp.py` and `tests/auth/conftest.py` as the Interfaces block gives them. Then `tests/auth/test_login.py`:

```python
import socket
import time
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ADA = {"sub": "user-a", "name": "Ada Fixture", "email": "ada@example.test"}


def test_login_redirects_to_the_provider_with_state_nonce_and_the_callback(client, idp, read_session):
    response = client.get("/auth/login", params={"next": "/protected-example?tab=1"})
    assert response.status_code == 302
    location = urlsplit(response.headers["location"])
    query = parse_qs(location.query)
    assert f"{location.scheme}://{location.netloc}{location.path}" == f"{idp.url}/authorize"
    assert (query["response_type"], query["client_id"], query["scope"]) == (["code"], ["fixture-client"], ["openid profile email"])
    assert query["redirect_uri"] == ["http://testserver/auth/callback"]
    assert query["nonce"]
    session = read_session(client)
    assert session["next"] == "/protected-example?tab=1"
    assert f"_state_oidc_{query['state'][0]}" in session


def test_the_callback_starts_a_fresh_session_and_returns_to_next(client, sign_in, read_session):
    response = sign_in(client, next="/protected-example?tab=1")
    assert (response.status_code, response.headers["location"]) == (303, "/protected-example?tab=1")
    session = read_session(client)
    assert sorted(session) == ["csrf_token", "expires_at", "id_token", "user"]
    assert client.get("/api/me").json() == ADA
    state = client.get("/api/auth/session").json()
    assert state == {"enabled": True, "authenticated": True, "user": ADA, "csrfToken": session["csrf_token"], "expiresAt": session["expires_at"]}
    assert time.time() + 28800 - 5 < state["expiresAt"] <= time.time() + 28800


def test_the_session_endpoint_answers_anonymous_visitors(client):
    response = client.get("/api/auth/session")
    assert (response.status_code, response.json()) == (200, {"enabled": True, "authenticated": False, "user": None, "csrfToken": None, "expiresAt": None})
    assert client.get("/api/me").status_code == 401


@pytest.mark.parametrize(
    "target",
    ["//evil.test", "https://evil.test/x", "/\\evil.test", "/\t/evil.test", "evil.test", ""],
    ids=["protocol-relative", "absolute", "backslash", "tab", "relative", "empty"],
)
def test_next_must_stay_on_this_origin(client, sign_in, target):
    assert sign_in(client, next=target).headers["location"] == "/"


def test_signing_in_as_another_user_replaces_the_session(client, sign_in, read_session):
    sign_in(client)
    first = read_session(client)["csrf_token"]
    sign_in(client, user="b")
    assert client.get("/api/me").json()["sub"] == "user-b"
    assert read_session(client)["csrf_token"] != first


def test_an_expired_or_tampered_cookie_is_refused(auth_env, settings, sign_in, monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_MAX_AGE", "1")
    app = create_app(settings)
    with TestClient(app, follow_redirects=False) as client:
        sign_in(client)
        assert client.get("/api/me").status_code == 200
        cookie = client.cookies["session"]
        client.cookies.clear()
        client.cookies.set("session", cookie)
        assert client.get("/api/me").status_code == 200  # setting a cookie by hand works
        client.cookies.clear()
        client.cookies.set("session", cookie[:-1] + ("A" if cookie[-1] != "A" else "B"))
        assert client.get("/api/me").status_code == 401
        time.sleep(2.1)  # past AUTH_SESSION_MAX_AGE, in whole seconds as itsdangerous measures it
        client.cookies.clear()
        client.cookies.set("session", cookie)  # a replayed, expired cookie
        assert client.get("/api/me").status_code == 401
    app.state.engine.dispose()


def test_provider_and_validation_failures_never_create_a_session(client, idp):
    to_provider = client.get("/auth/login")
    callback = httpx2.get(to_provider.headers["location"]).headers["location"]
    code = parse_qs(urlsplit(callback).query)["code"][0]
    wrong_state = client.get(callback.replace("state=", "state=x"))
    provider_error = client.get("/auth/callback", params={"error": "access_denied", "state": "s"})
    idp.provider.codes[code]["nonce"] = "not-the-nonce-the-application-sent"
    wrong_nonce = client.get(callback)
    replayed = client.get(callback)
    for response in (wrong_state, provider_error, wrong_nonce, replayed):
        assert (response.status_code, response.headers["content-type"]) == (400, "application/problem+json")
        assert response.json()["detail"] == "Sign-in failed."
    assert client.get("/api/auth/session").json()["authenticated"] is False


def test_an_unreachable_provider_is_a_502_without_a_cookie(auth_env, settings, monkeypatch):
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
    monkeypatch.setenv("AUTH_SERVER_METADATA_URL", f"http://127.0.0.1:{port}/.well-known/openid-configuration")
    app = create_app(settings)
    with TestClient(app, follow_redirects=False) as client:
        response = client.get("/auth/login")
    assert (response.status_code, response.headers["content-type"]) == (502, "application/problem+json")
    assert "set-cookie" not in response.headers
    app.state.engine.dispose()


def test_the_api_is_documented_and_the_browser_routes_are_not(app):
    schema = app.openapi()
    assert {"/api/auth/session", "/api/me"} <= schema["paths"].keys()
    assert not [path for path in schema["paths"] if path.startswith("/auth/")]
    assert {"enabled", "authenticated", "user", "csrfToken", "expiresAt"} == schema["components"]["schemas"]["AuthSession"]["properties"].keys()
    me = schema["paths"]["/api/me"]["get"]
    assert (me["operationId"], set(me["responses"])) == ("get_current_user", {"200", "401", "403", "500"})
```

What the tests prove, against the design's §7:

- The documented Authlib flow: the redirect with state and nonce, the callback URL from `url_for`, a session established by the callback, and `next` kept through sign-in (BE-48, BE-49, FE-58's backend half).
- Login CSRF and fixation: the callback replaces any earlier session (E7-02).
- Open-redirect attempts land on `/` (Review Focus).
- `/api/me` answers 200, then 401 for a tampered cookie and for an expired one replayed (BE-49, BE-52).
- Failures establish no session: a forged state, a provider error, an ID token whose nonce does not match, a replayed code, and an unreachable provider (BE-52).
- The fixture provider stands in for a real account, with sentinel credentials (BE-55).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/auth/test_login.py -v`

Expected: FAIL. The conftest and the provider load, but `/auth/login` and `/api/…` answer 404 problems, so every test fails at its first status assertion or at `sign_in`'s `302`.

- [ ] **Step 3: Implement `app/auth/session.py`, `app/auth/routes.py` and the router inclusion**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/auth -v`

Expected: all pass, Task 1's tests included. The `sign-in failed` warnings carry `error=mismatching_state`, `access_denied` and `invalid_claim` (E7-11).

- [ ] **Step 5: Regenerate the client and run the checks**

Run: `task --dir template api:generate`

Expected: `openapi.json` gains `get_session` and `get_current_user` and the `AuthSession` and `User` schemas; the client gains `getSession`, `getCurrentUser`, `getSessionOptions`, `getSessionQueryKey`, `getCurrentUserOptions` and `getCurrentUserQueryKey` (E7-13).

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass, `check:api` included.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/auth template/backend/tests/auth template/frontend/openapi.json template/frontend/src/client
```

```bash
git commit -m "feat(auth): sign in through OpenID Connect against a fixture provider"
```

---

### Task 3: CSRF protection and its OpenAPI documentation

**Decisions:**

- D7-03: the dependency on `FastAPI(dependencies=[…])`, the unsafe-method and `/api/` scope, the authenticated-session condition, `X-CSRF-Token` compared with `secrets.compare_digest`, the 403 problem, the `openapi()` extension, and anonymous and disabled requests unaffected.
- D2-04: the 403 is a Problem Details response.
- D2-05: the schema documents the error and does not depend on settings.
- D0-06: the `create_app` lines.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-04 | API | Errors | OpenAPI contract | Describe the actual error status, media type and body in the operation’s OpenAPI responses. | [Additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/) · [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) |

BE-04 stays SP2's unit; this task keeps it true for the CSRF failure.

**Files:**

- Create: `template/backend/app/auth/csrf.py`, `template/backend/tests/auth/test_csrf.py`
- Modify: `template/backend/app/main.py`, `template/backend/app/auth/setup.py`, `template/backend/tests/test_openapi.py`, `template/frontend/openapi.json`, `template/frontend/src/client/` (generated)

**Interfaces:**

- Consumes: Task 2's session contents and fixtures; SP2's `error_responses`, the `owners` routes and `tests/test_openapi.py`.
- Produces, in `app.auth.csrf`:
  - `SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})`.
  - `tokens_match(supplied: str, expected: str | None) -> bool`: false for an empty `expected`, otherwise `secrets.compare_digest(supplied.encode(), str(expected).encode())`, with the comment that `compare_digest` rejects non-ASCII `str` and a header may carry any latin-1 text (E7-10).
  - `require_csrf_token(request: Request) -> None`: returns for a safe method or a path not starting `/api/`; returns when `request.scope.get("session")` is empty or has no `user` (no middleware when disabled, E7-07); otherwise raises `HTTPException(403, "Missing or invalid CSRF token.")` unless `tokens_match(request.headers.get("x-csrf-token", ""), session.get("csrf_token"))`. It reads the header from `request`, not as a `Header` parameter, so no operation gains a parameter in OpenAPI.
  - `csrf_protection = Depends(require_csrf_token)`, at module level, so `create_app` needs no `Depends` import and Ruff's B008 does not apply (E2-21).
  - `document_csrf_failures(app: FastAPI) -> None`: wraps the current `app.openapi` as SP2's interface says. On every call it calls the wrapped method, then for every path starting `/api/` and every method not in `SAFE_METHODS` it does `operation["responses"].setdefault("403", error_responses(403)[403])`, and returns the schema. The `setdefault`s are idempotent, and FastAPI's own `app.openapi_schema` cache, which it rebuilds when routes change, keeps repeat calls cheap.
- `add_auth` calls `document_csrf_failures(app)` for every configuration, before including the router.
- In `app/main.py`: `from app.auth.csrf import csrf_protection`, and `dependencies=[csrf_protection]` in the `FastAPI(...)` call. FastAPI applies application dependencies to routes in included routers (E7-08).
- In `tests/test_openapi.py`, `test_owners_operations_are_named_after_their_functions` adds the CSRF 403 to its exact check:

```python
    assert {"201", "403", "409", "422", "500"} == by_id["create_owner"]["responses"].keys()
```

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/auth/test_csrf.py`

```python
from app.main import create_app

OWNER = {"name": "Csrf Owner", "pets": []}


def test_anonymous_unsafe_requests_need_no_token(client):
    assert client.post("/api/owners", json=OWNER).status_code == 201


def test_a_signed_in_unsafe_request_needs_the_session_token(client, sign_in, read_session):
    sign_in(client)
    token = read_session(client)["csrf_token"]
    missing = client.post("/api/owners", json=OWNER)
    assert (missing.status_code, missing.headers["content-type"], missing.json()["detail"]) == (403, "application/problem+json", "Missing or invalid CSRF token.")
    assert client.post("/api/owners", json=OWNER, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert client.post("/api/owners", json=OWNER, headers={"X-CSRF-Token": "café".encode("latin-1")}).status_code == 403
    assert client.post("/api/owners", json=OWNER, headers={"X-CSRF-Token": token}).status_code == 201
    assert client.get("/api/owners").status_code == 200


def test_unsafe_operations_document_the_csrf_403(app):
    for path, item in app.openapi()["paths"].items():
        for method, operation in item.items():
            if path.startswith("/api/") and method not in {"get", "head", "options"}:
                assert operation["responses"]["403"]["content"] == {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}
    assert "403" not in app.openapi()["paths"]["/api/owners"]["get"]["responses"]


def test_the_schema_is_the_same_with_authentication_off(app, settings, monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "false")
    disabled = create_app(settings)
    assert disabled.openapi() == app.openapi()
    disabled.state.engine.dispose()
```

What the tests prove (BE-49, BE-04, D7-03): a signed-in unsafe request needs the session's token in `X-CSRF-Token`, a wrong or non-ASCII one is a 403 problem rather than a 500 (Review Focus), the right one succeeds, safe and anonymous requests are unaffected, and the schema describes the 403 without depending on settings. Disabled mode is covered in Task 5.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/auth/test_csrf.py -v`

Expected: `test_a_signed_in_unsafe_request_needs_the_session_token` fails with 201 where 403 was expected, and `test_unsafe_operations_document_the_csrf_403` with `KeyError: '403'`.

- [ ] **Step 3: Implement `app/auth/csrf.py`, the `create_app` lines, the `add_auth` call and the `test_openapi.py` change**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/auth tests/test_openapi.py -v`

Expected: all pass.

- [ ] **Step 5: Regenerate the client and run the checks**

Run: `task --dir template api:generate`

Expected: `create_owner` documents 403 in `openapi.json`, and the client's error types gain it.

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. SP3's contract tests still create owners: their requests are anonymous.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6; the packaged suites' anonymous owner writes still succeed.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/auth template/backend/app/main.py template/backend/tests/auth/test_csrf.py template/backend/tests/test_openapi.py template/frontend/openapi.json template/frontend/src/client
```

```bash
git commit -m "feat(auth): require the CSRF token on signed-in unsafe API requests"
```

---

### Task 4: Sign-out from the application and the provider

**Decisions:**

- D7-02: `POST /auth/logout` with its form token, the stored ID token, the cleared session, RP-initiated logout when the metadata has `end_session_endpoint` and `/` otherwise, and `GET /auth/logged-out`, which validates the logout response, leaves the session empty and redirects to `/`.
- D7-06: the provider's `/end-session` and its switch.
- D5-05: a new sensitive authentication URL parameter goes into both redaction lists, which stay core.
- D2-04: the 403 and 400 problems.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-51 | Authentication | OpenID Connect | Logout | Sign out with a same-origin HTML form POST to the backend logout endpoint, a navigation rather than a generated-client call, so the browser can follow a redirect to the provider. The endpoint takes the stored ID token and clears the session. When the provider’s discovery metadata advertises `end_session_endpoint`, it then ends the provider session through Authlib’s documented RP-initiated logout, whose post-logout endpoint redirects to `/`; otherwise, because `logout_redirect` raises an error without that metadata, it redirects to `/`. Verify both paths with the identity-provider fixture. | [Authlib RP-initiated logout](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html#rp-initiated-logout) · [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html) |
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |

BE-25 stays SP5's unit; this task adds the logout flow's one sensitive parameter.

**Files:**

- Create: `template/backend/tests/auth/test_logout.py`
- Modify: `template/backend/app/auth/routes.py`, `template/backend/app/logging.py`, `template/backend/tests/test_redaction.py`, `template/frontend/src/telemetry/redact.ts`, `template/frontend/src/telemetry/redact.test.ts`

**Interfaces:**

- Consumes: Task 2's routes and fixtures and Task 3's `tokens_match`; SP5's `SENSITIVE_QUERY_PARAMETERS` lists and their tests.
- Produces, in `app.auth.routes`:
  - `logout(request: Request, oidc: OidcDep) -> RedirectResponse` at `POST /auth/logout`, `include_in_schema=False`:
    1. A session without `user` returns `RedirectResponse("/", status_code=303)`: there is nothing to sign out of, and a form posted after the cookie expired carries a token that matches nothing (Review Focus, D7-02).
    2. `form = parse_qs((await request.body()).decode(errors="replace"))`; unless `tokens_match(form.get("csrf_token", [""])[0], session.get("csrf_token"))`, raise `HTTPException(403, "Missing or invalid CSRF token.")`. The standard library parses the one field, so no form-parsing dependency is added (E7-10).
    3. `id_token = session.get("id_token")`, then `session.clear()`.
    4. If `(await oidc.load_server_metadata()).get("end_session_endpoint")` is empty, return `RedirectResponse("/", status_code=303)`, because `logout_redirect` raises `RuntimeError` without it (E7-06).
    5. Otherwise `return await oidc.logout_redirect(request, post_logout_redirect_uri=str(request.url_for("logged_out")), id_token_hint=id_token)`, Authlib's documented call, which stores a logout `state` in the session (E7-04).
  - `logged_out(request: Request, oidc: OidcDep) -> RedirectResponse` at `GET /auth/logged-out`, `include_in_schema=False`: `await oidc.validate_logout_response(request)`, which validates `state` and also removes the logout state it stored, so the session is empty and the cookie is deleted (E7-06); on `OAuthError`, `HTTPException(400, "Sign-out could not be confirmed.")` from it; then `RedirectResponse("/", status_code=303)`. `/auth/logged-out` is the post-logout URI, which then redirects to `/`, as D7-02, BE-51 and D7-07 say (the SP7 design's §7 says the same).
- `id_token_hint` joins `SENSITIVE_QUERY_PARAMETERS` in `backend/app/logging.py` and in `frontend/src/telemetry/redact.ts`, as SP5's interface asks for any new parameter. The end-session URL carries the ID token, and any httpx2 client that follows it logs the URL: the tests' own client does (E7-11), and so would application code that called a provider's endpoint. The provider fixture's access log stays off as D7-06 says.

- [ ] **Step 1: Write the failing tests**

`tests/auth/test_logout.py`:

```python
from urllib.parse import parse_qs, urlsplit

import httpx2


def test_logout_ends_the_provider_session_and_returns_to_root(client, sign_in, idp, read_session):
    sign_in(client)
    session = read_session(client)
    response = client.post("/auth/logout", data={"csrf_token": session["csrf_token"]})
    assert response.status_code == 302
    location = urlsplit(response.headers["location"])
    query = parse_qs(location.query)
    assert f"{location.scheme}://{location.netloc}{location.path}" == f"{idp.url}/end-session"
    assert query["id_token_hint"] == [session["id_token"]]
    assert query["post_logout_redirect_uri"] == ["http://testserver/auth/logged-out"]
    assert [key for key in read_session(client) if not key.startswith("_state_oidc_")] == []
    back = httpx2.get(response.headers["location"])
    done = client.get(back.headers["location"])
    assert (done.status_code, done.headers["location"]) == (303, "/")
    assert "expires=Thu, 01 Jan 1970 00:00:00 GMT" in done.headers["set-cookie"]
    assert read_session(client) == {}
    assert client.get("/api/me").status_code == 401


def test_without_end_session_endpoint_logout_returns_to_root(client, sign_in, idp, read_session):
    idp.provider.end_session = False  # before the first request: Authlib caches the metadata it loads
    sign_in(client)
    response = client.post("/auth/logout", data={"csrf_token": read_session(client)["csrf_token"]})
    assert (response.status_code, response.headers["location"]) == (303, "/")
    assert read_session(client) == {}
    assert client.get("/api/me").status_code == 401


def test_logout_needs_the_form_token(client, sign_in):
    sign_in(client)
    for data in ({"csrf_token": "wrong"}, {}):
        response = client.post("/auth/logout", data=data)
        assert (response.status_code, response.headers["content-type"]) == (403, "application/problem+json")
    assert client.get("/api/me").status_code == 200


def test_signing_out_without_a_session_just_returns_to_root(client):
    response = client.post("/auth/logout", data={"csrf_token": "left over from an expired page"})
    assert (response.status_code, response.headers["location"]) == (303, "/")


def test_an_unconfirmed_sign_out_is_a_400(client):
    response = client.get("/auth/logged-out", params={"state": "not-ours"})
    assert (response.status_code, response.json()["detail"]) == (400, "Sign-out could not be confirmed.")
```

In `tests/test_redaction.py`, add this case to `test_redact_query`'s parameters:

```python
    ("id_token_hint=h&post_logout_redirect_uri=%2Fauth%2Flogged-out", "id_token_hint=REDACTED&post_logout_redirect_uri=%2Fauth%2Flogged-out"),
```

In `frontend/src/telemetry/redact.test.ts`, add this case to the table:

```ts
  ['https://idp.test/end-session?id_token_hint=h&state=s', 'https://idp.test/end-session?id_token_hint=REDACTED&state=REDACTED'],
```

What the tests prove: both of BE-51's paths with the fixture provider, the stored ID token as the hint, the session cleared either way and emptied by the post-logout endpoint (E7-04), the form token required (BE-49), and an expired page's sign-out landing on `/` (Review Focus).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/auth/test_logout.py tests/test_redaction.py -v`

Expected: the logout and post-logout tests fail with 404 problems, because neither route exists yet, and the new redaction case fails with `id_token_hint=h` left unredacted.

Run: `pnpm --dir template/frontend exec vitest run --project unit src/telemetry/redact.test.ts`

Expected: the new case fails the same way.

- [ ] **Step 3: Implement `logout`, `logged_out` and the two list entries**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/auth tests/test_redaction.py -v`

Expected: all pass.

Run: `pnpm --dir template/frontend exec vitest run --project unit src/telemetry/redact.test.ts`

Expected: all pass.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; `check:api` shows no diff, because the new routes are excluded from OpenAPI.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/auth/routes.py template/backend/app/logging.py template/backend/tests/test_redaction.py template/backend/tests/auth/test_logout.py template/frontend/src/telemetry/redact.ts template/frontend/src/telemetry/redact.test.ts
```

```bash
git commit -m "feat(auth): sign out of the application and the provider"
```

---

### Task 5: Deny by default, the protected example, disabled mode and the reserved `/auth/` prefix

**Decisions:**

- D7-04: `is_allowed` returns `False` and is provided through `PolicyDep`, which tests replace with FastAPI's dependency overrides; no other hook.
- D7-02: `GET /api/protected-example` (`get_protected_example`) with 401 and 403; every protected operation refuses while authentication is disabled; SP4's reserved prefixes gain `/auth/`.
- D4-03: `RESERVED_PREFIXES` and the frontend router's `not_reserved` dependency.
- D0-07: unknown `/auth/` paths keep the API's errors in production.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-53 | Authentication | OpenID Connect | Default access | While authentication is disabled, protected operations and protected React routes refuse access. When it is enabled, deny access by default until the consuming project’s access policy grants it. | [OWASP deny by default](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) |
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-52 | Authentication | OpenID Connect | Configuration and enforcement | Preserve first-run startup without provider credentials: authentication is disabled until explicitly enabled by configuration. When enabled, validate required provider and session configuration at startup, enforce access on protected routes and never fall back to unauthenticated access on configuration or provider failure. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) |
| PC-11 | HTTP | SPA | Backend and asset separation | Keep backend endpoints, authentication endpoints and static assets handled separately, preserving their normal responses and errors. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |

PC-11 stays SP4's unit; this task completes its authentication-endpoint part, which SP4's handoff left outstanding.

**Files:**

- Create: `template/backend/app/auth/policy.py`, `template/backend/tests/auth/test_access.py`
- Modify: `template/backend/app/auth/routes.py`, `template/backend/app/frontend.py`, `template/frontend/openapi.json`, `template/frontend/src/client/` (generated)

**Interfaces:**

- Consumes: `User`, `CurrentUserDep` (Task 2); SP4's `RESERVED_PREFIXES` and `add_frontend`; SP2's `error_responses`.
- Produces, in `app.auth.policy`: `Policy = Callable[[User, str], bool]`; `is_allowed(user: User, permission: str) -> bool`, whose docstring says it denies by default and that the project replaces it with its own rules (README: Access policy), returning `False`; `get_policy() -> Policy`, returning `is_allowed`; `PolicyDep = Annotated[Policy, Depends(get_policy)]`.
- Produces, in `app.auth.routes`: `ProtectedExample(BaseModel)` with `message: str`, and `get_protected_example(user: CurrentUserDep, allowed: PolicyDep) -> ProtectedExample` at `GET /api/protected-example`, `responses=error_responses(401, 403)`. It raises `HTTPException(403, "You do not have access to this example.")` unless `allowed(user, "example:read")`, and otherwise returns `ProtectedExample(message=f"Signed in as {user.sub}; the access policy grants example:read.")`.
- In `app/frontend.py`, `RESERVED_PREFIXES` becomes `("/api/", "/auth/")`, as SP4's interface says.

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/auth/test_access.py`

```python
import pytest
from fastapi.testclient import TestClient

from app.auth.policy import get_policy
from app.main import create_app

HTML = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


def test_the_default_policy_denies_the_protected_example(client, sign_in):
    assert client.get("/api/protected-example").status_code == 401
    sign_in(client)
    denied = client.get("/api/protected-example")
    assert (denied.status_code, denied.headers["content-type"], denied.json()["detail"]) == (403, "application/problem+json", "You do not have access to this example.")


def test_a_project_policy_grants_the_example(app, client, sign_in):
    app.dependency_overrides[get_policy] = lambda: lambda user, permission: permission == "example:read"
    sign_in(client)
    assert client.get("/api/protected-example").json() == {"message": "Signed in as user-a; the access policy grants example:read."}


def test_with_authentication_disabled_every_protected_path_refuses(settings):
    app = create_app(settings)
    with TestClient(app, follow_redirects=False) as client:
        assert client.get("/api/auth/session").json() == {"enabled": False, "authenticated": False, "user": None, "csrfToken": None, "expiresAt": None}
        for method, path in [("GET", "/api/me"), ("GET", "/api/protected-example"), ("GET", "/auth/login"), ("GET", "/auth/callback"), ("POST", "/auth/logout"), ("GET", "/auth/logged-out")]:
            response = client.request(method, path)
            assert (response.status_code, response.headers["content-type"]) == (403, "application/problem+json"), path
        assert client.post("/api/owners", json={"name": "Disabled Owner", "pets": []}).status_code == 201
    app.state.engine.dispose()


@pytest.fixture
def served(settings, tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<!doctype html><title>SPA</title>", encoding="utf-8")
    app = create_app(settings.model_copy(update={"static_dir": static}))
    with TestClient(app, follow_redirects=False) as client:
        yield client
    app.state.engine.dispose()


def test_auth_paths_are_never_the_spa(served):
    unknown = served.get("/auth/does-not-exist", headers=HTML)
    assert (unknown.status_code, unknown.headers["content-type"]) == (404, "application/problem+json")
    login = served.get("/auth/login", headers=HTML)
    assert (login.status_code, login.headers["content-type"]) == (403, "application/problem+json")
    assert "<title>SPA</title>" in served.get("/protected-example", headers=HTML).text
```

What the tests prove: deny by default until the project's policy grants it, through FastAPI's standard dependency override (BE-53, D7-04); while disabled, every protected operation and authentication route refuses, the session endpoint says so, and anonymous writes are unaffected by CSRF (BE-52, BE-53, D7-03); and in production `/auth/` paths keep the API's responses while SPA routes still get the entry HTML (PC-11).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/auth/test_access.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.auth.policy'`.

- [ ] **Step 3: Implement `policy.py`, `get_protected_example` and the reserved prefix**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/auth tests/test_frontend.py -v`

Expected: all pass. Without the `/auth/` entry, `test_auth_paths_are_never_the_spa` fails with 200 and the entry HTML.

- [ ] **Step 5: Regenerate the client and run the checks**

Run: `task --dir template api:generate`

Expected: `openapi.json` gains `get_protected_example` and `ProtectedExample`; the client gains `getProtectedExampleOptions`.

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/auth template/backend/app/frontend.py template/backend/tests/auth/test_access.py template/frontend/openapi.json template/frontend/src/client
```

```bash
git commit -m "feat(auth): deny protected access by default and keep /auth/ out of the SPA"
```

---

### Task 6: The in-process sentinel scan across every flow

**Decisions:**

- D7-06: the sentinel client secret, session secret, authorization codes, access token and ID tokens, and the provider's access log off.
- D5-05: redaction of URL parameters in logs and spans; header, body and form capture stay off.
- D5-07: SP5's `otlp_receiver` fixture.
- D5-01: telemetry flushes when the lifespan exits.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-55 | Authentication | OpenID Connect | Verification | Test the implemented flows and failure cases with a controlled identity-provider fixture rather than requiring a real provider account. Extend the existing authentication fixture with sentinel credentials, tokens and authorization codes; verify their absence from generated frontend and backend logs and traces, including container output. Check container output from the running packaged image after the login flow’s callback, carrying a sentinel authorization code, has passed through its launcher-started Uvicorn server, because in-process TestClient requests bypass Uvicorn’s access log. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) · [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |

BE-25 stays SP5's unit; this task completes its check in real authentication flows, which SP5's handoff left outstanding.

**Files:**

- Modify: `template/backend/tests/auth/conftest.py`

**Interfaces:**

- Consumes: Task 2's `idp`, `auth_env`, `client` and `sign_in`; SP2's `logs`; SP5's `otlp_receiver` (`env`, `requests`, `paths()`).
- Produces:
  - `auth_env` additionally sets every variable of `otlp_receiver.env("traces", "logs")`, so each application in `tests/auth/` exports its traces and logs to the receiver (the combination SP5's interface names).
  - `client(app, logs, idp, otlp_receiver)`: after the `TestClient` context exits, which runs the lifespan's telemetry shutdown and flushes both signals (D5-01), it scans what the test produced:

```python
    # the lifespan has flushed telemetry; scan everything this flow wrote or exported (BE-55)
    assert {"/v1/traces", "/v1/logs"} <= otlp_receiver.paths()
    secrets = [secret.encode() for secret in [*idp.provider.issued, *idp.cookies]]
    for written in [json.dumps(logs()).encode(), *(request.message.SerializeToString() for request in otlp_receiver.requests)]:
        assert b"SENTINEL" not in written
        assert not [secret for secret in secrets if secret in written]
```

  - Every static sentinel contains `SENTINEL`; the ID tokens and session cookies are base64 and are matched exactly. The first line makes sure the scan read real exports. `TestClient` is an httpx2 client, so every request it makes is logged with its URL, callback codes included, and SP5's `httpx2` filter must redact them (E5-23).

- [ ] **Step 1: Prove the scan fails on a leak**

Add the scan and the telemetry variables as the Interfaces block gives them. Then, in `template/backend/app/auth/routes.py`, add `logger.info("signed in", token=token["access_token"])` as the first line after a successful `authorize_access_token`.

Run: `uv run --directory template/backend pytest tests/auth -v`

Expected: every test that signs in passes its own assertions and then errors at teardown with `assert b"SENTINEL" not in written`.

Run: `git restore template/backend/app/auth/routes.py`

Record the failure for the handoff.

- [ ] **Step 2: Run the scan over every flow**

Run: `uv run --directory template/backend pytest tests/auth -v`

Expected: all pass with no teardown errors, across sign-in, the failure cases, CSRF, both sign-out paths and the policy tests (BE-55, BE-25).

- [ ] **Step 3: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 4: Commit**

```bash
git add template/backend/tests/auth/conftest.py
```

```bash
git commit -m "test(auth): scan logs and telemetry for sentinels across every flow"
```

---

### Task 7: The CSRF header and the session guard in the SPA

**Decisions:**

- D7-03: `src/auth/csrf.ts` attaches `X-CSRF-Token` to unsafe generated-client requests through the client's request interceptor, reading the cached session query.
- D7-05: the session guard's triggers (a 401 from any query or mutation; another `user.sub` in the session query) and its order (cancel, clear mutations, clear queries, invalidate the router, full-page navigation to the login flow). It uses TanStack Query's documented global callbacks, `QueryCache`'s `onError` and `onSuccess` and `MutationCache`'s `onError`, which `main.tsx` passes when it creates the `QueryClient`.
- D3-06: `main.tsx` is the integration point.
- D3-13 and D0-07: Vite proxies `/auth/` to the backend.
- D3-10: unit tests in the Node project.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-59 | Routing | Authentication | Session-state isolation | On logout, detected session expiry or authenticated-user change, discard the previous session’s user-specific query, mutation and route data. Coordinate request cancellation and navigation so late responses cannot restore that data or render it for the next user. Use the existing libraries’ documented lifecycle APIs. | [QueryClient cancellation and clearing](https://tanstack.com/query/latest/docs/reference/QueryClient) · [Router authentication](https://tanstack.com/router/latest/docs/guide/authenticated-routes) |
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |

**Files:**

- Create: `template/frontend/src/auth/login.ts`, `template/frontend/src/auth/csrf.ts`, `template/frontend/src/auth/csrf.test.ts`, `template/frontend/src/auth/session-guard.ts`, `template/frontend/src/auth/session-guard.test.ts`
- Modify: `template/frontend/src/main.tsx`, `template/frontend/vite.config.ts`

**Interfaces:**

- Consumes: the generated `client`, `getSessionOptions`, `getSessionQueryKey`, `getCurrentUserOptions`, `getCurrentUserQueryKey`, `createOwnerMutation`, `createOwner`, `listOwners` and the type `GetSessionResponse` (Tasks 2 and 5, SP3); SP3's `main.tsx`, `createAppRouter` and `backendProxy`.
- Produces:
  - `src/auth/login.ts`: `loginUrl(next: string): string`, which is `` `/auth/login?${new URLSearchParams({ next })}` ``.
  - `src/auth/csrf.ts`: `attachCsrfToken(queryClient: QueryClient): void` registers `client.interceptors.request.use(async (request) => …)`. For `GET`, `HEAD` and `OPTIONS` it returns the request unchanged; otherwise it awaits `queryClient.ensureQueryData(getSessionOptions())`, sets `X-CSRF-Token` to its `csrfToken` when there is one, and returns the request. Interceptors may be async (E7-13), and the session request itself is a `GET`, so it never recurses.
  - `src/auth/session-guard.ts`:
    - `problemStatus(error: unknown): number | undefined`: the `status` number of an error object, which is how the generated client throws a problem body (E3-24).
    - `sessionGuard(app: () => { queryClient: QueryClient; router: AnyRouter }, goToLogin: (next: string) => void = (next) => window.location.assign(loginUrl(next))): { onError: (error: unknown) => void; onSuccess: (data: unknown, query: Query<unknown, unknown, unknown>) => void }`, the handlers `main.tsx` passes to `QueryCache` (`onError`, `onSuccess`) and `MutationCache` (`onError`). `app` is a closure over `main.tsx`'s own `queryClient` and `router`, which exist by the time any callback fires. `goToLogin` is the test seam; the application never passes it.
    - `onError` ends the session when `problemStatus(error) === 401`, for any query or mutation; `onSuccess` ends it when the query is the session query (its `queryHash` equals `hashKey(getSessionQueryKey())`) and its `user?.sub` differs from the last one seen, once one has been seen. Both return nothing: `MutationCache` awaits a callback's promise before the mutation continues (E7-14). The session query refetches on window focus by TanStack Query's default, because `__root.tsx` observes it (Task 8).
    - Ending the session runs once, in this order: `await queryClient.cancelQueries()`, which aborts in-flight requests through the `signal` the generated query functions pass to `fetch` (E7-13); `queryClient.getMutationCache().clear()`; `queryClient.clear()`; read `next` from `router.state.location.href`; `void router.invalidate()`; `goToLogin(next)`.
  - `src/main.tsx`: `import { attachCsrfToken } from './auth/csrf'` and `import { sessionGuard } from './auth/session-guard'`; before the `QueryClient`, `const { onError, onSuccess } = sessionGuard(() => ({ queryClient, router }))`; SP3's `new QueryClient()` becomes `new QueryClient({ queryCache: new QueryCache({ onError, onSuccess }), mutationCache: new MutationCache({ onError }) })`, with `QueryCache` and `MutationCache` imported from `@tanstack/react-query`; and right after `const router = createAppRouter(queryClient)`, `attachCsrfToken(queryClient)`.
  - `vite.config.ts`: in `backendProxy`'s object, after SP5's `/runtime-config.js` entry:

```ts
    // FastAPI's url_for builds the callback from Host, so keep the browser's (string targets set changeOrigin)
    '/auth/': { target, changeOrigin: false },
```

  - The key is `/auth/`, not `/auth`, because Vite proxies every path that starts with the key (E3-13), and an SPA route such as `/authors` must not reach FastAPI. With Vite's string shorthand, which sets `changeOrigin: true`, the callback URL pointed at the backend's own port and the session cookie landed on the wrong origin (E7-12).

- [ ] **Step 1: Write the failing unit tests**

`src/auth/csrf.test.ts`:

```ts
import { QueryClient } from '@tanstack/react-query'
import { afterEach, expect, test } from 'vitest'
import { createOwner, listOwners } from '@/client'
import { client } from '@/client/client.gen'
import { attachCsrfToken } from './csrf'

afterEach(() => {
  client.setConfig({ baseUrl: undefined, fetch: undefined })
})

test('unsafe requests carry the session token, safe ones do not, and the session loads first', async () => {
  const seen: { method: string; path: string; token: string | null }[] = []
  client.setConfig({
    baseUrl: 'http://app.test', // Node's Request needs an absolute URL
    fetch: async (input: RequestInfo | URL) => {
      const request = new Request(input)
      seen.push({ method: request.method, path: new URL(request.url).pathname, token: request.headers.get('X-CSRF-Token') })
      const body = request.url.endsWith('/api/auth/session') ? { enabled: true, authenticated: true, csrfToken: 'token-a' } : []
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    },
  })
  attachCsrfToken(new QueryClient())
  await createOwner({ body: { name: 'Ada', pets: [] }, throwOnError: true }).catch(() => undefined)
  await listOwners({ throwOnError: true })
  expect(seen).toEqual([
    { method: 'GET', path: '/api/auth/session', token: null },
    { method: 'POST', path: '/api/owners', token: 'token-a' },
    { method: 'GET', path: '/api/owners', token: null },
  ])
})
```

`src/auth/session-guard.test.ts`:

```ts
import { MutationCache, MutationObserver, QueryCache, QueryClient } from '@tanstack/react-query'
import { createMemoryHistory, createRootRoute, createRouter } from '@tanstack/react-router'
import { afterEach, expect, test, vi } from 'vitest'
import { createOwnerMutation, getCurrentUserOptions, getCurrentUserQueryKey, getSessionOptions } from '@/client/@tanstack/react-query.gen'
import { client } from '@/client/client.gen'
import { sessionGuard } from './session-guard'

const ADA = { enabled: true, authenticated: true, user: { sub: 'user-a', name: 'Ada', email: null }, csrfToken: 't', expiresAt: 1 }
const BEA = { ...ADA, user: { sub: 'user-b', name: 'Bea', email: null } }
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const problem = (status: number) => json(status, { type: 'about:blank', title: 'Problem', status })

afterEach(() => {
  client.setConfig({ baseUrl: undefined, fetch: undefined })
})

function guarded() {
  client.setConfig({ baseUrl: 'http://app.test' })
  const goToLogin = vi.fn()
  const { onError, onSuccess } = sessionGuard(() => ({ queryClient, router }), goToLogin)
  const queryClient = new QueryClient({ queryCache: new QueryCache({ onError, onSuccess }), mutationCache: new MutationCache({ onError }), defaultOptions: { queries: { retry: false } } })
  const router = createRouter({ routeTree: createRootRoute(), history: createMemoryHistory({ initialEntries: ['/protected-example?tab=1'] }) })
  const invalidate = vi.spyOn(router, 'invalidate').mockResolvedValue()
  return { queryClient, invalidate, goToLogin }
}

test('a 401 from a query discards everything and starts the login flow for the current page', async () => {
  const { queryClient, invalidate, goToLogin } = guarded()
  client.setConfig({ fetch: async () => problem(401) })
  await queryClient.fetchQuery(getCurrentUserOptions()).catch(() => undefined)
  await vi.waitFor(() => expect(goToLogin).toHaveBeenCalledWith('/protected-example?tab=1'))
  expect(invalidate).toHaveBeenCalled()
  expect(queryClient.getQueryCache().getAll()).toEqual([])
})

test('a 401 from a mutation does the same, once', async () => {
  const { queryClient, goToLogin } = guarded()
  client.setConfig({ fetch: async () => problem(401) })
  await new MutationObserver(queryClient, createOwnerMutation()).mutate({ body: { name: 'Ada', pets: [] } }).catch(() => undefined)
  await vi.waitFor(() => expect(goToLogin).toHaveBeenCalledTimes(1))
  expect(queryClient.getMutationCache().getAll()).toEqual([])
})

test('another user in the session aborts in-flight requests, whose late answers are discarded', async () => {
  const { queryClient, goToLogin } = guarded()
  let session = ADA
  let signal: AbortSignal | undefined
  let release!: () => void
  client.setConfig({
    fetch: async (input: RequestInfo | URL) => {
      const request = new Request(input)
      if (request.url.endsWith('/api/auth/session')) return json(200, session)
      signal = request.signal
      await new Promise<void>((resolve) => (release = resolve))
      return json(200, ADA.user)
    },
  })
  await queryClient.fetchQuery(getSessionOptions())
  const late = queryClient.fetchQuery(getCurrentUserOptions()).catch(() => undefined)
  await vi.waitFor(() => expect(signal).toBeDefined())
  session = BEA
  await queryClient.refetchQueries({ queryKey: getSessionOptions().queryKey })
  await vi.waitFor(() => expect(goToLogin).toHaveBeenCalledTimes(1))
  expect(signal?.aborted).toBe(true)
  release()
  await late
  expect(queryClient.getQueryData(getCurrentUserQueryKey())).toBeUndefined()
})

test('a 403, a 500 and the first session seen leave the session alone', async () => {
  const { queryClient, goToLogin } = guarded()
  let status = 403
  client.setConfig({ fetch: async (input: RequestInfo | URL) => (new Request(input).url.endsWith('/api/auth/session') ? json(200, ADA) : problem(status)) })
  await queryClient.fetchQuery(getSessionOptions())
  await queryClient.fetchQuery(getCurrentUserOptions()).catch(() => undefined)
  status = 500
  await queryClient.fetchQuery({ ...getCurrentUserOptions(), staleTime: 0 }).catch(() => undefined)
  await queryClient.refetchQueries({ queryKey: getSessionOptions().queryKey })
  await new Promise((resolve) => setTimeout(resolve, 50))
  expect(goToLogin).not.toHaveBeenCalled()
})
```

What the tests prove (FE-59, D7-05, D7-03): each trigger discards the query and mutation caches, invalidates the router and starts the login flow for the current page; an in-flight request is aborted and its late answer never reaches the cache; other failures and the first session do not trigger; and the generated client sends the session's token only on unsafe requests, loading the session first when needed.

- [ ] **Step 2: Run them to see them fail**

Run: `pnpm --dir template/frontend exec vitest run --project unit src/auth`

Expected: FAIL; `./csrf` and `./session-guard` cannot be resolved.

- [ ] **Step 3: Implement `login.ts`, `csrf.ts`, `session-guard.ts`, the `main.tsx` lines and the proxy entry**

As the Interfaces block gives them.

- [ ] **Step 4: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run --project unit src/auth`

Expected: `Test Files  2 passed`, five tests. E7-17's five passed against the replaced `guardSession`; no probe ran the cache callbacks, so this run is their first check.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass: ESLint, Prettier, `tsr generate && tsc -b` (TypeScript 7), both Vitest projects, `check:api` and `check:dev`. With authentication off, nothing the guard watches ever changes.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/frontend/src/auth template/frontend/src/main.tsx template/frontend/vite.config.ts
```

```bash
git commit -m "feat(auth): attach the CSRF token and isolate session state in the SPA"
```

---

### Task 8: The authenticated layout route, the protected example and navigation

**Decisions:**

- D7-05: `src/routes/_authenticated.tsx`, a pathless layout route following TanStack Router's authenticated-route pattern, whose `beforeLoad` loads `getSessionOptions()` through `context.queryClient`, refuses when disabled and sends an unauthenticated visitor through the full-page login flow with `next`; the protected example's loader preloads both queries with `ensureQueryData`; the access-denied component with `role="status"`; the conditional navigation in `__root.tsx`.
- D3-03: the route tree is regenerated.
- D0-06: `__root.tsx` is the integration point.
- D3-10: browser tests in the `browser` project.
- D3-14: `check:dev` drives `task dev`.
- D0-11: SP7 completes CI-12 and FE-35.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-57 | Routing | Authentication | Integration | Integrate TanStack Router’s documented authenticated-route pattern with the generated Authlib implementation. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-58 | Routing | Authentication | Session navigation and authority | When authentication is enabled, preserve and validate the intended local destination through login. Handle unauthenticated or expired sessions through the login flow and show access denial for authenticated users without permission. Backend authorization remains authoritative. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| BE-53 | Authentication | OpenID Connect | Default access | While authentication is disabled, protected operations and protected React routes refuse access. When it is enabled, deny access by default until the consuming project’s access policy grants it. | [OWASP deny by default](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) |
| FE-35 | Routing | TanStack Router | Application integration | Integrate the shared navigation feedback, recovery and authenticated-navigation requirements below. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |
| FE-14 | Data | Server state |  | Use TanStack Query to manage shared server data in React, consuming Hey API’s generated query keys and query/mutation options. Where navigation benefits from preloading, have TanStack Router loaders preload the same generated query options, with any application-specific options composed alongside them, that components consume. | [Query options](https://tanstack.com/query/latest/docs/framework/react/guides/query-options) · [Router integration](https://tanstack.com/router/latest/docs/guide/external-data-loading) |
| CI-12 | Development | Contributor startup | First-run verification | From a fresh clone without identity-provider configuration, opening the URL shows the project name and a successful API connection. | [Task guide](https://taskfile.dev/docs/guide/) |

FE-35, FE-14 and CI-12 stay SP3's units. This task completes FE-35's authenticated navigation and CI-12's first run without identity-provider configuration, as D0-11's table assigns.

**Files:**

- Create: `template/frontend/src/auth/access.tsx`, `template/frontend/src/auth/nav.tsx`, `template/frontend/src/auth/auth.test.tsx`, `template/frontend/src/routes/_authenticated.tsx`, `template/frontend/src/routes/_authenticated/protected-example.tsx`
- Modify: `template/frontend/src/routes/__root.tsx`, `template/frontend/src/routeTree.gen.ts` (generated), `template/backend/tests/workflow/test_dev.py`

**Interfaces:**

- Consumes: `loginUrl` and `problemStatus` (Task 7); the generated `getSessionOptions`, `getCurrentUserOptions` and `getProtectedExampleOptions`; SP3's `RouterContext`, `createAppRouter`, `testQueryClient`, `renderWithQuery`, the shadcn `Button`, and `test_dev.py`'s `url` and `healthy`.
- Produces:
  - `src/auth/access.tsx`: `AccessRefused()`, rendering `<p role="status">Sign-in is not configured, so this page is unavailable.</p>`, and `AccessDenied()`, rendering `<p role="status">You do not have access to this page.</p>`.
  - `src/auth/nav.tsx`: `ProtectedExampleLink()`, which reads `useQuery(getSessionOptions())` and renders `<Link to="/protected-example">Protected example</Link>` only when `data?.enabled`; and `SignOutForm()`, which reads the same query and, only when `data?.authenticated`, renders `<form method="post" action="/auth/logout">` holding `<input type="hidden" name="csrf_token" value={data.csrfToken ?? ''} />` and `<Button type="submit">Sign out</Button>`. React does not warn about a controlled hidden input (E7-22). Sign-out is a form navigation, never a client call (BE-51).
  - `src/routes/_authenticated.tsx`: `export const Route = createFileRoute('/_authenticated')({ beforeLoad, component })`, where:
    - `beforeLoad: async ({ context, location })` awaits `context.queryClient.ensureQueryData(getSessionOptions())`; when the session is `enabled` but not `authenticated` it throws `redirect({ href: loginUrl(location.href), reloadDocument: true })`, which the router performs as a full-document navigation (E7-15); it returns `{ session }`.
    - The component reads `Route.useRouteContext()` and renders `<Outlet />` when `session.enabled`, otherwise `<AccessRefused />`: the documented non-redirect form of the pattern, which short-circuits the outlet (E7-15).
  - `src/routes/_authenticated/protected-example.tsx` (path `/protected-example`), exporting only `Route`:
    - `currentUserQuery = () => ({ ...getCurrentUserOptions(), retry: false })` and `protectedExampleQuery = () => ({ ...getProtectedExampleOptions(), retry: false, retryOnMount: false })`, the application-specific options composed alongside the generated ones (FE-14). Retrying a 401 or 403 is pointless, and `retryOnMount: false` lets the component read the loader's cached 403 without a second request (E7-14).
    - `loader: async ({ context: { queryClient, session } })` returns at once when `!session.enabled`; otherwise it awaits `Promise.all([queryClient.ensureQueryData(currentUserQuery()), queryClient.ensureQueryData(protectedExampleQuery()).catch(allowForbidden)])`, where `allowForbidden(error)` rethrows anything whose `problemStatus` is not 403. A 401 still fails the load, and the guard starts the login flow.
    - The component reads `useSuspenseQuery(currentUserQuery())` and `useQuery(protectedExampleQuery())` and renders `<h1>` with the user's `name` (or `sub`), a `<p>` with the `email` when there is one, then `<AccessDenied />` when the example's `problemStatus(error)` is 403, else a `<p>` with its `message`. The backend's 403 decides; the page only displays it (FE-58).
  - `src/routes/__root.tsx`: `import { ProtectedExampleLink, SignOutForm } from '@/auth/nav'`, and `<ProtectedExampleLink />` then `<SignOutForm />` as the first children of `<main>`. Rendering them on every page keeps the session query observed, so it refetches on focus and the guard sees a change of user. The home route, `src/routes/index.tsx`, imports nothing from `src/auth/`.
  - In `backend/tests/workflow/test_dev.py`, right after SP6's `assert "scheduler started" in output()`:

```python
    session = httpx2.get(f"{url}/api/auth/session", timeout=5).json()
    assert (session["enabled"], session["authenticated"]) == (False, False)
    signed_out = httpx2.get(f"{url}/auth/logged-out", timeout=5)  # /auth/ reaches FastAPI through Vite
    assert signed_out.headers["content-type"] == "application/problem+json"
```

  - `task dev` runs with `PYTHON_DOTENV_DISABLED=1`, which SP3's test sets, and without `AUTH_*` variables, which `isolated_environment` removes, so authentication is off by default and every `check:dev` run is CI-12's first run without identity-provider configuration, whatever a developer's `backend/.env` holds: the session endpoint reports it, while SP3's first-run test shows the name and "API connected". `/auth/logged-out` answers a problem (403, because authentication is off) and never contacts a provider.

- [ ] **Step 1: Write the failing browser tests** in `src/auth/auth.test.tsx`

```tsx
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { afterEach, expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { client } from '@/client/client.gen'
import { createAppRouter } from '@/router'
import { renderWithQuery, testQueryClient } from '@/test/render'

const ADA = { sub: 'user-a', name: 'Ada Fixture', email: 'ada@example.test' }
const OFF = { enabled: false, authenticated: false, user: null, csrfToken: null, expiresAt: null }
const SIGNED_IN = { enabled: true, authenticated: true, user: ADA, csrfToken: 'token-a', expiresAt: 4102444800 }
const FORBIDDEN = { type: 'about:blank', title: 'Forbidden', status: 403, detail: 'You do not have access to this example.' }
const requested: string[] = []

function answer(routes: Record<string, [number, unknown]>) {
  requested.length = 0
  client.setConfig({
    fetch: async (input: RequestInfo | URL) => {
      const path = new URL(new Request(input).url).pathname
      requested.push(path)
      const [status, body] = routes[path] ?? [404, { type: 'about:blank', title: 'Not Found', status: 404 }]
      return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status < 400 ? 'application/json' : 'application/problem+json' } })
    },
  })
}

afterEach(() => {
  client.setConfig({ fetch: undefined })
})

async function open(path: string) {
  const queryClient = testQueryClient()
  await renderWithQuery(<RouterProvider router={createAppRouter(queryClient, createMemoryHistory({ initialEntries: [path] }))} />, queryClient)
}

test('with authentication off the protected page refuses access without asking for user data', async () => {
  answer({ '/api/auth/session': [200, OFF] })
  await open('/protected-example')
  await expect.element(page.getByRole('status')).toHaveTextContent('Sign-in is not configured, so this page is unavailable.')
  expect(requested.every((path) => path === '/api/auth/session')).toBe(true)
})

test('a signed-in user without the permission sees who they are and the access denial', async () => {
  answer({ '/api/auth/session': [200, SIGNED_IN], '/api/me': [200, ADA], '/api/protected-example': [403, FORBIDDEN] })
  await open('/protected-example')
  await expect.element(page.getByRole('heading', { name: 'Ada Fixture' })).toBeVisible()
  await expect.element(page.getByText('ada@example.test')).toBeVisible()
  await expect.element(page.getByRole('status')).toHaveTextContent('You do not have access to this page.')
  expect(requested.filter((path) => path === '/api/protected-example')).toHaveLength(1)
})

test('a granted permission shows the example', async () => {
  answer({ '/api/auth/session': [200, SIGNED_IN], '/api/me': [200, ADA], '/api/protected-example': [200, { message: 'Granted.' }] })
  await open('/protected-example')
  await expect.element(page.getByText('Granted.')).toBeVisible()
})

test('navigation offers the protected example and a sign-out form only when they apply', async () => {
  answer({ '/api/auth/session': [200, SIGNED_IN], '/healthz': [200, { status: 'ok' }] })
  await open('/')
  await expect.element(page.getByRole('link', { name: 'Protected example' })).toBeVisible()
  const form = page.getByRole('button', { name: 'Sign out' }).element().closest('form')
  expect([form?.getAttribute('method'), form?.getAttribute('action'), (form?.elements.namedItem('csrf_token') as HTMLInputElement | null)?.value]).toEqual(['post', '/auth/logout', 'token-a'])
})

test('with authentication off there is neither link nor sign-out', async () => {
  answer({ '/api/auth/session': [200, OFF], '/healthz': [200, { status: 'ok' }] })
  await open('/')
  await expect.element(page.getByRole('status')).toHaveTextContent('API connected')
  expect(page.getByRole('link', { name: 'Protected example' }).elements()).toHaveLength(0)
  expect(page.getByRole('button', { name: 'Sign out' }).elements()).toHaveLength(0)
})
```

The unauthenticated redirect is a full-document navigation, which would leave the Vitest page, so the packaged Playwright run proves it (Task 9).

- [ ] **Step 2: Run them to see them fail**

Run: `pnpm --dir template/frontend exec vitest run --project browser src/auth`

Expected: FAIL. `/protected-example` renders the router's not-found page, and the home page has no link.

- [ ] **Step 3: Implement the components, the two routes and the `__root.tsx` lines**

As the Interfaces block gives them, and the `test_dev.py` block.

Run: `pnpm --dir template/frontend exec tsr generate`

Expected: `src/routeTree.gen.ts` registers `/_authenticated` and `/_authenticated/protected-example` with the path `/protected-example`.

- [ ] **Step 4: Run them to see them pass**

Run: `pnpm --dir template/frontend exec vitest run --project browser src/auth src/home.test.tsx`

Expected: all pass. SP3's home tests still pass: their pending, failing or authentication-off session query renders neither link nor form, and the page keeps one `role="status"`.

Run: `uv run --directory template/backend pytest -m workflow --no-cov -v`

Expected: both workflow tests pass; `task dev` answers the session endpoint through Vite with `enabled` false (CI-12) and `/auth/logged-out` with a problem.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`. The initialized application has no `backend/.env`, so its `check:dev` runs without identity-provider configuration (CI-12).

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/frontend/src/auth template/frontend/src/routes template/frontend/src/routeTree.gen.ts template/backend/tests/workflow/test_dev.py
```

```bash
git commit -m "feat(auth): add the authenticated layout route, the protected example and navigation"
```

---

### Task 9: The packaged authentication run

**Decisions:**

- D7-06: the second, authentication-enabled Compose run combining `compose.yaml`, `compose.check.yaml` and `backend/tests/packaged/compose.auth.yaml`; the `idp` service from `image: ${CHECK_IMAGE}`, started with `python -m`, the fixture directory read-only, `healthcheck: disable: true`; `app` gets the `AUTH_*` settings with `AUTH_SESSION_HTTPS_ONLY=false` and the `FRONTEND_OTEL_*` values; the default run stays authentication-off.
- D7-05: the behaviour the browser tests exercise.
- D4-08: `image:check`, `CHECK_IMAGE`, `COMPOSE_FILE`, cleanup with a deferred `down --volumes`, and the Playwright projects.
- D3-11: Playwright with `BASE_URL`.
- D5-06 and D5-07: browser telemetry to a receiver the test starts with `startOtlpReceiver`.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| FE-60 | Routing | Authentication | Verification | Verify protected direct links, return after login, session expiry and access denial. Extend authentication tests to verify logout and subsequent login as a different user, including an outstanding request, without displaying the previous user’s data. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-57 | Routing | Authentication | Integration | Integrate TanStack Router’s documented authenticated-route pattern with the generated Authlib implementation. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-58 | Routing | Authentication | Session navigation and authority | When authentication is enabled, preserve and validate the intended local destination through login. Handle unauthenticated or expired sessions through the login flow and show access denial for authenticated users without permission. Backend authorization remains authoritative. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-59 | Routing | Authentication | Session-state isolation | On logout, detected session expiry or authenticated-user change, discard the previous session’s user-specific query, mutation and route data. Coordinate request cancellation and navigation so late responses cannot restore that data or render it for the next user. Use the existing libraries’ documented lifecycle APIs. | [QueryClient cancellation and clearing](https://tanstack.com/query/latest/docs/reference/QueryClient) · [Router authentication](https://tanstack.com/router/latest/docs/guide/authenticated-routes) |
| FE-41 | Telemetry | Shared | Capture defaults | Configure the template’s included frontend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| BE-55 | Authentication | OpenID Connect | Verification | Test the implemented flows and failure cases with a controlled identity-provider fixture rather than requiring a real provider account. Extend the existing authentication fixture with sentinel credentials, tokens and authorization codes; verify their absence from generated frontend and backend logs and traces, including container output. Check container output from the running packaged image after the login flow’s callback, carrying a sentinel authorization code, has passed through its launcher-started Uvicorn server, because in-process TestClient requests bypass Uvicorn’s access log. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) · [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| BE-25 | Telemetry | Shared | Capture defaults | Configure the template’s included backend instrumentation and logging so its authentication flows do not emit credentials, cookies, session tokens or OIDC authorization codes. Omit sensitive authentication URL parameters using documented instrumentation controls or SDK hooks. Uvicorn’s access log records the request query string, including the OIDC callback’s `code`, and has no redaction setting, so redact those parameters with a standard-library logging filter on the `uvicorn.access` logger, which runs before both the container and OTLP log handlers. Keep request/response body and form-value capture disabled. | [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [Logging filters](https://docs.python.org/3.15/library/logging.html#filter-objects) |
| BE-53 | Authentication | OpenID Connect | Default access | While authentication is disabled, protected operations and protected React routes refuse access. When it is enabled, deny access by default until the consuming project’s access policy grants it. | [OWASP deny by default](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) |
| PC-11 | HTTP | SPA | Backend and asset separation | Keep backend endpoints, authentication endpoints and static assets handled separately, preserving their normal responses and errors. | [FastAPI frontend](https://fastapi.tiangolo.com/tutorial/frontend/) · [TanStack SPA deployment](https://tanstack.com/router/latest/docs/how-to/deploy-to-production) |
| PC-02 | Deployment | Container | External operator services | Operator-owned external identity providers, reverse proxies and telemetry destinations remain supported without becoming services in the generated deployment. |  |
| FE-35 | Routing | TanStack Router | Application integration | Integrate the shared navigation feedback, recovery and authenticated-navigation requirements below. | [Vite installation](https://tanstack.com/router/latest/docs/framework/react/installation/with-vite) · [File-based routing](https://tanstack.com/router/latest/docs/framework/react/routing/file-based-routing) |

PC-02 stays SP4's unit. This task completes its external-identity-provider part: the provider is reached only through `AUTH_*` settings, the fixture runs only in a test Compose file, and SP4's `test_the_shipped_deployment_is_one_service_from_a_published_image` keeps proving that `compose.yaml` has one service.

**Files:**

- Create: `template/backend/tests/packaged/compose.auth.yaml`, `template/frontend/e2e/auth/auth.spec.ts`
- Modify: `template/Taskfile.yml`, `template/frontend/playwright.config.ts`, `template/frontend/e2e/packaged/smoke.spec.ts`

**Interfaces:**

- Consumes: `idp.py` (`python -m idp`, its constants, `/issued`), the routes and SPA behaviour of Tasks 2–8; SP4's `image:check`, `compose.check.yaml`, `IMAGE` and Playwright projects; SP5's `startOtlpReceiver(port)` with `GET /records`.
- Produces:
  - `backend/tests/packaged/compose.auth.yaml`, beside SP4's override. Relative paths resolve against the first file's directory, the application root (E7-18):

```yaml
# Test-only: the packaged checks' authentication-enabled run, with the fixture provider as a second service.
services:
  app:
    environment:
      AUTH_ENABLED: "true"
      AUTH_SERVER_METADATA_URL: http://idp:9400/.well-known/openid-configuration
      AUTH_CLIENT_ID: fixture-client
      AUTH_CLIENT_SECRET: SENTINEL-CLIENT-SECRET-c41d7e9a
      AUTH_SESSION_SECRET: SENTINEL-SESSION-SECRET-7f2b9c4e1a6d8f3b5e0c2a9d
      AUTH_SESSION_HTTPS_ONLY: "false"
      FRONTEND_OTEL_LOGS_ENDPOINT: http://127.0.0.1:9401/v1/logs
      FRONTEND_OTEL_TRACES_ENDPOINT: http://127.0.0.1:9401/v1/traces
  idp:
    image: ${CHECK_IMAGE:?set CHECK_IMAGE to the image under test}
    command: ["python", "-m", "idp"]
    working_dir: /fixture
    volumes:
      - ./backend/tests/auth:/fixture:ro
    environment:
      IDP_BROWSER_URL: http://localhost:9400
      IDP_SERVER_URL: http://idp:9400
    ports:
      - "9400:9400"
    healthcheck:
      disable: true
```

  - The two secrets equal `idp.py`'s constants; a mismatch fails the run at the callback (`invalid_client`). The browser reaches the provider on the published port and the application reaches it by service name (E7-03). Without `disable: true` the service would inherit the image's health check, which probes port 8000 (E4-08); with it, `up --wait` waits for the service to run (E7-18).
  - In `template/Taskfile.yml`, `- task: image:check:auth` as `image:check`'s last command, and right after `image:check`:

```yaml
  image:check:auth:
    internal: true
    env:
      CHECK_IMAGE: '{{.CHECK_IMAGE | default (print .IMAGE ":check")}}'
      COMPOSE_PROJECT_NAME: spa-template-app-check
      COMPOSE_FILE: '{{.ROOT_DIR}}/compose.yaml:{{.ROOT_DIR}}/backend/tests/packaged/compose.check.yaml:{{.ROOT_DIR}}/backend/tests/packaged/compose.auth.yaml'
      BASE_URL: http://localhost:8000
    preconditions:
      - sh: uv run --no-project --python 3.15 python -c 'import socket, sys; sys.exit(any(socket.socket().connect_ex(("127.0.0.1", port)) == 0 for port in (9400, 9401)))'
        msg: Ports 9400 and 9401 are needed for the fixture provider and the telemetry receiver. Free them, then run task image:check again.
    cmds:
      - defer: docker compose down --volumes
      - docker compose up --detach --wait --wait-timeout 120
      - pnpm --dir frontend run e2e --project auth
```

  - A called task does not inherit its caller's `env`, so the sub-task sets its own, with SP4's `CHECK_IMAGE` expression; its `defer` runs when the sub-task ends (E7-19). `up` recreates `app` with authentication on in the same project and starts `idp`. The sub-task's teardown names all three files: SP4's teardown, which runs afterwards and finds nothing left, would leave `idp` and the network behind (E7-18). The default run before it stays authentication-off.
  - `playwright.config.ts`: `dev`'s `testIgnore` becomes `['packaged/**', 'auth/**']`, and `{ name: 'auth', testDir: './e2e/auth' }` follows the `packaged` project, as SP4's interface says.
  - `e2e/packaged/smoke.spec.ts`, this test at the end; the packaged project then has six tests:

```ts
test('with authentication off the protected page refuses access and /auth/ paths keep the API’s answers', async ({ page, request }) => {
  await page.goto('/protected-example')
  await expect(page.getByRole('status')).toHaveText('Sign-in is not configured, so this page is unavailable.')
  for (const [path, status] of [['/auth/login', 403], ['/auth/does-not-exist', 404]] as const) {
    const response = await request.get(path, { headers: { Accept: 'text/html' } })
    expect(response.status()).toBe(status)
    expect(response.headers()['content-type']).toBe('application/problem+json')
  }
})
```

  - `e2e/auth/auth.spec.ts`, four tests in serial mode, so the last one scans after the flows and the module-level `sessionCookies` list survives between tests. The helpers:
    - `IDP = 'http://localhost:9400'` and `RECEIVER_PORT = 9401`, each commented as the value `compose.auth.yaml` uses;
    - `test.beforeAll` starts `receiver = await startOtlpReceiver(RECEIVER_PORT)` from `../../src/test/otlp-receiver`, and `test.afterAll` closes it;
    - `records()` fetches `${receiver.url}/records`;
    - `regainFocus(page)` calls `page.bringToFront()` and then `page.evaluate(() => document.dispatchEvent(new Event('visibilitychange', { bubbles: true })))`, because headless Chromium reports every page `visible` and fires no event on `bringToFront` (E7-16); TanStack Query listens for that event on `window` (E7-14);
    - `rememberSessionCookie(page)` pushes the context's `session` cookie value onto `sessionCookies`.

```ts
test('a protected direct link signs in, returns to the same page and shows the access denial', async ({ page }) => {
  await page.goto('/protected-example?tab=1')
  await expect(page.getByRole('heading', { name: 'Ada Fixture' })).toBeVisible()
  expect(new URL(page.url()).pathname + new URL(page.url()).search).toBe('/protected-example?tab=1')
  await expect(page.getByText('ada@example.test')).toBeVisible()
  await expect(page.getByRole('status')).toHaveText('You do not have access to this page.')
  await rememberSessionCookie(page)
})

test('an expired session goes through the login flow and back', async ({ page, context }) => {
  await page.goto('/protected-example')
  await expect(page.getByRole('heading', { name: 'Ada Fixture' })).toBeVisible()
  await rememberSessionCookie(page)
  await context.clearCookies({ name: 'session' })
  const unauthorized = page.waitForResponse((response) => response.url().endsWith('/api/me') && response.status() === 401)
  const login = page.waitForRequest((request) => request.url().includes('/auth/login?next=%2Fprotected-example'))
  await regainFocus(page)
  await unauthorized
  await login
  await expect(page.getByRole('heading', { name: 'Ada Fixture' })).toBeVisible()
  await rememberSessionCookie(page)
})

test('after signing out and in as another user, a late response for the first never renders', async ({ page, context }) => {
  await page.goto('/protected-example')
  await expect(page.getByRole('heading', { name: 'Ada Fixture' })).toBeVisible()
  await rememberSessionCookie(page)
  let held = false
  let release!: () => void
  const released = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/api/me', async (route) => {
    const response = await route.fetch() // answered for Ada now, delivered late
    held = true
    await released
    await route.fulfill({ response, json: { ...(await response.json()), name: 'Ada (late)' } }).catch(() => undefined)
  }, { times: 1 })
  await expect(async () => {
    await regainFocus(page) // the user query is stale only after its 1 s suspense minimum
    expect(held).toBe(true)
  }).toPass({ timeout: 10_000 })

  const other = await context.newPage()
  await other.goto('/')
  const signedOut = other.waitForResponse((response) => response.url().includes('/auth/logged-out'))
  await other.getByRole('button', { name: 'Sign out' }).click()
  expect((await signedOut).status()).toBe(303)
  await context.addCookies([{ name: 'idp_user', value: 'b', url: IDP }])
  await other.goto('/protected-example')
  await expect(other.getByRole('heading', { name: 'Bea Fixture' })).toBeVisible()
  await rememberSessionCookie(other)

  let releaseLogin!: () => void
  const loginReleased = new Promise<void>((resolve) => (releaseLogin = resolve))
  await page.route('**/auth/login**', async (route) => {
    await loginReleased // keep Ada's page alive until the late answer has been released
    await route.continue()
  })
  const login = page.waitForRequest((request) => request.url().includes('/auth/login?next=%2Fprotected-example'))
  const aborted = page.waitForEvent('requestfailed', (request) => request.url().endsWith('/api/me'))
  await regainFocus(page)
  await login
  expect((await aborted).failure()?.errorText).toBe('net::ERR_ABORTED')
  release()
  releaseLogin()
  await expect(page.getByRole('heading', { name: 'Bea Fixture' })).toBeVisible()
  await expect(page.getByText('Ada')).toHaveCount(0)
  await rememberSessionCookie(page)
})

test('no sentinel, ID token or session cookie reached the container output or the browser telemetry', async ({ page, request }) => {
  await page.goto('/')
  await expect.poll(async () => (await records()).some((record) => record.path === '/v1/traces'), { timeout: 20_000 }).toBe(true)
  const output = execFileSync('docker', ['compose', 'logs', '--no-log-prefix', 'app'], { encoding: 'utf8' })
  expect(output).toContain('/auth/callback?code=REDACTED&state=REDACTED')
  const exported = (await records()).map((record) => record.text).join('\n')
  const issued = (await (await request.get(`${IDP}/issued`)).json()) as string[]
  expect(issued.length).toBeGreaterThan(0)
  expect(sessionCookies.length).toBeGreaterThan(0)
  for (const secret of ['SENTINEL', ...issued, ...sessionCookies]) {
    expect(output).not.toContain(secret)
    expect(exported).not.toContain(secret)
  }
})
```

  - The isolation test holds Ada's page's login navigation, so the `net::ERR_ABORTED` comes from the guard's cancellation while the page is still alive, not from the page unloading; fulfilling an aborted request is ignored (E7-16). `execFileSync` (from `node:child_process`) inherits the sub-task's `COMPOSE_FILE` and project name.

- [ ] **Step 1: Write the Compose file, the Taskfile entries, the projects and the specs**

As the Interfaces block gives them.

Run: `pnpm --dir template/frontend exec playwright test --list --project auth`

Expected: the four tests, each prefixed `[auth] › auth/auth.spec.ts`.

Run: `pnpm --dir template/frontend exec playwright test --list e2e/first-run.spec.ts`

Expected: `Total: 1 test in 1 file`, in `dev` only.

- [ ] **Step 2: Run the packaged checks**

Run: `task --dir template image:check`

Expected: Playwright `6 passed` (packaged), the contract tests, pytest `11 passed`; then `Container spa-template-app-check-idp-1 Healthy` and Playwright `4 passed` (auth); both teardowns run, and `docker ps -a` lists no `spa-template-app-check` container afterwards.

- [ ] **Step 3: Prove the packaged checks fail when they should**

In `template/frontend/src/auth/session-guard.ts`, make ending the session return at once, with `return` as the first statement of the function that ends it.

Run: `task --dir template image:check`

Expected: FAIL in the auth project: the expiry test times out waiting for the 401 and the login request, and the isolation test waiting for the login request, as E7-16 recorded without the replaced `guardSession` (the cache callbacks were not probed); serial mode skips the scan. The deferred teardowns still clean up.

Run: `git restore template/frontend/src/auth/session-guard.ts`

In `template/backend/app/logging.py`, remove `"code"` from `SENSITIVE_QUERY_PARAMETERS`.

Run: `task --dir template image:check`

Expected: FAIL in the scan test: the callback's access line in `docker compose logs app` shows `code=SENTINEL-CODE-…` instead of `code=REDACTED`.

Run: `git restore template/backend/app/logging.py`

Record both failures for the handoff.

- [ ] **Step 4: Run the template checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass; `tsc -b` type-checks the new spec through `tsconfig.test.json`, and `frontend:e2e` still runs only `dev`.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add template/Taskfile.yml template/backend/tests/packaged/compose.auth.yaml template/frontend/playwright.config.ts template/frontend/e2e/auth/auth.spec.ts template/frontend/e2e/packaged/smoke.spec.ts
```

```bash
git commit -m "test(auth): run the packaged checks with authentication enabled against the fixture provider"
```

---

### Task 10: Authentication documentation

**Decisions:**

- D7-07: the README's provider registration, settings, local development, production and access-policy decisions.
- D7-04: the access-policy decisions the project must make.
- D3-15: the README's and `AGENTS.md.tmpl`'s structure.
- D2-15: each feature's settings are described in its own section.
- D4-07: `## Deployment` stays as SP4 wrote it.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-54 | Authentication | OpenID Connect | README configuration | In the application README, describe provider and session configuration for local development and production, and the application access-policy decisions the consuming project must supply. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |

**Files:**

- Modify: `template/README.md`, `template/AGENTS.md.tmpl` (never hard-wrapped)

**Interfaces:**

- Consumes: every name and behaviour from Tasks 1–9; SP2's `## Configuration` and `## Reverse proxy`; SP4's `## Deployment`; SP5's `## Telemetry`; SP6's `## Scheduled jobs`.
- Produces: README `## Authentication` with `### Provider registration`, `### Authentication settings`, `### Local development`, `### Production` and `### Access policy`, and `AGENTS.md.tmpl` `## Authentication`.

- [ ] **Step 1: Write `## Authentication`** in `template/README.md`, between `## Scheduled jobs` and `## Updating toolchain versions`

1. **Introduction:** sign-in uses OpenID Connect through Authlib with any standards-compliant provider the operator owns; the provider is never part of the deployment (PC-02). Authentication is off until `AUTH_ENABLED=true`; while it is off the application starts without provider settings, and protected pages and API operations refuse access. Sessions are signed, HTTP-only cookies; a signed-in browser's unsafe API requests carry the session's CSRF token, which the generated client adds; sign-out is a form that also ends the provider's session when it supports RP-initiated logout.
2. **`### Provider registration`:** register a confidential web client using the authorization-code flow, with the redirect URI `https://<host>/auth/callback` and the post-logout redirect URI `https://<host>/auth/logged-out`, and copy its discovery URL (ending `/.well-known/openid-configuration`), client ID and client secret.
3. **`### Authentication settings`:** a table with columns Variable, Default and Purpose: `AUTH_ENABLED` (`false`), `AUTH_SERVER_METADATA_URL` (unset; the discovery URL; required when enabled), `AUTH_CLIENT_ID` (unset; required), `AUTH_CLIENT_SECRET` (unset; required), `AUTH_SESSION_SECRET` (unset; required, at least 32 bytes; signs the session cookie, and changing it signs everyone out), `AUTH_SCOPES` (`openid profile email`; must include `openid`), `AUTH_SESSION_MAX_AGE` (`28800`, seconds a sign-in lasts) and `AUTH_SESSION_HTTPS_ONLY` (`true`; the cookie's `Secure` flag). Then: like the core settings, they are read from the environment, which `backend/.env` supplies in development and `.env` beside `compose.yaml` in a deployment; a blank value counts as unset; with authentication enabled, a missing or invalid value stops startup with an error naming the variable, never its value.
4. **`### Local development`:** on `http://localhost` set `AUTH_SESSION_HTTPS_ONLY=false`, so the session cookie is not marked `Secure` while the development servers speak plain HTTP. The development callback is `http://localhost:5173/auth/callback`, which Vite proxies to FastAPI with the browser's host. To try sign-in without a provider account, run the test provider with `uv run --directory backend/tests/auth python -m idp` (it listens on `http://127.0.0.1:9400`, approves every request as the fixture user Ada, or as Bea when its `idp_user` cookie is `b`), and put in `backend/.env`: `AUTH_ENABLED=true`, `AUTH_SERVER_METADATA_URL=http://127.0.0.1:9400/.well-known/openid-configuration`, `AUTH_CLIENT_ID=fixture-client`, `AUTH_CLIENT_SECRET` set to `CLIENT_SECRET` in `backend/tests/auth/idp.py`, any `AUTH_SESSION_SECRET` of 32 bytes or more, and `AUTH_SESSION_HTTPS_ONLY=false`; then run `task dev` and open `/protected-example`. Never use the test provider outside development.
5. **`### Production`:** generate the session secret with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` and keep it in the deployment's `.env`; leave `AUTH_SESSION_HTTPS_ONLY` on; serve the application through HTTPS behind the operator's reverse proxy with `FORWARDED_ALLOW_IPS` trusting it (see `## Reverse proxy`), so the callback and post-logout URLs the application builds start with `https://` and match the registration. Apply changes with `docker compose up -d`. `task image:check` ends with an authentication-enabled run against the test provider, which needs ports 9400 and 9401 free.
6. **`### Access policy`:** everything is denied until the project decides otherwise. `is_allowed(user, permission)` in `backend/app/auth/policy.py` returns `False`; rewrite it with the project's rules. The decisions to make: which permissions exist (the example checks `example:read`); how the provider's claims (`sub`, `email`, groups or roles if the provider sends them) map to those permissions; and which routes require which. Protect an API route by taking `CurrentUserDep` and `PolicyDep` and refusing with 403 when the policy says no, as `GET /api/protected-example` does; pages that need a signed-in user go under `frontend/src/routes/_authenticated/`. The backend decides; the SPA only shows the result.

- [ ] **Step 2: Write the agent section**

In `template/AGENTS.md.tmpl`, after `## Scheduled jobs`, add `## Authentication`:

- Protect every API route that returns user-specific data with `CurrentUserDep` and `PolicyDep` from `app.auth`, deciding access in `is_allowed`. The backend is the authority; frontend checks only steer navigation.
- Pages for signed-in users go under `frontend/src/routes/_authenticated/`; load their data with the generated query options in the route loader, and render `AccessDenied` from `@/auth/access` for a 403.
- Make unsafe API calls only through the generated client, which adds `X-CSRF-Token`; a hand-written `fetch` would be refused. Sign-out stays a form POST to `/auth/logout`.
- Never log, store or return tokens, authorization codes, secrets or cookies. A new sensitive URL parameter goes into both `SENSITIVE_QUERY_PARAMETERS` lists, in `backend/app/logging.py` and `frontend/src/telemetry/redact.ts`.
- Test with the fixture provider in `backend/tests/auth/` (`sign_in`, `read_session`, and `idp.provider` for its switches), never a real provider. Every test there is scanned for sentinel leaks.

- [ ] **Step 3: Review both sections**

Read both sections once against Steps 1 and 2; every item must be present, with each paragraph and list item on one line.

- [ ] **Step 4: Run the template checks**

Run: `task test`

Expected: all pass, `2 deselected`. The rendered README and `AGENTS.md` contain no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "docs: explain authentication setup and the access policy"
```

---

### Task 11: SP7 acceptance and handoff

**Decisions:**

- D0-11: acceptance through `task verify` and `task verify:image` in initialized output; SP7 completes CI-12 and FE-35; the handoff.
- D1-08: `task verify` runs `setup` and `check`.
- D4-08: `task verify:image` runs `setup` and `image:check`.

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 2: Run both acceptance gates**

Run: `task verify`

Expected: `1 passed`. The streamed output comes from the application initialized with the maximum-length, non-ASCII identifiers. It shows the backend suite with `tests/auth/`, both Vitest projects with `src/auth/`, `check:api` with no diff, and `check:dev` with its authentication assertions, run without identity-provider configuration (CI-12).

Run: `task verify:image`

Expected: `1 passed`, with Playwright `6 passed` (packaged), the contract tests, pytest `11 passed` and Playwright `4 passed` (auth) against the initialized application's image, under the project `<slug>-check`.

- [ ] **Step 3: Run the packaged checks in the template checkout**

Run: `task --dir template image:check`

Expected: as in Task 9 Step 2.

- [ ] **Step 4: Check discovery**

Run: `task --dir template --list`

Expected: exactly SP6's list; `image:check:auth` is internal (CI-14).

- [ ] **Step 5: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–4, Task 1 Step 5, Task 6 Step 1, Task 8 Step 4 and Task 9 Steps 2 and 3, with its observed result line, the operating system, and the Docker engine and CPU architecture.
  - **Completed from earlier handoffs:**
    - CI-12: `check:dev` in the freshly initialized application, which has no `backend/.env`, sees the session endpoint report `enabled` false through Vite and still shows the name and "API connected".
    - FE-35: the authenticated layout route, its refusal, the login redirect and the conditional navigation (Tasks 8 and 9).
    - PC-11: `/auth/` paths keep the API's responses in production, in process and in the packaged image.
    - PC-02: identity providers are configured, never deployed; the fixture runs only in the test Compose file.
    - BE-25 and FE-41: the sentinel scans in process (Task 6) and against the container output and browser telemetry (Task 9).
  - **Outstanding verification, each with its consequence:**
    - **A real provider:** every flow ran against the fixture provider, as BE-55 requires; no commercial provider's discovery document, client authentication method or logout behaviour was exercised. The README's registration steps are the standard ones, not verified against a particular provider.
    - **Browsers other than Chromium, and `Secure` cookies on plain HTTP:** the browser tests run in Chromium only, and the packaged run turns `AUTH_SESSION_HTTPS_ONLY` off.
    - **Timing on CI:** the expiry test sleeps 2.1 s and the browser tests wait up to 20 s for a telemetry export; they ran only on this machine. SP8 runs them on both operating systems and both architectures.
    - **IC-01 and the second architecture:** only the contributor's operating system and the native architecture were exercised.

## Interfaces for later sub-projects

These names are fixed; the SP8 plan reuses them exactly.

- **The `app.auth` package** (`template/backend/app/auth/`):
  - `settings.AuthSettings` (`AUTH_ENABLED`, `AUTH_SERVER_METADATA_URL`, `AUTH_CLIENT_ID`, `AUTH_CLIENT_SECRET`, `AUTH_SESSION_SECRET`, `AUTH_SCOPES`, `AUTH_SESSION_MAX_AGE`, `AUTH_SESSION_HTTPS_ONLY`; read from the environment; blanks are unset).
  - `setup.add_auth(app, settings)`; `csrf.{SAFE_METHODS, tokens_match, require_csrf_token, csrf_protection, document_csrf_failures}`; `session.{User, AuthSession, oidc_client, OidcDep, current_user, CurrentUserDep}`; `policy.{Policy, is_allowed, get_policy, PolicyDep}`; `routes.{router, local_path, ProtectedExample}`.
- **Application state:** `app.state.auth_settings` always; `app.state.oidc` (the Authlib client named `oidc`) and `SessionMiddleware` only when enabled.
- **HTTP:** `GET /auth/login?next=`, `GET /auth/callback`, `POST /auth/logout` (form field `csrf_token`), `GET /auth/logged-out` (not in OpenAPI; 403 while disabled); `GET /api/auth/session` (`get_session`, always 200, `{enabled, authenticated, user, csrfToken, expiresAt}`), `GET /api/me` (`get_current_user`), `GET /api/protected-example` (`get_protected_example`). Every unsafe `/api/` operation documents a 403 problem. `RESERVED_PREFIXES` holds `/auth/`.
- **Generated client:** `getSession`, `getCurrentUser`, `getProtectedExample`, `getSessionOptions`, `getSessionQueryKey`, `getCurrentUserOptions`, `getCurrentUserQueryKey`, `getProtectedExampleOptions`.
- **Frontend:** `src/auth/login.ts` (`loginUrl`), `csrf.ts` (`attachCsrfToken`), `session-guard.ts` (`sessionGuard`, whose `onError` and `onSuccess` `main.tsx` passes to `QueryCache` and whose `onError` it passes to `MutationCache`, and `problemStatus`), `access.tsx` (`AccessRefused`, `AccessDenied`), `nav.tsx` (`ProtectedExampleLink`, `SignOutForm`); routes `/_authenticated` and `/_authenticated/protected-example`; the Vite proxy key `/auth/` with `changeOrigin: false`.
- **Backend tests:** `backend/tests/auth/` holds `idp.py` (`Provider`, `CLIENT_ID`, `CLIENT_SECRET`, `SESSION_SECRET`, `ACCESS_TOKEN`, `CODE_PREFIX`, `USERS`, `main`; `python -m idp` with `IDP_BROWSER_URL`, `IDP_SERVER_URL`, `IDP_PORT`), `conftest.py` (`idp`, `auth_env`, `app`, `client` with the sentinel scan, `sign_in`, `read_session`) and `test_settings.py`, `test_login.py`, `test_csrf.py`, `test_logout.py`, `test_access.py`. These are the Authlib integration tests CI-02 includes, run by `backend:test`; the frontend's are `src/auth/*.test.ts` and `src/auth/auth.test.tsx` in `frontend:test`. `isolated_environment` removes `AUTH_*`.
- **Packaged checks:** `image:check` ends with the internal `image:check:auth`, a second Compose run over `compose.yaml`, `compose.check.yaml` and `backend/tests/packaged/compose.auth.yaml` in the same project, which needs ports 9400 and 9401 and tears itself down. Counts: Playwright `packaged` 6, the contract tests, pytest `packaged` 11, Playwright `auth` 4. SP8's `image` jobs and `CHECK_IMAGE=<digest> task image:check` run it unchanged.
- **Dependencies for SP8:** `authlib`, `itsdangerous` and `joserfc` in `backend/pyproject.toml`'s `dependencies`; uv's resolution excludes Authlib's pre-releases (E7-05).
- **Documentation:** README `## Authentication` (`### Provider registration`, `### Authentication settings`, `### Local development`, `### Production`, `### Access policy`); `AGENTS.md.tmpl` `## Authentication`.

## Evidence

The design's evidence entries E7-01, E7-02, E7-03 and E7-04, and the earlier documents' E2-10, E2-21, E3-13, E3-24, E4-08, E5-15 and E5-23, are cited above without re-verification. PyPI's JSON listed Authlib 1.9.10 (uploaded 2026-11-20) as the latest release on 2026-11-27, requiring `cryptography>=45.0.1` and `joserfc>=1.6.8`, with `1.10.0b1` the newest pre-release.

The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS (arm64) with CPython 3.15.0 and uv 0.13.1; Authlib 1.9.10, joserfc 1.8.0, cryptography 50.0.2, itsdangerous 2.2.0, FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, pydantic 2.14.4, pydantic-settings 2.16.3, httpx2 2.16.2, structlog 26.1.0, pytest 9.2.0, Ruff 0.17.6 and ty 0.0.112; Node.js 26.13.0 with npm 11.20.0, `@hey-api/openapi-ts` 0.99.0, `@tanstack/react-router` 1.170.46 (`router-core` 1.171.39), `@tanstack/react-query` 5.108.4, React 19.3.1, Vite 8.4.0, Vitest 5.1.2, Playwright 1.65.1 (Chromium), Prettier 3.10.1, TypeScript 7.0.2 and 6.0.3; Docker Engine 29.8.2 (`linux/arm64`), Docker Compose 5.5.0 and Task 3.54.0. The probes ran in a throwaway uv project reproducing SP2's seams that SP7 uses (a stand-in `problem()` handler, `error_responses`, the httpx2 502/504 handlers, an owners-like POST route) with this plan's `app/auth/` modules and `tests/auth/` fixture; an npm project (`sp7/web`) with the generated client, this plan's `src/auth/` modules as first planned and code-based routes equivalent to the planned file routes; and a throwaway Compose project (`sp7probe-check`) with an image built from the probe. npm stood in for pnpm, which only installs. The npm project's session guard was `guardSession`, which subscribed to the query caches and which Task 7's cache callbacks (`sessionGuard`) have replaced: E7-16's expiry and two-page results and its run without `guardSession`, and E7-17's five unit tests and `tsc` run, describe that replaced guard, and no probe ran the cache callbacks. Every probe container, network and image was removed afterwards. The versions are observations, not pins (D0-12).

**E7-05** Authlib's Starlette client.

- **Probe:** `uv add authlib itsdangerous` resolved `authlib==1.9.10`, with `joserfc==1.8.0` and `cryptography==50.0.2` through it, while `1.10.0b1` was on PyPI: uv's default resolution leaves the pre-release out.

- **Source,** `authlib/integrations/base_client/registry.py`: `register(self, name, overwrite=False, **kwargs)` ends `self._registry[name] = (overwrite, kwargs)` and `return self.create_client(name)`.
- **Source,** `starlette_client/apps.py`: `authorize_redirect` calls `create_authorization_url` (which loads the server metadata first), saves the state data in `request.session`, and returns `RedirectResponse(rv["url"], status_code=302)`. `authorize_access_token` raises `OAuthError(error=error, description=description)` when the callback carries `error`, reads the state data from the session, clears it, calls `fetch_access_token`, and parses the ID token only `if "id_token" in token and "nonce" in state_data`. `base_client/sync_app.py`: a missing state raises `MismatchingStateError` (`error = "mismatching_state"`), and a nonce is generated only `if scope and "openid" in scope`.
- **Source,** `base_client/async_openid.py`: `parse_id_token` imports `joserfc.jwt`, `KeySet` and `JWSRegistry`, decodes with them and validates `CodeIDToken`, whose `validate_nonce` raises `joserfc.errors.InvalidClaimError("nonce")`. Every `joserfc` error derives from `JoseError`, which declares `error: str`; `OAuthError` has `error = "oauth_error"` and subclasses set their own.
- **Source,** `authlib/jose/__init__.py`: `deprecate("authlib.jose module is deprecated, please use joserfc instead.", version="2.0.0")`.
- **Source,** debug logging: `base_client/sync_app.py` has `log.debug(f"Using code_verifier: {code_verifier!r}")` and `async_app.py` has `log.debug(f"Fetch request token: {request_token!r}")`.
- **Docs** (https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html): `app.add_middleware(SessionMiddleware, secret_key="some-random-string")` with the comment "we need this to save temporary code & state in session"; `redirect_uri = request.url_for('auth_via_google')`, `return await oauth.google.authorize_redirect(request, redirect_uri)`, `token = await oauth.google.authorize_access_token(request)`, `user = token['userinfo']`; and "All other APIs are the same with Starlette." The Starlette page registers with `server_metadata_url=…` and `client_kwargs={'scope': 'openid profile email'}`, and says "You must store the `id_token` during login to use it later for logout."

**E7-06** RP-initiated logout.

- **Source,** `async_openid.py` `create_logout_url`: `if not end_session_endpoint: raise RuntimeError('Missing "end_session_endpoint" in metadata')`; with a post-logout URI it generates `state = generate_token(20)`.
- **Source,** `apps.py`: `validate_logout_response` raises `OAuthError(description='Missing "state" parameter')` or `'Invalid "state" parameter'`, then calls `self.framework.clear_state_data(request.session, state)`; `starlette_client/integration.py`'s `clear_state_data` does `session.pop(key, None)`.
- **Probe:** after `POST /auth/logout`, the session held only `_state_oidc_29ElO30cZhgKjnucPmV8`; following the fixture's end-session redirect, `GET /auth/logged-out` answered `303 /` with `session=null; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; httponly; samesite=lax`. Replaying it gave `400 {'detail': 'Sign-out could not be confirmed.'}`. With `end_session_endpoint` omitted, logout answered `303 /` with the same deleting cookie.

**E7-07** Starlette 1.10.0's session middleware.

- **Source,** `starlette/middleware/sessions.py`: `data = self.signer.unsign(data, max_age=self.max_age)`, with `BadSignature` giving an empty session; the cookie is written only `if session.modified and session`, and deleted with `expires=Thu, 01 Jan 1970 00:00:00 GMT` when `session.modified and not initial_session_was_empty`. The `Secure` flag is added only `if https_only`.
- **Source,** `starlette/requests.py`: `assert "session" in self.scope, "SessionMiddleware must be installed to access request.session"`. `starlette/middleware/__init__.py`: `Middleware` keeps `self.cls`, `self.args` and `self.kwargs`.
- **Probe:** with `AUTH_SESSION_MAX_AGE=1`, `/api/me` gave 200; after `client.cookies.clear()` and `client.cookies.set("session", <the same value>)` it still gave 200; with the signature's last character changed it gave 401; and the original value set again after 2.1 s gave 401 (`application/problem+json`, `Sign in first.`).

**E7-08** FastAPI 0.165.0 in the probe.

- Application-level `dependencies=[csrf_protection]` applied to an included router's `POST`: missing token `403 application/problem+json {'detail': 'Missing or invalid CSRF token.'}`, a latin-1 `café` header 403, the session's token 201, anonymous 201.
- `request.url_for("callback")` found the route in the included router and built `http://testserver/auth/callback`; `url_for("logged_out")` built `http://testserver/auth/logged-out`.
- With `alias_generator=to_camel` and `validate_by_name=True`, the session endpoint answered `{'enabled': True, 'authenticated': True, 'user': {…}, 'csrfToken': '…', 'expiresAt': 1795789567}`, and the schema listed `csrfToken` and `expiresAt`.
- The OpenAPI wrapper gave the POST `['201', '403', '422', '500']` and the GET no 403; paths were `['/api/auth/session', '/api/me', '/api/protected-example', '/api/things']`, with no `/auth/` path; operation IDs `get_session`, `get_current_user`, `get_protected_example`.

**E7-09** Startup validation and secrets.

- **Probe:** with `AUTH_SESSION_SECRET=SENTINEL-short`, `hide_input_in_errors=True` printed `Value error, AUTH_SESSION_SECRET must be at least 32 bytes [type=value_error]`; without it the same line continued `input_value={'enabled': 'true', 'serv...cret': 'SENTINEL-short'}`. A field error (`AUTH_SESSION_MAX_AGE=SENTINEL-not-a-number`) with it showed only `Input should be a valid integer, unable to parse string as an integer [type=int_parsing]`.
- **Probe:** with `env_ignore_empty=True`, a dotenv file holding `AUTH_ENABLED=`, `AUTH_CLIENT_SECRET=`, `AUTH_SERVER_METADATA_URL=` and `AUTH_SCOPES=openid` gave `False None None 'openid'`, and an empty `AUTH_CLIENT_ID` in the environment gave `None`.
- **Probe:** `uvicorn.run('app.main:create_app', factory=True, …)` with authentication enabled and settings missing exited 1 after a traceback through `uvicorn/config.py` `self.loaded_app = self.loaded_app()`, ending `authentication is enabled but AUTH_SERVER_METADATA_URL, AUTH_CLIENT_ID, AUTH_CLIENT_SECRET is not set`; no output contained `SENTINEL`. **Source,** Uvicorn 0.54.0 `config.py` lines 513–518: the factory call is wrapped in `except TypeError` only (`logger.error("Error loading ASGI app factory: %s", exc)`), so a `ValidationError` propagates and the process exits 1.

**E7-10** The standard library and Starlette's redirects.

- **Probe:** `secrets.compare_digest(b'caf\xc3\xa9', b'x')` returned `False`; `secrets.compare_digest('café', 'x')` raised `TypeError: comparing strings with non-ASCII characters is not supported`.
- **Probe:** `RedirectResponse("/\t/x")` sent `Location: /%09/x` and `RedirectResponse("/\\x")` sent `/%5Cx`.
- **Source:** Starlette 1.10.0 `requests.py` line 279 and `formparsers.py` line 82: "The `python-multipart` library must be installed to use form parsing." FastAPI 0.165.0's `METADATA` lists `python-multipart>=0.0.18` only under the `standard`, `standard-no-fastapi-cloud-cli` and `all` extras; SP2 installs plain `fastapi`. The probe's fixture token endpoint and logout route parsed their bodies with `urllib.parse.parse_qs` instead, and both flows passed.

**E7-11** The fixture provider and the in-process flow.

- **Source,** joserfc 1.8.0: `RSAKey.generate_key(key_size=2048, parameters=None, private=True, auto_kid=False)`; `jwt.encode(header, claims, key, …) -> str`; `as_dict(self, private=False, **params)`.
- **Probe:** under `--import-mode=importlib`, a test doing `import helper` for a sibling `tests/auth/helper.py` failed with `ModuleNotFoundError: No module named 'helper'`. `tests/auth/conftest.py` loaded `idp.py` with `importlib.util.spec_from_file_location` instead; `uvicorn.Server.run` served the provider on a daemon thread; `ruff check` (default rules plus `I`) and `ty check` passed on the package and the tests as first planned. The changes made since have not been probed: `AuthSettings`' `model_config` without `env_file` and `extra="ignore"`, and `test_blank_auth_values_leave_authentication_off` setting blank variables instead of reading a `.env` file. `uv run --directory <project>/tests/auth python -c "import idp, authlib; …"` found the project upwards and printed `fixture-client 1.9.10`, which is the README's local try-out command.
- **Probe, 22 tests passed:** the login redirect was `…/authorize?response_type=code&client_id=fixture-client&redirect_uri=http%3A%2F%2Ftestserver%2Fauth%2Fcallback&scope=openid+profile+email&state=…&nonce=…`, and the session held `['_state_oidc_…', 'next']`; after the callback the session keys were `['csrf_token', 'expires_at', 'id_token', 'user']`; open-redirect targets, including a tab and a backslash, landed on `/`; a forged state, a provider `error`, a replayed callback and a changed nonce each gave `400 Sign-in failed.`, logging `error=mismatching_state`, `access_denied`, `mismatching_state` and `invalid_claim`; an unreachable discovery URL gave `502` with no `Set-Cookie`; the logout redirect carried the stored ID token as `id_token_hint`.
- **Probe:** an httpx2 client's GET of an end-session URL logged `httpx2 HTTP Request: GET http://127.0.0.1:9400/end-session?id_token_hint=eyJ.SENTINEL.sig&post_logout_redirect_uri=%2F&state=s "HTTP/1.1 302 Found"`: the whole query, `id_token_hint` included, which is why Task 4 adds the parameter to the redaction lists. `TestClient` is an httpx2 client and logs its requests the same way (E2-10).

**E7-12** Vite's proxy shorthand.

- **Source,** Vite 8.4.0 `dist/node/chunks/node.js` `proxyMiddleware`: `if (typeof opts === "string") opts = { target: opts, changeOrigin: true };`, and context matching `return (url) => url.startsWith(context);`.
- **Probe:** with `'/auth': target`, the browser was sent to `http://127.0.0.1:8765/auth/callback?code=…`, the backend's own port, and never returned to the SPA; with `'/auth': { target, changeOrigin: false }` the callback was `http://localhost:5173/auth/callback` and sign-in completed.

**E7-13** Hey API's generated client.

- **Generated,** `@tanstack/react-query.gen.ts`: `getSessionQueryKey`, `getSessionOptions`, `getCurrentUserOptions`, `getProtectedExampleOptions`, each `queryFn: async ({ queryKey, signal }) => { const { data } = await getSession({ ...options, ...queryKey[0], signal, throwOnError: true }); return data; }`.
- **Generated,** `client/client.gen.ts`: `for (const fn of interceptors.request.fns) { if (fn) { request = await fn(request, opts); } }`; `utils.gen.ts`: `type ReqInterceptor<Req, Options> = (request: Req, options: Options) => Req | Promise<Req>`.
- **Docs** (https://heyapi.dev/docs/openapi/typescript/clients/fetch): "Interceptors (middleware) can be used to modify requests before they’re sent", registered with `client.interceptors.request.use(myInterceptor)`, and the Auth example `request.headers.set('Authorization', 'Bearer <my_token>');`.
- **Probe:** with `attachCsrfToken`, a signed-in browser's `POST` carried `x-csrf-token` and succeeded; the unit test recorded `GET /api/auth/session` (no token), `POST` (`session-token`), `GET` (no token).

**E7-14** TanStack Query 5.108.4.

- **Source,** `query-core/src/queryCache.ts`: `QueryCacheConfig` declares `onError?: (error: DefaultError, query: Query<unknown, unknown, unknown>) => void`, `onSuccess?: (data: unknown, query: Query<unknown, unknown, unknown>) => void` and `onSettled`, kept by `constructor(public config: QueryCacheConfig = {})`. `query.ts` calls `this.#cache.config.onSuccess?.(data, this as Query<any, any, any, any>)` after `this.setData(data)`, and `this.#cache.config.onError?.(error as any, this as Query<any, any, any, any>)` after dispatching `{ type: 'error', error }`. `mutationCache.ts`: `MutationCacheConfig.onError?: (error: DefaultError, variables: unknown, onMutateResult: unknown, mutation: Mutation<unknown, unknown, unknown>, context: MutationFunctionContext) => Promise<unknown> | unknown`, kept by `constructor(public config: MutationCacheConfig = {})`. **Docs** (the generated `QueryCacheConfig` and `MutationCacheConfig` reference pages): "Global callbacks that fire for every query handled by a `QueryCache`, regardless of which component or observer triggered it", "these callbacks are always called", and, for mutations, "If a callback returns a promise, it will be awaited before the mutation continues." These were read on 2026-11-27 from TanStack Query's `main` branch, not re-run against 5.108.4.
- **Source,** `query.ts`: `override destroy(): void { this.cancel({ silent: true }) … }`, so clearing the cache also cancels a query's fetch.
- **Source,** `queryObserver.ts` `shouldLoadOnMount`: a query loads on mount only when `query.state.data === undefined && !(query.state.status === 'error' && resolveQueryValue(options.retryOnMount, query) === false)`, so `retryOnMount: false` lets a component read a cached 403 without a second request.
- **Source,** `focusManager.ts`: `window.addEventListener('visibilitychange', listener, false)`. `react-query/src/suspense.ts`: `const MIN_SUSPENSE_TIME_MS = 1000`, clamping a suspense query's `staleTime` to at least that.

**E7-15** TanStack Router (`router-core` 1.171.39).

- **Source,** `router.ts` `navigate`: `if (hrefScheme || reloadDocument) { … return documentNavigation(this, reloadHref, rest) }`, and `documentNavigation` ends `window.location.href = href`.
- **Docs** (https://tanstack.com/router/latest/docs/guide/authenticated-routes): the `src/routes/_authenticated.tsx` example with `beforeLoad` and `throw redirect({`; "The `redirect()` function takes all of the same options as the `navigate` function"; and, for non-redirected authentication, "This keeps the user on the same page, but still allows you to render a login form", returning `<Login />` instead of `<Outlet />`. (https://tanstack.com/router/latest/docs/framework/react/api/router/NavigateOptionsType): `reloadDocument` "If `true`, navigation to a route inside of router will trigger a full page load instead of the traditional SPA navigation."; `href` "can be used instead of `to` to navigate to a fully built href".
- **Probe:** in `beforeLoad`, `location.href` was `/protected-example?tab=1`, and the login request was `/auth/login?next=%2Fprotected-example`.

**E7-16** The SPA in Chromium (Playwright 1.65.1, against Vite, the probe backend and the fixture provider).

- A direct link to `/protected-example?tab=1` signed in and returned there; the 403 showed the denial with `role="status"`; a mutation carried the token.
- A background page reported `document.visibilityState` `visible`, and `page.bringToFront()` triggered no refetch (`REFETCHED 0`); dispatching `visibilitychange` with `bubbles: true` did.
- After `context.clearCookies({ name: 'session' })` and that event, `/api/me` answered 401 and the page went through `/auth/login?next=%2Fprotected-example` back to Ada.
- In the two-page test, with page one's login navigation held by `page.route`, the held `/api/me` failed with `net::ERR_ABORTED`; fulfilling it afterwards raised nothing; page one then showed Bea and no `Ada` text.
- Without `guardSession`, both the expiry and the two-page tests timed out waiting for the login request; without `cancelQueries` alone, the request was still aborted, because `queryClient.clear()` cancels too (E7-14).
- With authentication off, `/protected-example` showed the refusal and requested only `/api/auth/session`, and the home page showed no "Sign out".

**E7-17** Unit tests and types.

- **Probe:** `node -e "new Request('/api/auth/session')"` raised `TypeError: Failed to parse URL from /api/auth/session`, so the Node tests set `baseUrl`. The guard's and the CSRF hook's tests (five) passed in Vitest's Node environment.
- **Probe:** a `fetch` stub typed `(request: Request) => …` failed `tsc` with `TS2322 … Type 'URL | RequestInfo' is not assignable to type 'Request'`; `(input: RequestInfo | URL)` with `new Request(input)` passed. The probe's modules, routes, tests and Playwright spec passed `tsc` under TypeScript 7.0.2 and 6.0.3.

**E7-18** The authentication-enabled Compose run (probe image `sp7probe:check`).

- **Probe:** `docker compose config` over the three files rendered the bind source as the absolute path of `./backend/tests/auth` beside the first file, `read_only: true`, and `healthcheck: {disable: true}`. `docker inspect` showed the idp's health check as `{"Test":["NONE"],…}` and no health state, and `up --detach --wait` reported `Container sp7probe-check-idp-1 Healthy`.
- **Probe:** from the host, `/auth/login` redirected to the published `localhost` port's `/authorize`, the callback answered 303, and `/api/me` returned Ada: the application reached `http://idp:9400` for discovery, token and keys, and `python -m idp` ran from the read-only mount in the image.
- **Probe:** without SP5's filter, `docker compose logs app` showed `"GET /auth/callback?code=SENTINEL-CODE-e3845dd68ca3c364&state=… HTTP/1.1" 303 See Other`; the provider printed no request lines.
- **Probe:** `docker compose down --volumes` with only the two default files removed `app` and printed `Network sp7probe-check_default Resource is still in use`; with all three files it removed `idp` and the network. A second `down` on the removed project printed nothing and succeeded.

**E7-19** Task 3.54.0. In a probe Taskfile, a task called with `task: inner` saw `CHECK_IMAGE=unset BASE_URL=unset` although its caller's `env` set both, and saw its own `COMPOSE_FILE`; its `defer` ran before the caller's next command, and the caller's `defer` ran last.

**E7-21** pytest 9.2.0. A `tests/auth/conftest.py` fixture `def app(auth_env, app): return app` overrode the root fixture of the same name, received the parent's value built after `auth_env`, and the root's `logs` fixture, requested by a test in `tests/auth/`, received the overriding application.

**E7-22** React 19.3.1 (`react-dom-client.development.js`): the controlled-input warning skips types in `hasReadOnlyValue = { button, checkbox, image, hidden, radio, reset, submit }`.
