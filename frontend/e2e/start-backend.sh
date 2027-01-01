#!/usr/bin/env bash
# Starts the API for end-to-end tests on port 8001, with a fresh "ffcommunity_e2e" database
# (never your development data).
set -euo pipefail
cd "$(dirname "$0")/../../backend"
PYTHON="${PYTHON:-.venv/bin/python}"
export DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://ffcommunity:ffcommunity@localhost:5432/ffcommunity_e2e}"
export CORS_ORIGINS="http://localhost:5174"
export AUTH_MODE=dev
"$PYTHON" -m app.reset_db
exec "$PYTHON" -m uvicorn app.main:app --port 8001
