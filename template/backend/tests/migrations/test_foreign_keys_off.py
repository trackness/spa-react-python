from pathlib import Path

import pytest
from alembic import command
from alembic.util import CommandError
from sqlalchemy.exc import IntegrityError

CHAINS = Path(__file__).parent
TABLES = ["alembic_version", "child", "parent"]


def use_chain(config, chain):
    config.set_main_option("path_separator", "newline")
    config.set_main_option("version_locations", f"{CHAINS / 'base'}\n{CHAINS / chain}")
    return config


def database(config):
    connection = config.attributes["connection"]
    try:
        return {
            "version": connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar(),
            "tables": sorted(
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            ),
            "parent_columns": [
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_info(parent)")
            ],
            "parents": connection.exec_driver_sql(
                "SELECT count(*) FROM parent"
            ).scalar(),
            "foreign_keys": connection.exec_driver_sql("PRAGMA foreign_keys").scalar(),
        }
    finally:
        connection.rollback()


def test_declared_recreate_commits_with_enforcement_restored(alembic_config):
    config = use_chain(alembic_config, "clean")
    command.upgrade(config, "head")
    assert database(config) == {
        "version": "b2",
        "tables": TABLES,
        "parent_columns": ["id", "name", "note"],
        "parents": 1,
        "foreign_keys": 1,
    }


def test_declared_recreate_runs_in_the_downgrade_direction(alembic_config):
    config = use_chain(alembic_config, "clean")
    command.upgrade(config, "head")
    command.downgrade(config, "-1")
    assert database(config) == {
        "version": "a1",
        "tables": TABLES,
        "parent_columns": ["id", "name"],
        "parents": 1,
        "foreign_keys": 1,
    }


def test_violation_rolls_back_and_fails(alembic_config):
    config = use_chain(alembic_config, "orphan")
    command.upgrade(config, "a1")
    with pytest.raises(CommandError, match="foreign_key_check"):
        command.upgrade(config, "head")
    assert database(config) == {
        "version": "a1",
        "tables": TABLES,
        "parent_columns": ["id", "name"],
        "parents": 1,
        "foreign_keys": 1,
    }


def test_undeclared_recreate_is_stopped_by_enforcement(alembic_config):
    config = use_chain(alembic_config, "undeclared")
    command.upgrade(config, "a1")
    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        command.upgrade(config, "head")
    assert database(config)["version"] == "a1"


def test_shared_connection_inside_a_transaction_is_refused(alembic_config):
    config = use_chain(alembic_config, "clean")
    connection = config.attributes["connection"]
    connection.begin()
    connection.exec_driver_sql("CREATE TABLE caller (id INTEGER)")
    with pytest.raises(CommandError, match="must not be inside a transaction"):
        command.upgrade(config, "head")
    assert connection.in_transaction()
    tables = connection.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    )
    assert [row[0] for row in tables] == ["caller"]
    connection.rollback()


def test_offline_mode_is_refused(alembic_config):
    with pytest.raises(CommandError, match=r"offline \(--sql\) mode is not supported"):
        command.upgrade(alembic_config, "head", sql=True)


def test_commands_without_steps_leave_the_shared_connection_outside_a_transaction(
    alembic_config,
):
    config = use_chain(alembic_config, "clean")
    connection = config.attributes["connection"]
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    command.current(config)
    assert not connection.in_transaction()
    command.downgrade(config, "-1")
    assert database(config)["version"] == "a1"


def test_a_failing_command_leaves_the_shared_connection_outside_a_transaction(
    alembic_config,
):
    config = use_chain(alembic_config, "clean")
    connection = config.attributes["connection"]
    with pytest.raises(CommandError, match="nonexistent"):
        command.upgrade(config, "nonexistent")
    assert not connection.in_transaction()
    command.upgrade(config, "head")
    assert database(config)["version"] == "b2"


def test_ensure_version_creates_the_version_table(alembic_config):
    connection = alembic_config.attributes["connection"]
    command.ensure_version(alembic_config)
    # Closing the connection would roll back anything left uncommitted.
    connection.rollback()
    tables = connection.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    )
    assert [row[0] for row in tables] == ["alembic_version"]
