import sqlite3
import threading
import time

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from app.db import create_engine_for, owned_session
from app.owners.models import Owner, Pet
from app.settings import Settings


def test_engine_creates_a_missing_database_directory(tmp_path):
    settings = Settings(database_path=tmp_path / "fresh" / "data" / "app.db")
    engine = create_engine_for(settings)
    try:
        engine.connect().close()
    finally:
        engine.dispose()
    assert settings.database_path.is_file()


def test_migrations_build_the_owners_schema(app):
    with app.state.engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert {"alembic_version", "owner", "pet"} <= tables


def test_invalid_reference_is_rejected(app):
    with (
        pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"),
        owned_session(app.state.session_factory) as session,
    ):
        session.add(Pet(owner_id=999, kind="dog", name="Rex"))


def test_a_transaction_that_reads_before_writing_waits_for_another_writer(
    app, settings
):
    other = sqlite3.connect(
        settings.database_path, isolation_level=None, check_same_thread=False
    )
    other.execute("BEGIN IMMEDIATE")
    release = threading.Timer(0.2, other.commit)
    release.start()
    try:
        with app.state.session_factory() as session:
            session.scalars(select(Owner)).all()
            session.add(Owner(name="Ada"))
            session.commit()
    finally:
        release.join()
        other.close()
    with owned_session(app.state.session_factory) as session:
        assert session.scalars(select(Owner.name)).all() == ["Ada"]


def test_a_read_session_does_not_wait_for_a_writer(client, settings):
    other = sqlite3.connect(settings.database_path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        started = time.monotonic()
        assert client.get("/api/owners").json() == []
        assert time.monotonic() - started < 1
    finally:
        other.close()


def test_a_read_session_refuses_writes(app):
    with (
        pytest.raises(OperationalError, match="readonly database"),
        app.state.read_session_factory() as session,
    ):
        session.add(Owner(name="Ada"))
        session.commit()


def test_an_open_read_session_does_not_block_a_writer(app):
    with app.state.read_session_factory() as reader:
        assert reader.scalars(select(Owner)).all() == []
        started = time.monotonic()
        with owned_session(app.state.session_factory) as writer:
            writer.add(Owner(name="Ada"))
        assert time.monotonic() - started < 1
        assert reader.scalars(select(Owner)).all() == []
