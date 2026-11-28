from fastapi import FastAPI

from app import health
from app.project import PROJECT_NAME
from app.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title=PROJECT_NAME)
    app.state.settings = settings or get_settings()
    app.include_router(health.router)
    return app
