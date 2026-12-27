"""Exercise fresh and legacy schemas without touching PostgreSQL data."""

import importlib.util
from pathlib import Path

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.database import Base
from app import models  # noqa: F401


def revisions():
    folder = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    for name in ("0001_initial", "0002_conversations", "0003_group_orders"):
        spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module


@pytest.mark.parametrize("legacy", [False, True])
def test_migrations_handle_fresh_and_legacy_schema(legacy):
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        if legacy:
            # Old revision 0001 effectively did this, including later tables.
            Base.metadata.create_all(connection)
            connection.execute(text("INSERT INTO conversations (user_id, history, awaiting_high_value) VALUES ('kept', '[]', 0)"))
        operations = Operations(MigrationContext.configure(connection))
        for revision in revisions():
            revision.op = operations
            revision.upgrade()
        tables = set(inspect(connection).get_table_names())
        assert set(Base.metadata.tables).issubset(tables)
        if legacy:
            assert connection.scalar(text("SELECT count(*) FROM conversations WHERE user_id = 'kept'")) == 1


def test_existing_incompatible_table_stops_instead_of_skipping():
    from migrations.schema_guard import table_exists_compatible
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE conversations (user_id VARCHAR(36) PRIMARY KEY)"))
        with pytest.raises(RuntimeError, match="missing columns"):
            table_exists_compatible(connection, Base.metadata.tables["conversations"])
