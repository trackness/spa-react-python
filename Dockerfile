# syntax=docker/dockerfile:1
# Dependabot's docker ecosystem updates FROM lines only: uv's binaries come from a named stage,
# and the syntax line above follows Docker's stable channel unpinned.
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM node:26-trixie-slim@sha256:0266f6c9d930c7e62881a56f737231ea23fc02b0e96703da0784a09032f71389 AS frontend
WORKDIR /frontend
COPY --link frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
# pnpm's version is declared once, in devEngines.packageManager.
RUN npm install -g --allow-scripts=pnpm "pnpm@$(node -p "require('./package.json').devEngines.packageManager.version")"
# A full install, which also installs the Node.js that devEngines.runtime declares; the build runs on it.
RUN --mount=type=cache,id=pnpm,target=/var/cache/pnpm pnpm install --store-dir /var/cache/pnpm --frozen-lockfile
COPY --link frontend/ ./
# Vite lists only the packages in JavaScript chunks; these three reach the build through CSS.
RUN pnpm run build && cat \
    node_modules/@fontsource-variable/geist/LICENSE \
    node_modules/tailwindcss/LICENSE \
    node_modules/tw-animate-css/LICENSE >> dist/.vite/license.md

FROM python:3.15-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS backend-build
# Without --link, which cannot follow the base image's /bin symlink.
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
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
# Metrics, on port 9464, are for the container's own networks. EXPOSE leaves the port out, because `docker run -P` publishes what it lists.
ENV OTEL_EXPORTER_PROMETHEUS_HOST=0.0.0.0
WORKDIR /app
USER 10001:10001
EXPOSE 8000
VOLUME /data
HEALTHCHECK --start-period=60s CMD ["python", "-m", "app.healthcheck"]
# Every worker would start its own scheduler, so WEB_CONCURRENCY must not add any.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --workers 1 --reset-contextvars --log-config log_config.json"]
