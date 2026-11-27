# SP7 — Authentication: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** BE-48–BE-55, FE-57–FE-60.
- **Depends on:**
  - SP2: settings conventions, Problem Details, the session-free core, and the reverse-proxy-aware URL building that `url_for` gives through trusted forwarded headers.
  - SP3: the router, the generated client, `QueryClient`, and the Vite proxy.
  - SP4: the reserved prefixes in `app/frontend.py`, `image:check` and `compose.check.yaml`.
  - SP5: redaction, the OTLP receivers and frontend telemetry.
- **Delivers:**
  - OpenID Connect login, callback and logout with Authlib;
  - signed-cookie sessions and CSRF protection;
  - current-user access and a deny-by-default access policy;
  - a protected example with React authenticated routes and session-state isolation;
  - the identity-provider fixture with sentinel checks.

## 1. Intent

A generated application starts and works with no identity provider at all, while its protected parts stay locked. When an operator enables authentication with their provider's details, users sign in through the provider, land back where they were going, and sign out of both the application and the provider. Nothing about the flow leaks into logs or telemetry. One user's data never appears to the next user in the same browser. Access stays denied until the consuming project writes its own policy.

## 2. Goals, non-goals, anti-goals

- **Goals:** the units in §8, built as one cohesive feature that joins the core only at D0-06's integration points.
- **Non-goals:**
  - a built-in user store, roles or a policy;
  - SPA-side login pages;
  - token refresh, bearer-token APIs and multiple providers.

  These are application-specific choices beyond the baseline.
- **Anti-goals:**
  - unauthenticated access on any configuration or provider failure;
  - an open redirect through the post-login destination;
  - state-changing requests accepted without the CSRF token;
  - codes, tokens, secrets or cookies in logs, traces or container output;
  - user A's data rendered for user B.

## 3. Constraints

The units in §8, plus IN-01, IC-01–IC-07, CI-14. The session lives in a Starlette signed cookie, which is readable but not modifiable by the client (E7-01).

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| CSRF protection (BE-49) | (a) Synchronizer token: a random per-session token stored in the session. It is required as `X-CSRF-Token` on unsafe API requests and as a `csrf_token` form field on logout, with SameSite=Lax as defence in depth. (b) Fetch Metadata headers alone. (c) Custom-header-only. | **(a).** OWASP recommends the synchronizer token pattern for stateful applications. It treats SameSite as defence in depth, not a replacement. It requires an Origin/Referer fallback for Fetch Metadata, and custom headers cannot protect the logout form POST (E7-02). |
| Where the CSRF token reaches the SPA | (a) In the JSON from `GET /api/auth/session`, same-origin only. (b) A readable cookie (double-submit). | **(a).** One source of truth. A non-HttpOnly cookie is not needed. The session cookie stays HttpOnly (E7-01). |
| Running the identity-provider fixture for packaged checks | (a) A test-only Compose service started from the application image, with the fixture file mounted read-only. It advertises a browser-facing authorization URL on a published port and a server-facing token URL at its service name. (b) A process on the host reached through a host-gateway mapping. | **(a).** Services reach each other by service name on the container port (E7-03), and the published port serves the host's browser. No host networking tricks, no extra image. It is test infrastructure only; the deployment stays one service (PC-01). |

## 5. Design

**D7-01 Module and settings (`backend/app/auth/`).** `AuthSettings` uses the prefix `AUTH_` and reads the process environment only (D0-08).

| Field | Default | Notes |
|---|---|---|
| `enabled` | `false` | Authentication is off until explicitly enabled (BE-52). |
| `server_metadata_url` | | OIDC discovery URL. Required when enabled. |
| `client_id` | | Required when enabled. |
| `client_secret` | | Required when enabled. |
| `session_secret` | | Required when enabled; at least 32 bytes. |
| `scopes` | `openid profile email` | |
| `session_max_age` | `28800` (8 h) | Seconds. |
| `session_https_only` | `true` | Sets the cookie's `Secure` flag. |

