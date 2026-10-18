"""Explicit SQLite migration entry; importing application modules never migrates."""

from pathlib import Path

from alembic import context
from sqlalchemy.engine import Connection

from extraction_workbench.storage import journal_engine


def migrate(connection: Connection) -> None:
    if connection.dialect.name != "sqlite":
        raise RuntimeError("This baseline supports SQLite only")
    if connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() != 1:
        raise RuntimeError("Migration requires foreign_keys enabled on its connection")
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline migration is unsupported; use an explicit SQLite connection")

supplied = context.config.attributes.get("connection")
if supplied is not None:
    migrate(supplied)
else:
    database = context.get_x_argument(as_dictionary=True).get("database")
    if not database:
        raise RuntimeError("Explicit -x database=/absolute/path is required; no default database")
    engine = journal_engine(Path(database))
    try:
        with engine.begin() as connected:
            migrate(connected)
    finally:
        engine.dispose()
