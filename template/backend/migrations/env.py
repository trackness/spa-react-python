import sqlite3
from functools import partial

from alembic import context
from alembic.runtime.migration import MigrationContext, RevisionStep
from alembic.util import CommandError
from sqlalchemy import Connection

import app.owners.models  # noqa: F401
from app.db import Base, create_engine_for
from app.logging import configure_logging
from app.settings import get_settings

config = context.config


def needs_foreign_keys_off(migration_context: MigrationContext) -> bool:
    """Whether a revision about to run, in either direction, declares `foreign_keys_off = True`."""
    # Only upgrade, downgrade and stamp pass destination_rev; their work function is
    # pure and returns exactly the steps about to run.
    if "destination_rev" not in migration_context.opts:
        return False
    steps = migration_context.opts["fn"](
        migration_context.get_current_heads(), migration_context
    )
    return any(
        isinstance(step, RevisionStep)
        and getattr(step.revision.module, "foreign_keys_off", False)
        for step in steps
    )


def set_foreign_keys(connection: Connection, enabled: bool) -> int:
    """Switch SQLite foreign-key enforcement outside any transaction and return what it reads."""
    # SQLAlchemy's foreign-key recipe: the driver ignores the pragma inside its
    # implicit transaction, so switch autocommit on around it.
    dbapi = connection.connection.driver_connection
    assert isinstance(dbapi, sqlite3.Connection)
    autocommit = dbapi.autocommit
    dbapi.autocommit = True
    try:
        dbapi.execute(
            "PRAGMA foreign_keys=ON" if enabled else "PRAGMA foreign_keys=OFF"
        )
        return dbapi.execute("PRAGMA foreign_keys").fetchone()[0]
    finally:
        dbapi.autocommit = autocommit


def migrate(connection: Connection) -> None:
    configure = partial(
        context.configure,
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
    )
    configure()
    off = needs_foreign_keys_off(context.get_context())
    # Reading the current heads began a transaction; enforcement only changes outside one.
    connection.rollback()
    if not off:
        with context.begin_transaction():
            context.run_migrations()
        return

    # SQLite's procedure for other schema changes: enforcement off, one transaction,
    # foreign_key_check before committing, enforcement back on in every outcome.
    configure(transactional_ddl=True)
    try:
        if set_foreign_keys(connection, False) != 0:
            raise CommandError(
                "foreign key enforcement could not be disabled for the migration"
            )
        with context.begin_transaction():
            context.run_migrations()
            rows = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if rows:
                raise CommandError(
                    f"PRAGMA foreign_key_check reported violations; the migration was rolled back: {rows}"
                )
    finally:
        if set_foreign_keys(connection, True) != 1:
            raise CommandError(
                "foreign key enforcement was not restored after the migration"
            )


def run(connection: Connection) -> None:
    """Migrate, then leave the connection outside a transaction in every outcome."""
    # Alembic reads the heads, and may create the version table, in a transaction
    # that only a migration step ends; end it here when no step did.
    try:
        migrate(connection)
    except BaseException:
        connection.rollback()
        raise
    connection.commit()


if context.is_offline_mode():
    raise CommandError(
        "offline (--sql) mode is not supported: the SQLite foreign-key procedure "
        "reads and sets PRAGMAs on a live connection, which a SQL script cannot do"
    )

# A caller-provided connection (Alembic's connection sharing) is used as is.
shared_connection = config.attributes.get("connection")
if shared_connection is not None:
    if shared_connection.in_transaction():
        raise CommandError(
            "config.attributes['connection'] must not be inside a transaction: SQLite's "
            "PRAGMA foreign_keys cannot change inside one, and env.py rolls back the "
            "transaction it opens to read the current heads"
        )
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
