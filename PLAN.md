# FF_community — Implementation Plan

> Built from `DESIGN.md` (the source of truth). Build **one phase at a time**: finish it, run it, check the "Done when" list, then move on. If a decision changes while building, update `DESIGN.md` first.

## Overview

| Phase | What we build | Milestone |
|---|---|---|
| 0 | Decisions + project setup | M1 |
| 1 | Database and data model | |
| 2 | Core API: questions, answers, votes, feed | |
| 3 | Frontend: the main screens | M2 (ask + answer working locally) |
| 4 | Profiles, leagues and attaching context to posts | |
| 5 | Sleeper sync | |
| 6 | Screenshot roster updates | |
| 7 | Real logins + deploy to AWS | M3 (deployed) |
| 8 | Beta with real users | M4 (first 10 users) |

Phases 5 and 6 are independent; either can go first.

---

## Phase 0 — Decisions + setup

**Goal:** decide the tech stack and get an empty project that runs.

**Stack** _(approved 2026-12-31; see DESIGN.md section 7)_:

| Part | Choice | Why |
|---|---|---|
| Frontend | React + TypeScript + Vite | You used it in gridiron-ratings |
| Backend | Python + FastAPI | Same; good for AI and data work later |
| Database | PostgreSQL | Users, posts, votes and leagues are related data, so relational fits |
| Local database | Postgres on your laptop (Postgres.app, Homebrew or Docker) | Same database locally and on AWS |
| DB migrations | SQLAlchemy + Alembic | Change tables safely as the app grows |
| Auth | Fake login locally, Cognito on AWS (Phase 7) | Don't block early phases on auth |
| Tests | pytest (backend), Vitest (frontend), Playwright (end-to-end) | |

