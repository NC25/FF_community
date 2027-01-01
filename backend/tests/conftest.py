"""Shared test setup.

Database tests run against a separate database (your DATABASE_URL with "_test" added, e.g.
"ffcommunity_test"), never your development data. It's created if missing, rebuilt with the
Alembic migrations once per test run, and every test's changes are rolled back afterwards.
"""

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    url = make_url(get_settings().database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


def _ensure_database(url: str) -> None:
    u = make_url(url)
    admin = create_engine(u.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": u.database}).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{u.database}"'))
    admin.dispose()


def alembic_config(url: str) -> Config:
    cfg = Config(os.path.join(BACKEND, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND, "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    cfg.attributes["configure_logging"] = False
    return cfg


@pytest.fixture(scope="session")
def db_url() -> str:
    url = test_database_url()
    try:
        _ensure_database(url)
    except Exception as e:
        pytest.fail(f"Can't reach Postgres for tests. Is it running? ({type(e).__name__}: {e})")
    return url


@pytest.fixture(scope="session")
def db_engine(db_url):
    """A test database rebuilt from scratch with the migrations (which also tests the migrations)."""
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(alembic_config(db_url), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine):
    """A session whose changes are all rolled back after the test, even ones it commits."""
    conn = db_engine.connect()
    outer = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        conn.close()