- **Validation:** when `enabled` is true, a model validator rejects missing or short values. `create_app()` then fails, and the launcher exits non-zero before serving (BE-52).
- **Authlib:** `create_app` registers one Authlib Starlette OAuth client named `oidc` from the discovery URL, per Authlib's documented FastAPI integration (BE-48).
- **Sessions:** it adds Starlette's `SessionMiddleware`, configured with the session secret, `max_age`, `same_site="lax"` and `https_only` (E7-01).
- **Disabled mode:** neither Authlib nor the session middleware is registered.
- **Logging:** Authlib's logger is pinned at WARNING.
- **Dependencies:** `pyproject.toml` lists three:
  - `authlib`;
  - `itsdangerous`, which `SessionMiddleware` requires (E7-01);
  - `joserfc`, because the callback catches its errors: Authlib raises a `joserfc.errors.JoseError` subclass for a bad ID token, which D7-02 answers with a 400 (E7-05).
- **Integration (BE-50):** the feature joins the core only at D0-06's integration points: `create_app` (settings, middleware, routers, the CSRF dependency and the OpenAPI extension), the reserved `/auth/` prefix, the Vite `/auth/` proxy entry, the client hook and session guard in `main.tsx`, the navigation in `__root.tsx`, the `pyproject.toml` dependencies, and the authentication-enabled packaged run.

