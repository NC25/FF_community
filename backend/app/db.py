"""Database connection (PostgreSQL through SQLAlchemy)."""

from sqlalchemy import create_engine, text

from .config import get_settings

# pool_pre_ping checks a connection still works before using it (e.g. after a database restart).
engine = create_engine(get_settings().database_url, pool_pre_ping=True)


def ping() -> bool:
    """True if the database answers a trivial query. Raises if it can't be reached."""
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar_one() == 1
