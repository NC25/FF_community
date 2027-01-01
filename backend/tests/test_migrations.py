"""The migrations build the same tables as app/models.py, and can be undone (PLAN.md Phase 1)."""

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.db import Base
from tests.conftest import alembic_config

pytestmark = pytest.mark.db


def test_models_match_the_migrations(db_engine):
    """If this fails, you changed models.py without a migration: run
    alembic revision --autogenerate -m "describe the change"."""
    with db_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert diff == []


def test_migrations_can_be_undone_and_redone(db_url):
    # A separate, throwaway schema so the main test tables aren't disturbed.
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS migration_check CASCADE; CREATE SCHEMA migration_check"))
    with engine.connect() as conn:
        conn.execute(text("SET search_path TO migration_check"))
        conn.commit()
        cfg = alembic_config(db_url)
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        assert "questions" in inspect(conn).get_table_names()
        command.downgrade(cfg, "base")
        assert inspect(conn).get_table_names() == ["alembic_version"]
        command.upgrade(cfg, "head")
        assert "questions" in inspect(conn).get_table_names()
        conn.commit()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA migration_check CASCADE"))
    engine.dispose()