**Tasks**
- [ ] Answer the Open Questions that affect building: app name, web or mobile first, ever make money? (Sleeper's API is non-commercial only)
- [x] Folder layout: `backend/`, `frontend/`; `DESIGN.md` and `PLAN.md` stay at the root
- [x] `.gitignore`, `.env.example` in `backend/` and `frontend/` (never commit `.env`)
- [x] `docker-compose.yml` with Postgres (optional, for Docker users)
- [x] Postgres running on your laptop (Postgres.app, PostgreSQL 17)
- [x] Backend API with `/health` and `/health/db` endpoints and tests
- [x] Frontend page that calls `/health` and shows "API OK" or an error
- [ ] Create an AWS account (if needed) and **set a budget alert** before anything else

- [x] GitHub Actions: run the tests automatically on every push (`.github/workflows/ci.yml`; runs once pushed)

**How we test Phase 0**

Phase 0 has almost no logic, so testing means: **everything starts, the pieces talk to each other, and the test tools work** so later phases can add tests easily.

1. **Automated tests**

   | Test | Checks | Tool |
   |---|---|---|
   | Backend health | `GET /health` returns `{"status": "ok"}` | pytest + FastAPI test client |
   | Database connection | The backend can connect to Postgres and run a query | pytest against Docker Postgres |
   | Frontend render | The page shows "API OK" when the API answers, and a clear error when it doesn't | Vitest with a fake API response |

2. **Manual check** (about 5 minutes)
   1. `docker compose up -d` starts Postgres.
   2. Start the backend → http://localhost:8000/health shows `{"status": "ok"}`.
   3. Start the frontend → http://localhost:5173 says **"API OK"**.
   4. Stop the backend and reload → the page shows an error message, not a crash or a blank page.

3. **Fresh clone test** (most important): clone the repo into a new folder, follow **only** the README, and get the app running. Any missing step gets added to the README.

4. **Safety checks**
   - `git status` never shows `.env`.
   - `.env.example` lists every setting the app needs, with no real values.
   - The AWS budget alert exists (check in the AWS console).

5. **GitHub Actions** _(if set up)_: the tests pass on GitHub after a push.

**Done when:** all automated tests pass, the manual check works, the fresh clone runs from the README alone, `.env` is not in git, and the budget alert is set.

---

## Phase 1 — Database and data model

**Goal:** every table from DESIGN.md section 6 exists, with sample data.

**Tasks**
- [x] Tables: User, Question, Answer, Comment, Vote, Player, League, Roster, RosterPlayer, Transaction, LinkedAccount, ScreenshotImport, QuestionPlayer, DataImport
- [x] Question stores a **snapshot** of the league context (roster at the time of posting)
- [x] First Alembic migration
- [x] Load NFL players from Sleeper's player list (`GET /players/nfl`, once a day at most) into Player
- [x] Seed script: fake users, leagues, questions and answers for local testing

**Done when:** one command rebuilds the database with seed data; tests check that the tables and relationships work (e.g. deleting a user doesn't break their answers).

---

## Phase 2 — Core API

**Goal:** the core loop works through the API: ask → answer → vote → pick best answer.

**Endpoints** _(built; try them at http://localhost:8000/docs)_
- `POST /questions`, `GET /questions/{id}`, `GET /feed?filter=recent|unanswered`
- `POST /questions/{id}/answers`, `POST /answers/{id}/comments`
- `POST /votes` (questions or answers, +1/−1, one per user)
- `POST /questions/{id}/best-answer` (only the asker)
- `GET /players/search?q=` (for tagging players in a post)

**Tasks**
- [x] Input validation (title/body length, valid player ids)
- [x] Reputation points: +10 answer upvote, +5 question upvote, −2 downvote, +15 best answer (`app/reputation.py`)
- [x] Rate limits on posting and voting (per user per hour: 10 questions, 30 answers, 60 comments, 200 votes)
- [x] Tests for each endpoint, plus the edge cases: double voting, voting on your own post, non-asker picking best answer, deleted user

- [x] Dev login: the `X-Dev-User` header picks a user (replaced by Cognito in Phase 7)
- [x] Votes stay correct when many people vote at once (row lock; tested with 10 simultaneous votes)

**Done when:** all tests pass and the whole loop works using the API docs page (`/docs`).

---

## Phase 3 — Frontend: main screens

**Goal:** a person can use the core loop in the browser. **Mobile first.**

**Screens:** home feed, question page, ask-a-question form, profile (basic), fake login

**Tasks**
- [x] Feed with Recent / Unanswered tabs, "Load more" pages
- [x] Question page with answers, votes, comments, league context, "best answer" button for the asker
- [x] Ask form with player search/tagging and tags
- [x] Loading and error states ("Try again" when the server is down)
- [x] End-to-end test (Playwright, phone-sized): log in → ask → second user answers → asker upvotes and picks best; also runs on GitHub

**Done when:** two fake users can complete the core loop on a phone-sized screen. **Milestone M2.**

---

## Phase 4 — Profiles, leagues and context

**Goal:** the main idea from DESIGN.md section 1: **set up your leagues once, attach context in one click.**

**Tasks**
- [ ] Profile page: add leagues manually (name, platform, scoring, roster slots, record)
- [ ] Add and edit a roster (search players)
- [ ] Ask form: "Attach league" picker → snapshot saved with the question
- [ ] Question page shows the attached context neatly (scoring, roster, record)
- [ ] Tests: snapshot doesn't change when the roster changes later

**Done when:** a user with 2 leagues can post a start/sit question with full context in under 30 seconds.

---

## Phase 5 — Sleeper sync

**Goal:** Sleeper users link their username and their leagues/rosters stay up to date automatically. (DESIGN.md "Sleeper integration".)

**Tasks**
- [ ] Link Sleeper username → list their leagues for this season → user picks which to import
- [ ] Import league settings and rosters
- [ ] Sync job: re-check each linked **league** (not each user) every few minutes; "Sync" button; sync on app open
- [ ] Save new moves as Transactions (`source = sleeper`)
- [ ] Stay well under Sleeper's 1000 calls/minute; handle Sleeper being down (show "last synced at")
- [ ] Decide: verify account ownership in v1? (Open Question)
- [ ] Tests with **saved sample Sleeper responses** (no live calls in tests)

**Done when:** a move made in the Sleeper app shows up in FF_community within a few minutes, without the user doing anything.

---

## Phase 6 — Screenshot roster updates

**Goal:** upload a screenshot of a move → AI reads it → user confirms → roster updates. (DESIGN.md "Screenshot roster updates".)

**Tasks**
- [ ] Upload screenshot (size/type limits)
- [ ] Send it to Claude (vision) and get back structured data: adds, drops, move type
- [ ] Match names to Player (team and position break ties)
- [ ] Confirm screen: user approves or fixes before saving
- [ ] Save Transaction (`source = screenshot`); delete the image afterwards
- [ ] Skip duplicates (move already applied)
- [ ] Sample-screenshot test set (ESPN, Yahoo, Sleeper) with expected results; measure accuracy
- [ ] Decide the limit per user per day (Open Question: cost)
- [ ] Keep the AI API key in `.env` locally and AWS Secrets Manager in production

**Done when:** at least 9 out of 10 sample screenshots are read correctly, and a wrong read can always be fixed on the confirm screen.

---

## Phase 7 — Real logins + deploy to AWS

**Goal:** the app is live on the internet. **Milestone M3.**

**Tasks**
- [ ] Replace fake login with **Cognito**
- [ ] Choose how to run the backend: App Runner (simplest) or API Gateway + Lambda (cheapest at low traffic)
- [ ] Database: RDS Postgres (smallest size)
- [ ] Website: S3 + CloudFront
- [ ] Sleeper sync job: EventBridge Scheduler → Lambda
- [ ] Screenshot uploads: S3 with auto-delete after 1 day
- [ ] Secrets in Secrets Manager; logs in CloudWatch
- [ ] Infrastructure as code (CDK) so it can be rebuilt; separate **dev** and **prod**
- [ ] Domain name + HTTPS
- [ ] Privacy basics: what data is kept, "delete my account" works

**Done when:** a friend can sign up on their phone and complete the core loop; the monthly AWS cost estimate is known and under budget.

---

## Phase 8 — Beta with real users

**Goal:** first 10 real users (e.g. your fantasy Slack channel). **Milestone M4.**

**Tasks**
- [ ] Invite users; collect feedback (form or short chats)
- [ ] Track metrics from DESIGN.md section 12: questions per week, % answered, time to first answer, returning users
- [ ] Moderation basics: report button, delete/hide posts
- [ ] Fix the top problems found

**Done when:** most questions get a useful answer, and users come back the next week.

---

## Later (after the beta)

- "Most relevant" feed: recommend posts with the same players, league format or record (DESIGN.md section 2)
- Polls, notifications, badges
- ESPN / Yahoo import
- Activity posts from Sleeper moves ("X just picked up Y, good move?")

## How to work with Claude on each phase

1. "Read DESIGN.md and PLAN.md. We're doing Phase N. Confirm the plan before writing code."
2. Build Phase N only.
3. Run it and check the "Done when" list.
4. Commit, then update DESIGN.md if anything changed.
