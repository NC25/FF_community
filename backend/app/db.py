"""Database connection (PostgreSQL through SQLAlchemy)."""

from sqlalchemy import MetaData, create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

# Predictable names for indexes and constraints, so migrations can refer to them.
NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


# pool_pre_ping checks a connection still works before using it (e.g. after a database restart).
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def ping() -> bool:
    """True if the database answers a trivial query. Raises if it can't be reached."""
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar_one() == 1
