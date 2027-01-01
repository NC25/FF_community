"""Database connection (PLAN.md Phase 0). Needs Postgres running: see README."""

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

pytestmark = pytest.mark.db


def test_database_answers_a_query():
    try:
        assert db.ping() is True
    except Exception as e:
        pytest.fail(f"Can't reach Postgres. Is it running, and is DATABASE_URL right? ({type(e).__name__})")


def test_db_health_endpoint_is_ok():
    r = TestClient(app).get("/health/db")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
