"""Rebuild a LOCAL database from scratch: create it if missing, recreate every table with the
migrations, and add the sample data. Used by the end-to-end tests; handy for a clean dev database.

    DATABASE_URL=postgresql+psycopg://ffcommunity:ffcommunity@localhost:5432/ffcommunity_e2e \\
        python -m app.reset_db
"""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from . import seed
from .config import get_settings

BACKEND = Path(__file__).resolve().parent.parent


def main():
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    url = make_url(get_settings().database_url)
    if url.host not in seed.LOCAL_HOSTS:
        raise SystemExit(f"Refusing to reset a database on {url.host!r}: local databases only.")

    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}).scalar():
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%"))
    command.upgrade(cfg, "head")
    with Session(engine) as db:
        seed.seed(db)
    engine.dispose()


if __name__ == "__main__":
    main()
