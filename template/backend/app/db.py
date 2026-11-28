from contextlib import AbstractContextManager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.settings import Settings


class Base(DeclarativeBase):
    pass


def create_engine_for(settings: Settings) -> Engine:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{settings.database_path}", connect_args={"autocommit": False}
    )

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(dbapi_connection: Any, connection_record: Any) -> None:
        # The driver ignores this pragma inside its implicit transaction, so switch
        # autocommit on around it.
        autocommit = dbapi_connection.autocommit
        dbapi_connection.autocommit = True
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
        dbapi_connection.autocommit = autocommit

    return engine


def owned_session(factory: sessionmaker[Session]) -> AbstractContextManager[Session]:
    """Open a session in a transaction: commit on success, roll back on error, always close."""
    return factory.begin()
