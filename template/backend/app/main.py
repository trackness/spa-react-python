from fastapi import FastAPI

from app import health
from app.logging import configure_logging
from app.project import PROJECT_NAME
from app.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(title=PROJECT_NAME)
    app.state.settings = settings
    app.include_router(health.router)
    return app
