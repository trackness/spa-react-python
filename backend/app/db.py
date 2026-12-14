from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import URL, Connection, Engine, MetaData, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

from app.settings import Settings


class Base(DeclarativeBase):
    # SQLAlchemy's documented "Configuring Constraint Naming Conventions" recipe
    # (MetaData.naming_convention). Named constraints let Alembic's batch mode
    # drop or alter them on SQLite.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def create_engine_for(settings: Settings) -> Engine:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(settings.database_path)))

    # SQLAlchemy's recipe for emitting BEGIN itself, as BEGIN IMMEDIATE: a
    # transaction takes the write lock at its start, so one that reads before it
    # writes waits for another writer instead of failing at once with "database is
    # locked". The write-ahead log lets readers and the writer proceed without
    # blocking each other; the mode persists in the database file. In that mode
    # synchronous=NORMAL is SQLite's recommended setting: commits stay atomic and
    # consistent, but the last ones may roll back after a power loss or system crash.
    @event.listens_for(engine, "connect")
    def configure(dbapi_connection: Any, connection_record: Any) -> None:
        dbapi_connection.isolation_level = None
        # A view or trigger cannot call SQL functions not marked as safe.
        dbapi_connection.execute("PRAGMA trusted_schema=OFF")
        dbapi_connection.execute("PRAGMA journal_mode=WAL")
        dbapi_connection.execute("PRAGMA synchronous=NORMAL")
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def begin_immediate(connection: Connection) -> None:
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def create_read_engine_for(settings: Settings) -> Engine:
    # In the write engine's pool, reads would queue behind waiting writers.
    engine = create_engine(
        URL.create("sqlite", database=str(settings.database_path)),
        connect_args={"autocommit": False},
        # Names the pool apart from the write engine's in telemetry.
        pool_logging_name="read",
    )

    @event.listens_for(engine, "connect")
    def query_only(dbapi_connection: Any, connection_record: Any) -> None:
        dbapi_connection.execute("PRAGMA trusted_schema=OFF")
        dbapi_connection.execute("PRAGMA query_only=1")

    return engine


def get_session(request: Request) -> Iterator[Session]:
    """Yield a request-scoped session that always closes. It begins no transaction: the code that writes owns `with session.begin():`."""
    with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_read_session(request: Request) -> Iterator[Session]:
    """Yield a request-scoped session that cannot write and whose reads neither wait for nor block a writer."""
    with request.app.state.read_session_factory() as session:
        yield session


ReadSessionDep = Annotated[Session, Depends(get_read_session)]
