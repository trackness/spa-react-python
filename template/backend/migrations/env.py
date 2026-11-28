from alembic import context
from sqlalchemy import Connection

import app.owners.models  # noqa: F401
from app.db import Base, create_engine_for
from app.logging import configure_logging
from app.settings import get_settings

config = context.config


def run(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=Base.metadata, render_as_batch=True
    )
    with context.begin_transaction():
        context.run_migrations()


# A caller-provided connection (Alembic's connection sharing) is used as is.
shared_connection = config.attributes.get("connection")
if shared_connection is not None:
    run(shared_connection)
else:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine_for(settings)
    try:
        with engine.connect() as connection:
            run(connection)
    finally:
        engine.dispose()
