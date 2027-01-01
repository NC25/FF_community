# FF_community
I wanted to create a community where players can easily ask fantasy questions among each other, instead of having to rely on 'experts' or numerical leaderboards. Context and human interaction matters!

- Design: [DESIGN.md](DESIGN.md)
- Build plan: [PLAN.md](PLAN.md)

## Project layout

| Folder | What's in it |
|---|---|
| `backend/` | Python + FastAPI API, talks to PostgreSQL |
| `frontend/` | React + TypeScript website (Vite) |
| `.github/workflows/` | Tests that run automatically on GitHub |

## Setup (first time)

You need **Python 3.12+**, **Node 20+** and **PostgreSQL 17**.

### 1. Start PostgreSQL

Pick one:
- **Postgres.app** (Mac): install from https://postgresapp.com, open it and click **Initialize**. Add its tools to your terminal: `sudo mkdir -p /etc/paths.d && echo /Applications/Postgres.app/Contents/Versions/latest/bin | sudo tee /etc/paths.d/postgresapp`, then open a new terminal. After restarting your Mac, open Postgres.app again to start the database (or turn on "Start at login" in its settings).
- **Homebrew**: `brew install postgresql@17 && brew services start postgresql@17`
- **Docker**: `docker compose up -d` (creates the user and database for you; skip step 2)

### 2. Create the database (Postgres.app or Homebrew only)

```bash
psql postgres -c "CREATE ROLE ffcommunity LOGIN PASSWORD 'ffcommunity';"
createdb -O ffcommunity ffcommunity
```

This login is for your laptop only. Real passwords never go in this repo.

### 3. Backend

```bash
cd backend
cp .env.example .env
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Check http://localhost:8000/health shows `{"status":"ok"}` and http://localhost:8000/health/db shows `{"status":"ok"}`.
API docs: http://localhost:8000/docs

### 4. Frontend (in a second terminal)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173. It should say **API OK**.

## Running the tests

```bash
cd backend && .venv/bin/pytest          # all backend tests (needs Postgres running)
cd backend && .venv/bin/pytest -m "not db"   # only tests that don't need Postgres
cd frontend && npm test
```

Tests also run on GitHub for every push (see the **Actions** tab).
