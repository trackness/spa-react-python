import pytest
from sqlalchemy.exc import IntegrityError

from app.db import create_engine_for, owned_session
from app.owners.models import Pet
from app.settings import Settings


def test_engine_creates_a_missing_database_directory(tmp_path):
    settings = Settings(database_path=tmp_path / "fresh" / "data" / "app.db")
    engine = create_engine_for(settings)
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            driver_connection = connection.connection.driver_connection
            assert driver_connection is not None
            assert driver_connection.autocommit is False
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
