from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from app import health
from app.db import create_engine_for
from app.logging import configure_logging
from app.owners import routes as owners_routes
from app.problems import add_problem_details, error_responses
from app.project import PROJECT_NAME
from app.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = create_engine_for(settings)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    app = FastAPI(
        title=PROJECT_NAME,
        generate_unique_id_function=lambda route: route.name,
        responses=error_responses(500),
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    add_problem_details(app)
    app.include_router(health.router)
    app.include_router(owners_routes.router)
    return app