**D7-02 Endpoints.**
- **Browser navigations:**
  - `GET /auth/login?next=<path>`. `next` must be a local absolute path: it starts with `/`, not `//` or `/\`, and has no scheme. Anything else becomes `/`. The value is stored in the session, then Authlib's `authorize_redirect` runs with the callback URL from `url_for` (FE-58).
  - `GET /auth/callback`. Authlib's `authorize_access_token` validates state, nonce and the ID token. On success:
    1. Clear the session, so the pre-login session is not reused (E7-02, login CSRF).
    2. Store `user` (`sub`, `name`, `email`), `id_token`, a fresh `csrf_token` (`secrets.token_urlsafe(32)`) and `expires_at`.
    3. Redirect to the stored `next`.

    On any provider or validation error, it responds with Problem Details 400, or 502 when the provider is unreachable, and establishes no session (BE-52).
  - `POST /auth/logout`, a form with a `csrf_token` field (BE-51):
    1. If the session has no signed-in user, redirect to `/`. Otherwise verify the CSRF token. Signing out after a session has expired therefore returns to `/` instead of a 403 page.
    2. Read the stored ID token and clear the session.
    3. If the discovery metadata has `end_session_endpoint`, return Authlib's documented RP-initiated logout redirect (`logout_redirect`), with the ID token as the hint and `/auth/logged-out` as the post-logout redirect URI. Otherwise redirect to `/`, because `logout_redirect` raises an error without that metadata.
  - `GET /auth/logged-out` is the post-logout endpoint of Authlib's documented RP-initiated logout pattern (BE-51). It:
    1. Validates the provider's logout response as that pattern does.
    2. Removes the logout state that Authlib stores in the session when a post-logout redirect URI is given (E7-04). This is what leaves the session truly empty.
    3. Redirects to `/`.

  These routes are excluded from OpenAPI (D0-07). SP4's GET/HEAD reserved-prefix list gains `/auth`.
- **API, in OpenAPI:**
  - `GET /api/auth/session` (`get_session`) returns `{enabled, authenticated, user?, csrfToken?, expiresAt?}` and is always 200.
  - `GET /api/me` (`get_current_user`) returns 200 with the user. It returns 401 when there is no session or it has expired, and 403 when authentication is disabled (BE-49, BE-53).
  - `GET /api/protected-example` (`get_protected_example`) requires an authenticated user and `policy(user, "example:read")`. It returns 401 or 403 otherwise (BE-49, BE-53).

**D7-03 CSRF enforcement.** A dependency is added to `FastAPI(dependencies=[…])` in `create_app`. For an unsafe method (anything but GET, HEAD and OPTIONS) on a path under `/api/`, when the request carries an authenticated session, it requires the `X-CSRF-Token` header to equal the session token, compared with `secrets.compare_digest`. Otherwise it returns a 403 problem.
- **OpenAPI:** the feature extends the generated schema through FastAPI's documented `openapi()` override (E3-18), adding a 403 `application/problem+json` response to every unsafe operation. The schema thereby describes the CSRF failure (BE-04) and still does not depend on settings.
- **Anonymous requests and disabled mode:** unaffected.
- **Logout:** checks its form field itself.
- **Frontend:** `src/auth/csrf.ts` attaches the header to unsafe requests made by the generated client. It uses the client's documented request-configuration hook and reads the token from the cached session query.

**D7-04 Access policy (deny by default).** `app/auth/policy.py` defines `is_allowed(user, permission) -> bool`, which returns `False`. It is provided through a FastAPI dependency (`PolicyDep`) so that tests replace it with FastAPI's standard dependency overrides. There is no other hook. The consuming project rewrites `is_allowed` (BE-53). The README's access-policy section lists the decisions it must make: which permissions exist, how claims map to them, and which routes require which (BE-54).

**D7-05 React integration (`frontend/src/auth/`).**
- **Authenticated layout:** `src/routes/_authenticated.tsx` is a pathless layout route following TanStack Router's authenticated-route pattern (FE-57). Its `beforeLoad` loads `getSessionOptions()` through `context.queryClient`:
  - If authentication is disabled, it renders an access-refused component (BE-53).
  - If the user is unauthenticated, it does a full-page navigation to `/auth/login?next=<current path and search>`. The backend validates `next` (FE-58).
- **Protected example:** `src/routes/_authenticated/protected-example.tsx`.
  - Its loader preloads two queries with `ensureQueryData` (FE-14): `getCurrentUserOptions()`, the signed-in user's own data from `/api/me`, and `getProtectedExampleOptions()`.
  - It shows the current user's name and email, and the example payload when the policy grants it.
  - A 403 renders an access-denied component that announces itself with `role="status"`. Backend authorization stays authoritative (FE-58).
- **Navigation:** a link to it and a "Sign out" button form, both in `__root.tsx` (D0-06), appear only when they apply. Rendering them on every page keeps the session query observed, and the home route imports nothing from `src/auth/`.
- **Session-state isolation** (FE-59), in `src/auth/session-guard.ts`. These events trigger isolation:
  - a 401 from any query or mutation, seen through `QueryCache`/`MutationCache` `onError`;
  - a session query whose `user.sub` differs from the last one seen. The session query refetches on window focus, which is TanStack Query's default, so an open page notices that a different user has signed in from another tab.

  On any of them, run `queryClient.cancelQueries()` first, so in-flight responses are aborted and cannot repopulate the cache. Then run `queryClient.getMutationCache().clear()` and `queryClient.clear()`, invalidate the router, and do a full-page navigation to the login flow. Logout and login are full-page navigations themselves, which discard all in-memory state.

**D7-06 Identity-provider fixture (`backend/tests/auth/idp.py`, test-only).**
- **What it is:** a Starlette application that uses only libraries already among the application's runtime dependencies, so it runs inside the application image.
- **Endpoints:**
  - discovery, with a browser base URL and a server base URL;
  - `/authorize`, which auto-approves the configured user A or user B and redirects with a sentinel code and the state;
  - `/token`, which checks the sentinel client secret and code, and issues an RS256 ID token and a sentinel access token;
  - `/jwks`;
  - `/end-session`, which can be turned off to omit `end_session_endpoint` from discovery.
- **How it runs in process:** tests serve it with Uvicorn on a thread, with its own access log turned off, so its `id_token_hint` never reaches the log scan.
- **How it runs packaged:** as the `idp` service of a second, authentication-enabled Compose run, which combines `compose.yaml`, `compose.check.yaml` and `backend/tests/packaged/compose.auth.yaml`.
  - That file adds `idp`, started with `python -m` from `image: ${CHECK_IMAGE}`, with the fixture directory mounted read-only and `healthcheck: disable: true`. Without that, it would inherit the application's health check (E4-08).
  - It gives `app` the `AUTH_*` settings, including `AUTH_SESSION_HTTPS_ONLY=false` for `http://localhost:8000`, and `FRONTEND_OTEL_*` pointing at the test's receiver.
  - The default packaged run stays authentication-off, so it keeps checking the image's default configuration.
