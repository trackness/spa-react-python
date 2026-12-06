# Dependabot's docker ecosystem updates FROM lines only, so uv's binaries come from a named stage.
FROM ghcr.io/astral-sh/uv:0.13.13 AS uv

FROM node:26-trixie-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
# pnpm's version is declared once, in devEngines.packageManager.
RUN npm install -g --allow-scripts=pnpm pnpm@$(node -p "require('./package.json').devEngines.packageManager.version")
# A full install, which also installs the Node.js that devEngines.runtime declares; the build runs on it.
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm run build && cat node_modules/@fontsource-variable/geist/LICENSE >> dist/.vite/license.md

FROM python:3.15-slim-trixie AS backend-build
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
COPY backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

FROM python:3.15-slim-trixie
RUN groupadd --gid 10001 app
RUN useradd --no-log-init --uid 10001 --gid 10001 --no-create-home app
RUN install -d -o 10001 -g 10001 /data
COPY --from=backend-build /app/.venv /app/.venv
COPY backend/pyproject.toml /app/
COPY backend/migrations /app/migrations
COPY --from=frontend /frontend/dist /app/static
COPY THIRD-PARTY-NOTICES /app/
ENV PATH=/app/.venv/bin:$PATH DATABASE_PATH=/data/app.db HOST=0.0.0.0 STATIC_DIR=/app/static
WORKDIR /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --start-period=60s CMD ["python", "-m", "app.healthcheck"]
CMD ["python", "-m", "app.serve"]
