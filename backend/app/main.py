import time
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

import httpx2
from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from app import health
from app.db import create_engine_for, create_read_engine_for
from app.frontend import add_frontend
from app.http_client import add_outbound_error_handlers
from app.logging import configure_logging
from app.owners import routes as owners_routes
from app.problems import add_problem_details, error_responses
from app.project import PROJECT_NAME
from app.runtime_config import FrontendTelemetrySettings
from app.runtime_config import router as runtime_config_router
from app.scheduler.lifespan import scheduler_lifespan
from app.scheduler.settings import SchedulerSettings
from app.settings import Settings, get_settings
from app.telemetry import PrometheusSettings, add_telemetry, metrics_server


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Compose feature lifespans: the scheduler enters after the outbound client, so its jobs finish before the client closes."""
    async with AsyncExitStack() as stack:
        # Opened before the first entry, so a failed startup records the deadline too.
        try:
            stack.enter_context(metrics_server(app.state.prometheus_settings))
            await stack.enter_async_context(app.state.http_client)
            await stack.enter_async_context(scheduler_lifespan(app))
            yield
        finally:
            app.state.shutdown_deadline = (
                time.monotonic() + app.state.settings.shutdown_cleanup_timeout
            )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else get_settings()
    configure_logging(settings.log_level)
    engine = create_engine_for(settings)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    read_engine = create_read_engine_for(settings)
    read_session_factory = sessionmaker(read_engine, expire_on_commit=False)
    http_client = httpx2.AsyncClient()
    app = FastAPI(
        title=PROJECT_NAME,
        # Under the API's own prefix, which the dev proxy and the SPA's reserved paths already cover.
        openapi_url="/api/openapi.json",
        generate_unique_id_function=lambda route: route.name,
        responses=error_responses(500),
        lifespan=lifespan,
        telemetry={"auto_configure": True},
    )
    app.state.settings = settings
    app.state.scheduler_settings = SchedulerSettings()
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.read_engine = read_engine
    app.state.read_session_factory = read_session_factory
    app.state.http_client = http_client
    app.state.prometheus_settings = PrometheusSettings()
    app.state.frontend_telemetry_settings = FrontendTelemetrySettings()
    add_telemetry(app, [engine, read_engine], http_client)
    add_problem_details(app)
    add_outbound_error_handlers(app)
    app.include_router(health.router)
    app.include_router(runtime_config_router)
    app.include_router(owners_routes.router)
    if settings.static_dir is not None:
        add_frontend(app, settings.static_dir)
    return app