- **Sentinels:** the client secret, session secret, authorization code, access token and ID token are distinctive strings (BE-55).

**D7-07 README sections (BE-54).**
- **Provider registration:** redirect URI `https://<host>/auth/callback`, post-logout redirect URI `https://<host>/auth/logged-out`.
- **Settings:** every `AUTH_*` setting.
- **Local development:** `AUTH_SESSION_HTTPS_ONLY=false` on `http://localhost`, and running the fixture provider for a local try-out.
- **Production:** a generated session secret, `https_only` on, and trusted forwarded headers (SP2) so `url_for` builds `https` callbacks.
- **Access-policy decisions:** D7-04.

## 6. Interfaces

- **Produces:**
  - `AuthSettings`, `CurrentUserDep`, `PolicyDep` and `is_allowed`;
  - the session API (`getSessionOptions`, `getCurrentUserOptions`, `getProtectedExampleOptions` in the generated client);
  - the `_authenticated` layout route and the session guard;
  - the IdP fixture and its sentinels;
  - the `idp` service in `backend/tests/packaged/compose.auth.yaml` and the Playwright project `auth`.
- **Consumes:** the SP2–SP5 items in the header.

## 7. Verification

| Check | Proves |
|---|---|
| Backend pytest (`backend/tests/auth/`, fixture on a thread): login redirect and state; successful callback creates a session; `next` round trip; open-redirect attempts (`//evil`, `https://evil`) land on `/`; `/api/me` gives 200, then 401 after the session expires (short `session_max_age`) and with a tampered cookie | BE-48, BE-49, BE-52 |
| CSRF: an unsafe request with a session and a missing or wrong token gets 403; the correct token succeeds; anonymous requests are unaffected | BE-49 |
| Logout with `end_session_endpoint` redirects to the fixture's end-session endpoint with the ID token hint and a post-logout URI of `/auth/logged-out`, which redirects to `/`; with it omitted, redirects to `/`; the session is cleared either way | BE-51 |
| Disabled mode: the application starts with no `AUTH_*` values, protected API operations return 403, and the session endpoint reports `enabled: false`. Enabled with a missing secret fails at startup. Provider unreachable at login gives 502 and no session. | BE-52, BE-53 |
| The protected example gets 403 under the default policy, and 200 when the test overrides `PolicyDep` | BE-53 |
| Sentinel scan, in-process: across every flow above, captured stdout JSON and the SP5 OTLP receiver (traces and logs) contain none of the sentinels or session cookie values | BE-25, BE-55 |
| Playwright project `auth`, in the authentication-enabled packaged run (D7-06). It covers protected direct link → login → return to that page, and the access-denial message. It simulates session expiry by deleting the session cookie, so the next API call gets 401 and the login flow starts (pytest covers expiry on the server). For isolation, user A's page refetches `/api/me` while route interception holds the request back. A second page in the same browser context signs out and signs in as user B. When the first page regains focus, its session query sees user B and the guard discards A's data. The held response is then released and never renders. Frontend telemetry goes to a receiver the test starts, and no payload contains a sentinel. | FE-57–FE-60, FE-41, BE-55 |
| Default, authentication-off packaged run: the protected React route shows the access-refused component | BE-53 |
| Packaged container output: after the browser's callback carrying the sentinel code has passed through the launcher-started Uvicorn, `docker compose logs app` contains no sentinel, and its `uvicorn.access` line shows `code=REDACTED`. The scan runs before the authentication-enabled run is torn down. | BE-25, BE-55 |
| FE-35's authenticated navigation, carried here from SP3 (D0-11) | FE-35 |
| Review: the feature joins the core only at D0-06's integration points (D7-01). No check executes its removal: the user's feature-removal decision withdraws removal verification (CI-03, D0-06, D8-08). | BE-50 |
| Review: README sections | BE-54 |

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-48 | Authentication | OpenID Connect | Integration | Include Authlib as a runtime dependency and a working OpenID Connect integration in every generated application. Follow Authlib’s documented FastAPI integration. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) |
| BE-49 | Authentication | OpenID Connect | Flows and protection | Supply login, callback, logout, session handling, CSRF protection for session-authenticated state-changing requests, current-user access and a protected example with React integration, including the Frontend → Routing → Authentication requirements. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-50 | Authentication | OpenID Connect | Removal | Keep authentication-specific code and its wiring removable without rewriting unrelated application code. |  |
| BE-51 | Authentication | OpenID Connect | Logout | Sign out with a same-origin HTML form POST to the backend logout endpoint, a navigation rather than a generated-client call, so the browser can follow a redirect to the provider. The endpoint takes the stored ID token and clears the session. When the provider’s discovery metadata advertises `end_session_endpoint`, it then ends the provider session through Authlib’s documented RP-initiated logout, whose post-logout endpoint redirects to `/`; otherwise, because `logout_redirect` raises an error without that metadata, it redirects to `/`. Verify both paths with the identity-provider fixture. | [Authlib RP-initiated logout](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html#rp-initiated-logout) · [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html) |
| BE-52 | Authentication | OpenID Connect | Configuration and enforcement | Preserve first-run startup without provider credentials: authentication is disabled until explicitly enabled by configuration. When enabled, validate required provider and session configuration at startup, enforce access on protected routes and never fall back to unauthenticated access on configuration or provider failure. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) |
| BE-53 | Authentication | OpenID Connect | Default access | While authentication is disabled, protected operations and protected React routes refuse access. When it is enabled, deny access by default until the consuming project’s access policy grants it. | [OWASP deny by default](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) |
| BE-54 | Authentication | OpenID Connect | README configuration | In the application README, describe provider and session configuration for local development and production, and the application access-policy decisions the consuming project must supply. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| BE-55 | Authentication | OpenID Connect | Verification | Test the implemented flows and failure cases with a controlled identity-provider fixture rather than requiring a real provider account. Extend the existing authentication fixture with sentinel credentials, tokens and authorization codes; verify their absence from generated frontend and backend logs and traces, including container output. Check container output from the running packaged image after the login flow’s callback, carrying a sentinel authorization code, has passed through its launcher-started Uvicorn server, because in-process TestClient requests bypass Uvicorn’s access log. | [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) · [Authlib Starlette OIDC integration](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html) · [Starlette session middleware](https://starlette.dev/middleware/#sessionmiddleware) · [OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) · [OpenTelemetry sensitive-data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/) |
| FE-57 | Routing | Authentication | Integration | Integrate TanStack Router’s documented authenticated-route pattern with the generated Authlib implementation. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-58 | Routing | Authentication | Session navigation and authority | When authentication is enabled, preserve and validate the intended local destination through login. Handle unauthenticated or expired sessions through the login flow and show access denial for authenticated users without permission. Backend authorization remains authoritative. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |
| FE-59 | Routing | Authentication | Session-state isolation | On logout, detected session expiry or authenticated-user change, discard the previous session’s user-specific query, mutation and route data. Coordinate request cancellation and navigation so late responses cannot restore that data or render it for the next user. Use the existing libraries’ documented lifecycle APIs. | [QueryClient cancellation and clearing](https://tanstack.com/query/latest/docs/reference/QueryClient) · [Router authentication](https://tanstack.com/router/latest/docs/guide/authenticated-routes) |
| FE-60 | Routing | Authentication | Verification | Verify protected direct links, return after login, session expiry and access denial. Extend authentication tests to verify logout and subsequent login as a different user, including an outstanding request, without displaying the previous user’s data. | [Authenticated routes](https://tanstack.com/router/latest/docs/guide/authenticated-routes) · [Authlib FastAPI integration](https://docs.authlib.org/en/stable/oauth2/client/web/fastapi.html) |

## 9. Evidence

Checked 2026-11-26.

- **E7-01** Starlette `SessionMiddleware` (Starlette 1.10.0, `docs/middleware.md` and `starlette/middleware/sessions.py`).
  - "Adds signed cookie-based HTTP sessions. Session information is readable but not modifiable."
  - "The session cookie is always set with the `"HttpOnly"` flag".
  - Defaults: `max_age` "Defaults to 2 weeks", `same_site` "Defaults to `'lax'`", `https_only` "Defaults to `False`".
  - `docs/index.md`: "`itsdangerous` - Required for `SessionMiddleware` support."
- **E7-02** OWASP CSRF Prevention Cheat Sheet (commit bebba539, 2026-11-10).
  - "**Stateful software should use the synchronizer token pattern**".
  - "`SameSite` is useful as a defense-in-depth control but it does not replace a proper CSRF defense in most deployments."
  - "a fallback to standard origin verification headers **is a mandatory requirement** for any Fetch Metadata implementation."
  - "Login CSRF can be mitigated by creating pre-sessions … the session should be destroyed and a new one should be made to avoid session fixation attacks".
- **E7-03** Compose networking (https://docs.docker.com/compose/how-tos/networking/).
  - "Each container for a service joins the default network and is both reachable by other containers on that network, and discoverable by its service name."
  - "Networked service-to-service communication uses the `CONTAINER_PORT`. The host port is only used when accessing the service from outside the network."

- **E7-04** RP-initiated logout state. Read in Authlib 1.9.10 (wheel from PyPI, released 2026-11-20) and Authlib's current Starlette documentation.
  - The documented example has `/logout` call `logout_redirect(request, post_logout_redirect_uri=str(request.url_for('logged_out')), id_token_hint=…)`, and a separate `/logged-out` route call `validate_logout_response(request)`.
  - Given a post-logout redirect URI, `logout_redirect` generates a `state` and stores it in `request.session` under `_state_oidc_<state>`.
  - The Starlette client imports `httpx2`, so provider failures arrive as httpx2 errors that SP2's handlers turn into 502/504.

- **E7-05** Authlib's Starlette client and `joserfc`. This entry is the SP7 plan's, checked on 2026-11-27 with Authlib 1.9.10 and joserfc 1.8.0, and is carried here because D7-01 cites it.
  - **Probe:** `uv add authlib itsdangerous` resolved `authlib==1.9.10`, with `joserfc==1.8.0` and `cryptography==50.0.2` through it, while `1.10.0b1` was on PyPI: uv's default resolution leaves the pre-release out.
  - **Source,** `base_client/async_openid.py`: `parse_id_token` imports `joserfc.jwt`, `KeySet` and `JWSRegistry`, decodes with them and validates `CodeIDToken`, whose `validate_nonce` raises `joserfc.errors.InvalidClaimError("nonce")`. Every `joserfc` error derives from `JoseError`, which declares `error: str`; `OAuthError` has `error = "oauth_error"` and subclasses set their own.
  - **Source,** `authlib/jose/__init__.py`: `deprecate("authlib.jose module is deprecated, please use joserfc instead.", version="2.0.0")`.

## 10. Left to the builder

- **Signing keys:** the JOSE library used to sign the fixture's ID tokens. It must be among the application's runtime dependencies, such as `joserfc` (D7-01), so the fixture runs inside the application image.
- **The generated client's hook:** the exact mechanism `src/auth/csrf.ts` uses to attach the header, using the selected Hey API Fetch client's documented interceptor or configuration API.
- **Full-page navigation:** how `beforeLoad` performs it, using either the router's documented external-redirect mechanism or `window.location`.
- **Holding a request:** the delay technique for the outstanding-request test. Playwright route interception is suggested.
