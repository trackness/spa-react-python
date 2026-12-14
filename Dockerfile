# syntax=docker/dockerfile:1
FROM ghcr.io/pnpm/pnpm:12.25.1@sha256:8a5af8c53326884c96ba3a339db7df8e8f80da63e2fb5518100924b73129a9ff AS frontend
WORKDIR /frontend
COPY --link frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
# Also installs the Node.js that devEngines.runtime declares.
RUN --mount=type=cache,id=pnpm,target=/var/cache/pnpm pnpm install --store-dir /var/cache/pnpm --frozen-lockfile
COPY --link frontend/ ./
# Vite lists only the packages in JavaScript chunks; these three reach the build through CSS.
RUN pnpm run build && cat \
    node_modules/@fontsource-variable/geist/LICENSE \
    node_modules/tailwindcss/LICENSE \
    node_modules/tw-animate-css/LICENSE >> dist/.vite/license.md

FROM ghcr.io/astral-sh/uv:0.13.15-python3.15-trixie-slim@sha256:13f26d88c3acd9b155db42e52d4d6e5620d94f5f6617dee5461dfdf550fb4df6 AS backend-build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    uv sync --frozen --no-install-project --no-editable
COPY --link backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

FROM python:3.15-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
RUN groupadd --gid 10001 app \
    && useradd --no-log-init --uid 10001 --gid 10001 --no-create-home app \
    && install -d -o 10001 -g 10001 /data
COPY --link --from=backend-build /app/.venv /app/.venv
COPY --link backend/pyproject.toml backend/log_config.json /app/
COPY --link backend/migrations /app/migrations
COPY --link --from=frontend /frontend/dist /app/static
COPY --link THIRD-PARTY-NOTICES /app/
ENV PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/app.db STATIC_DIR=/app/static UVICORN_TIMEOUT_GRACEFUL_SHUTDOWN=10
WORKDIR /app
USER 10001:10001
EXPOSE 8000
VOLUME /data
HEALTHCHECK --start-period=60s CMD ["python", "-m", "app.healthcheck"]
# Every worker would start its own scheduler, so WEB_CONCURRENCY must not add any.
# PID 1 ignores a stop signal it has no handler for, and Uvicorn installs its own only after importing the application. So the shell stays PID 1,
# passes the first signal on, and waits again for the exit status. Its own stderr would put a bare "Terminated" among the JSON log lines.
CMD ["sh", "-c", "(alembic -q upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --workers 1 --reset-contextvars --log-config log_config.json) & \
    exec 2>/dev/null; trap 'trap \"\" TERM INT; kill $!' TERM INT; wait $! || wait $!"]
