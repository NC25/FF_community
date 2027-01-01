"""Health checks (PLAN.md Phase 0). These don't need a database."""

from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


def test_health_says_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_db_health_reports_a_down_database_without_crashing(monkeypatch):
    def broken():
        raise ConnectionError("connection refused")

    monkeypatch.setattr(db, "ping", broken)
    r = client.get("/health/db")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "detail": "database unreachable"}  # no connection details leaked


def test_website_is_allowed_to_call_the_api():
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
