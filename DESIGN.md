# FF_community — Design Doc

> Status: **Draft**. Fill in each section as decisions are made. Items marked _(idea)_ are starting suggestions, not decisions.

## 1. Problem

Fantasy football players who need help with a decision (start/sit, trades, waiver pickups) mostly get it from "experts" or from numerical leaderboards and projections. Those can't account for **context**: league scoring, roster depth, injuries, matchups, or how risky a manager wants to be. For example, when I ask advice on my fantasy football slack channel, is is much more accurate and helpful then looking at trade value calculators or leaderboards.

Moreover, every time you post in forum or channel, you always have to post context of your team, roster, injuries, scoring format. When a user posts, they have to waste all this time providing context. A user should be able to input all their different teams and lagues in a profile, and can simply attach their context for each post.
- **Who has this problem?**
Casual and expert Fantasy Football players.
- **How do they solve it today?** (Reddit threads, Discord servers, group chats, expert rankings)
- **What's wrong with those options?**
- **How will we know it's solved?** (e.g. questions get a useful answer within X minutes)
Customer reviews
Unit and functional tests where we simulate users.

## 2. Solution

A community where fantasy players ask each other questions and answer with context. The human discussion is the product, not a number.

- **Core loop:** ask a question and attach context easily→ others answer → asker picks the most helpful answer → answerers build reputation
- **What makes this better than Reddit or Discord?**
Reddit is just not convenient, you have to browse throguh a large section of posts. We can also have AI and ML recommend other users posts if they are relevent to the user, same players, league format, record, etc. 
- **What are we NOT building?** (out of scope for v1)

## 3. Users & User Stories

| As a… | I want to… | So that… |
|---|---|---|
| Fantasy manager | post a start/sit question with my league settings, quick to post and get answers | answers fit my league |
| Helper | browse unanswered questions | I can help and earn reputation |
| _(add more)_ | | |
There can be reputation points, simialr to reddit karma and stuff

**Reputation points (decided 2026-12-31):** +10 when your answer is upvoted, +5 when your question is upvoted, −2 for a downvote, +15 when your answer is picked as best (none for picking your own).

## 4. Features

### MVP (v1)
- [ ] Sign up / log in
- [] customize your profile with league, record, players, etc. 
You update your profile. For example, if you make a trade, just take a screenshot of the transaction and the app will update your roster for you.
- [ ] Post a question (with optional league context: scoring, roster, players involved)
 - [] Import leageu from sleeper
- [ ] Answer and comment
- [ ] Upvote / mark best answer
- [ ] Feed of recent and unanswered questions, or feed of most relevant questions and answers.

### Later
- [ ] Polls ("Who do I start: A or B?")
- [ ] Notifications
- [ ] Reputation and badges
- [ ] Import leagues from ESPN / Yahoo
- [ ] Activity posts from Sleeper moves ("X just picked up Y, good move?")

### Sleeper integration (how it works)

Sleeper has a free public API (docs: https://docs.sleeper.com). Base URL: `https://api.sleeper.app/v1`.

| We need | Endpoint |
|---|---|
| Look up a user | `GET /user/<username>` |
| Their leagues for a season | `GET /user/<user_id>/leagues/nfl/<season>` |
| League settings (scoring, roster slots) | `GET /league/<league_id>` |
| All rosters in a league | `GET /league/<league_id>/rosters` |
| Moves in a week (trades, waivers, free agents) | `GET /league/<league_id>/transactions/<week>` |
| All NFL players | `GET /players/nfl` (about 15MB; at most once a day, store our own copy) |

Limits to design around:
- **Read-only.** We can read rosters, never make moves on Sleeper.
- **No webhooks or notifications.** Sleeper can't tell us when a user makes a move, so we **poll** (check regularly):
  - Re-sync when the user opens the app, plus a "Sync" button.
  - A scheduled job re-checks linked leagues every few minutes; more often around waivers and on game days.
- **Poll per league, not per user.** One call returns every roster in the league, so 10 users in one league cost 1 call.
- **Rate limit:** stay under 1000 calls per minute or Sleeper may block our server.
- **No login on Sleeper's API**, so we can't confirm an account belongs to the user (see Edge Cases).
- **Free for non-commercial use only.** Commercial use needs a license from Sleeper (see Open Questions).

### Screenshot roster updates (how it works)

For leagues with no free API (ESPN, Yahoo), or any manual update, the user uploads a screenshot of a transaction or roster and AI reads it.

1. The user uploads a screenshot (trade, waiver claim, or roster page).
2. An AI model with vision (e.g. Claude) reads it and returns structured data: players added, players dropped, and the type of move.
3. Each player name is matched to our Player list (team and position help tell apart players with the same name).
4. **The user confirms** before anything is saved: "Add Puka Nacua, drop Jerry Jeudy. Correct?" They can fix mistakes.
5. The roster updates and the move is saved as a Transaction with `source = screenshot`.

- **Sleeper users** get automatic sync; screenshots are the fallback for everyone else.
- The screenshot itself is deleted after it's read (it can contain other managers' names); only the confirmed changes are kept.

## 5. UI

- **Pages / screens:** home feed, question page, ask-a-question form, profile, login
- **Wireframes / sketches:** _(link or paste here)_
- **Key UX questions:**
  - How does someone add league context without it feeling like a long form?
  - Mobile first? (Game-day questions happen on phones.)

## 6. Data Structures

Built in Phase 1 (`backend/app/models.py`). **Database: PostgreSQL** (relational; see section 16, Step 4).

| Table | Key fields |
|---|---|
| User | id, username (unique, ignoring case), email, reputation, created_at, deleted_at. A user's **teams** are their Rosters (one per league). |
| Player | id (Sleeper player id, e.g. "4046"; "KC" for defenses), full_name, position, fantasy_positions, team, injury_status, active |
| League | id, platform (sleeper/espn/yahoo/manual), platform_league_id, season, name, scoring_format (standard/half_ppr/ppr/custom), settings (JSON: roster slots, league size...), last_synced_at |
| Roster | id, league_id, user_id (if one of our users), platform_owner_id, team_name, wins/losses/ties, version |
| RosterPlayer | roster_id, player_id, slot (starter/bench/ir/taxi) |
| Transaction | league_id, source (sleeper/screenshot/manual), platform_transaction_id, type (trade/waiver/free_agent), adds, drops, created_at |
| LinkedAccount | user_id, platform, platform_user_id, platform_username, verified, linked_at |
| ScreenshotImport | id, user_id, league_id, status (pending/confirmed/rejected/failed), parsed result (JSON), created_at |
| Question | id, author_id, title, body, league_id, **context_snapshot** (JSON copy of league, record and roster when posted), tags[], status (open/answered), score, answer_count, created_at, deleted_at |
| QuestionPlayer | question_id, player_id (players tagged in a question) |
| Answer | id, question_id, author_id, body, score, is_best, created_at, deleted_at |
| Comment | id, answer_id, author_id, body, created_at, deleted_at |
| Vote | user_id, target_type (question/answer), target_id, value (+1 / −1) |
| DataImport | name, last_run_at (e.g. Sleeper players: at most once a day) |

Rules the database enforces (so bugs in the app can't break them):
- One vote per user per post; votes are only +1 or −1.
- At most one best answer per question.
- A Sleeper league, and a Sleeper move, is stored once.
- Usernames and emails are unique ignoring case.
- Deleting an account keeps its posts (author shows as "[deleted]").
- A roster edit based on an old version is rejected (optimistic locking, section 16).
- The question's context snapshot doesn't change when the roster changes later.

Not enforced by the database yet (check in the app, Phase 4): a player can't be on two teams in the same league.

## 7. Architecture

Decided 2026-12-31 (PLAN.md Phase 0):

- **Frontend:** React + TypeScript (Vite), mobile first. Tests: Vitest.
- **Backend / API:** Python + FastAPI. Tests: pytest.
- **Database:** PostgreSQL 17: on the laptop for development, Amazon RDS on AWS (see section 16, Step 4 for why SQL).
- **Auth:** fake login while building; Amazon Cognito on AWS (Phase 7).
- **Tests on GitHub:** GitHub Actions runs backend and frontend tests on every push.
- **Diagram:** see section 16, Step 5.

## 8. AWS Resources

| Need | Candidate AWS service | Notes |
|---|---|---|
| Host the website | S3 + CloudFront, or Amplify Hosting | |
| API / backend | API Gateway + Lambda, or ECS / App Runner | Lambda is cheap at low traffic |
| Database | RDS (Postgres) | decided; see section 6 |
| User accounts / login | Cognito | |
| Images / avatars | S3 | |
| Notifications / email | SES, SNS | later |
| Sleeper sync job | EventBridge Scheduler → Lambda | runs every few minutes, fetches rosters/transactions per league, saves changes to the database; the app reads from our database, not Sleeper directly |
| Screenshot uploads | S3 (temporary, auto-delete after 1 day) | lifecycle rule deletes old uploads |
| Reading screenshots | Claude API (vision), or Claude on Amazon Bedrock | Bedrock keeps billing inside AWS |
| Logs & monitoring | CloudWatch | |
| Infrastructure as code | CDK, SAM or Terraform | |

- **Budget:** set an AWS budget alert before deploying anything.
- **Regions / environments:** dev and prod?

## 9. Edge Cases

- Duplicate questions (the same "Bijan or Saquon?" posted 50 times on game day), for this you still allow the user to post, but just remidn them theres a similar post
- Questions about players who are injured or traded after posting
- Questions asked minutes before kickoff (time-sensitive; when does a question "expire"?)
- Spam, trolling, bad-faith or harmful answers → moderation and reporting
- Vote manipulation (alt accounts upvoting themselves)
- Deleted users and their questions/answers
- Very long posts, images, links
- Different league formats (PPR, half-PPR, superflex, dynasty, best ball)
- Traffic spikes on Sunday mornings
- **Sleeper sync:**
  - Someone links a Sleeper username that isn't theirs (no Sleeper login to check). Option: ask them to put a code from our app in their Sleeper display name for a few minutes.
  - The roster changes after a question is posted (save a snapshot with the question).
  - Sleeper is down or rate-limits us (show the last synced roster and when it was synced).
  - A user leaves a league, or the league is deleted or renewed for a new season.
  - Many users in one league (sync the league once, not once per user).
- **Screenshot updates:**
  - AI misreads a name, or a name matches two players (e.g. two "Justin Jefferson"s) → user confirms or picks.
  - Blurry, cropped or unrelated image → "Couldn't read this, try again" message.
  - A screenshot of someone else's team, or an old move already applied → show the change before saving; skip duplicates.
  - Screenshots in other apps' layouts or dark/light mode.
  - The roster in the screenshot doesn't match what we have saved → ask which is right.

## 10. Testing

- **Unit tests:** data validation, vote counting, reputation math
- **Integration tests:** API endpoints with a test database
- **Sleeper sync tests:** use saved sample Sleeper responses (no real API calls in tests): new league, roster change, trade, Sleeper down
- **Screenshot tests:** a small set of real sample screenshots (ESPN, Yahoo, Sleeper; trade, waiver, roster) with the expected result, to measure how often the AI reads them correctly. Unit tests use saved AI responses, so they don't cost money.
- **End-to-end tests:** ask → answer → pick best answer, in a real browser
- **Load test:** Sunday-morning traffic
- **Manual test checklist before each release:**

## 11. Security & Privacy

- Never store passwords yourself (use Cognito or another auth provider)
- Keep secrets out of git (`.env` files, AWS Secrets Manager)
- Rate limiting on posting and voting
- Which user data is collected, and how a user deletes their account

## 12. Metrics

- Questions asked per week
- % of questions answered, and time to first answer
- Returning users

## 13. Milestones

| Milestone | Scope | Target date |
|---|---|---|
| M1 | Design doc done | |
| M2 | Ask + answer working locally | |
| M3 | Deployed on AWS | |
| M4 | First 10 real users | |

## 14. Open Questions

- What's the app called?
- Web only, or a mobile app too?
- How do we get the first users (chicken-and-egg problem)?
- Will FF_community ever make money (ads, subscriptions)? Sleeper's API is free only for non-commercial use; if yes, we need to contact Sleeper about a license.
- Do we require proof that a linked Sleeper account belongs to the user in v1, or accept it and only show public data?
- Screenshot reading costs a little per image (AI API). Free for all users, or limited per day?

## 15. Planning


A Better Workflow for Using Your .md Spec

1. Feed the whole doc for context first: Paste or attach the .md file and tell Claude: "Read this spec and confirm you understand the architecture, tech stack, and constraints. Do not write code yet."
2. Ask for an implementation plan: Have Claude break the .md doc down into 3–6 logical phases (e.g., Phase 1: Database schema & models, Phase 2: Core backend API, Phase 3: Frontend UI).
3. Build and verify one phase at a time: Prompt Claude to implement only Phase 1. Run the code, verify it works, and fix any issues before moving to Phase 2.
4. Keep the .md doc updated: If you change how something works mid-build, update your Markdown file so Claude’s source of truth stays accurate.


## 16. System Design (step by step)

> A learning guide applied to FF_community. Work through the steps in order; each one has **the idea**, **what it means for FF_community**, and **when we need it**. The big lesson: **build for today's scale and know how you'd grow.** Most of the scaling tools below (sharding, many servers, caching) are not needed for the first 1,000 users.

### Step 1 — Requirements

Write down *what* the system does and *how well* it must do it before picking any tools.

- **Functional (features):** sign up, profile with leagues, ask with context, answer, vote, best answer, feed, Sleeper sync, screenshot updates.
- **Non-functional (qualities):**
  - **Availability:** the site should be up on Sunday mornings above all. Goal: 99.9% (about 9 hours of downtime a year).
  - **Latency:** feed and question pages load in under 300 ms.
  - **Consistency:** votes and reputation can be a few seconds behind; a user's own post must show up immediately.
  - **Durability:** never lose questions, answers or accounts (backups).
  - **Cost:** as cheap as possible at low traffic.

### Step 2 — Back-of-the-envelope estimates

Rough math tells you whether you need big-scale tools at all. Example target: **100,000 users**.

| Number | Estimate |
|---|---|
| Daily active users (20%) | 20,000 |
| Questions per day (0.5 per active user) | 10,000 |
| Page views per day (50 per active user) | 1,000,000 → **about 12 per second** on average |
| Sunday-morning peak (10× average) | **about 120 requests per second** |
| Storage per question (text + league snapshot) | about 2 KB → 20 MB a day → **about 7 GB a year** |
| Screenshots | deleted after reading, so almost no storage |

**Conclusion:** one well-sized PostgreSQL database and 2 app servers handle this comfortably. The app **reads far more than it writes** (about 100 reads per write), which matters for Steps 10–11.

### Step 3 — API design

Define how the frontend talks to the backend (draft in PLAN.md Phase 2). Rules of thumb:
- REST endpoints with clear names (`GET /questions/{id}`, `POST /votes`).
- **Pagination** on every list (`GET /feed?cursor=...&limit=20`); never return "everything".
- **Idempotency** for actions that might be retried: voting twice by accident still counts once.

### Step 4 — Data model and SQL vs NoSQL

| | SQL (PostgreSQL, RDS) | NoSQL (DynamoDB) |
|---|---|---|
| Shape | Tables with relationships (joins) | Items looked up by a key |
| Good at | Related data, flexible queries, transactions | Huge scale, simple predictable lookups |
| Weak at | Scaling writes past one big server | Queries you didn't plan for; joins |
| Schema | Fixed columns, changed with migrations | Flexible per item |

**FF_community choice: SQL (PostgreSQL).** Users, questions, answers, votes, leagues and rosters are all connected, and we need queries like "unanswered questions about players on my roster in PPR leagues". A vote and the reputation change must happen together (a **transaction**).

Postgres also has a `JSONB` column type for flexible data (league settings, screenshot results), so we get some NoSQL flexibility for free.

**When NoSQL would make sense later:** a very high-volume, simple-lookup table, e.g. a notifications inbox or view counts.

### Step 5 — High-level architecture

```
                 ┌──────────────┐
  User's phone → │  Route 53    │  DNS: ffcommunity.com → CloudFront / load balancer
                 └──────┬───────┘
          ┌─────────────┴──────────────┐
          ▼                            ▼
   ┌─────────────┐              ┌──────────────┐
   │ CloudFront  │  (CDN)       │ Load balancer│
   │  + S3       │  website     └──────┬───────┘
   │  files      │                     ▼
   └─────────────┘        ┌────────────────────────┐
                          │ App servers (FastAPI)  │ ← 2+ copies
                          └───┬────────┬───────┬───┘
                              ▼        ▼       ▼
                     ┌─────────┐ ┌────────┐ ┌──────────┐
                     │Postgres │ │ Redis  │ │ SQS queue│
                     │(RDS)    │ │(cache) │ └────┬─────┘
                     │primary  │ └────────┘      ▼
                     │+ standby│           ┌──────────────┐
                     │+ replica│           │ Workers      │ Sleeper sync,
                     └─────────┘           │ (Lambda)     │ screenshot reading
                                           └──────┬───────┘
                                    S3 (screenshots, avatars) · Claude API · Sleeper API
```

v1 starts with a subset of this (see Step 17).

### Step 6 — DNS (how a user finds the site)

**DNS** turns a name (`ffcommunity.com`) into an address a computer can reach, like a phone book.

1. The user types the address; their device asks a DNS resolver.
2. The resolver asks **Route 53** (AWS's DNS service), which answers with the CloudFront or load balancer address.
3. The answer is cached for the **TTL** (time to live, e.g. 5 minutes), so later visits skip this step.

**For FF_community:**
- Buy the domain (Route 53 or any registrar) and create a **hosted zone** in Route 53.
- Records:
  - `ffcommunity.com` → CloudFront (website)
  - `api.ffcommunity.com` → load balancer (backend)
- **HTTPS certificates** from AWS Certificate Manager (free).
- Route 53 **health checks** can send traffic elsewhere if a region goes down (Step 12, later).

### Step 7 — CDN (CloudFront)

A **CDN** keeps copies of files in data centers around the world, so a user in Texas downloads from Texas, not from Virginia.

**For FF_community:** the React website (HTML, JS, CSS), player headshots and avatars are served by **CloudFront**. Only API requests reach our servers. This cuts load and makes pages fast on phones.

### Step 8 — S3 for images (screenshots, avatars)

**S3** is AWS's file storage: unlimited space, very durable (designed not to lose files), cheap. Never store images in the database.

**Upload flow with a presigned URL** (the standard pattern):
1. The app asks our API: "I want to upload a screenshot."
2. The API checks the user is logged in and returns a **presigned URL**: a temporary link (valid ~5 minutes) that allows uploading one file to one S3 location.
3. The phone uploads **directly to S3**. The image never passes through our servers, so they stay fast.
4. S3 triggers a message → a worker reads the screenshot (Step 13).

**For FF_community:**
- Bucket `screenshots/` (private, **lifecycle rule** auto-deletes after 1 day).
- Bucket `avatars/` (served through CloudFront).
- Limits on file size and type (images only).

### Step 9 — Load balancing and horizontal scaling

- **Vertical scaling:** a bigger server. Simple, but has a limit, and one server is a **single point of failure**.
- **Horizontal scaling:** more copies of the same server. A **load balancer** spreads requests across them and stops sending traffic to a copy that fails its **health check** (`/health`, from Phase 0).

To scale horizontally, app servers must be **stateless**: no user data kept in a server's memory. Logins use tokens (Cognito JWTs) and data lives in Postgres, Redis and S3, so any copy can serve any request.

**For FF_community:**
- An AWS **Application Load Balancer** (or App Runner, which includes one) with **at least 2 app servers in different availability zones** (separate data centers).
- **Auto scaling:** add servers when CPU is high (Sunday morning), remove them after.
- Load-balancing methods: round robin (take turns) or least connections. The default is fine.

### Step 10 — Caching

A **cache** keeps answers to common requests in fast memory (Redis), so the database isn't asked the same thing repeatedly.

**For FF_community:**
- **What to cache:** the home feed, the player list, popular questions. These are read 100× more than written (Step 2).
- **Cache-aside pattern:** check Redis → if missing, read Postgres and save to Redis with an expiry (e.g. 30 seconds for the feed).
- **Invalidation** (the hard part): when a question gets a new answer, delete its cached copy so nobody sees stale data for long.
- Service: **ElastiCache (Redis)**. **Not needed in v1**; add it when the database gets busy.

### Step 11 — Database replication, failover and backups

**Replication** = keeping copies of the database on other servers.

| Type | What it is | Why | AWS |
|---|---|---|---|
| **Standby (synchronous)** | An exact copy in another availability zone; every write is saved to both before it's confirmed | **Failover:** if the primary dies, the standby takes over automatically in about 1–2 minutes, with no data loss | RDS **Multi-AZ** |
| **Read replica (asynchronous)** | A copy that receives writes a moment later (**replication lag**, usually under a second) | **Spreads reads:** the feed and question pages read from replicas, writes go to the primary | RDS read replicas |

**Failover in practice:** the app connects using the database's DNS name; during failover RDS points that name at the standby. The app must **retry** failed queries, because connections drop for a minute.

**Replication lag gotcha:** a user posts a question (written to the primary) and the next page reads from a replica that doesn't have it yet → "where's my post?". Fix: **read your own writes from the primary** for a few seconds after posting.

**Backups (separate from replication!):** replication copies mistakes too; if a bad command deletes data, it's deleted on the replicas too. RDS **automated backups** with **point-in-time recovery** restore the database to any second in the last 7–35 days. **Test a restore once**, since an untested backup is a guess.

**For FF_community:**
- v1: single RDS instance + automated backups.
- Before a real launch: turn on **Multi-AZ**.
- When reads get heavy: add **1 read replica**.

### Step 12 — Availability and failure planning

List what can break and what happens:

| Failure | Effect | Plan |
|---|---|---|
| One app server crashes | None for users | Load balancer routes to the others |
| Database primary fails | ~1–2 min of errors | Multi-AZ failover + app retries |
| Redis down | Slower, still works | App falls back to Postgres |
| Sleeper API down | Rosters not updating | Show "last synced at"; retry later |
| Claude API down / slow | Screenshot reading delayed | Messages wait in the queue; retry |
| Whole AWS region down (rare) | Site down | Later: backups copied to a second region; Route 53 failover |
| Bad deploy | Errors | Health checks + roll back to the previous version |

### Step 13 — Queues and background workers

Slow work shouldn't make users wait. Put it on a **queue** (SQS) and let **workers** do it in the background.

**For FF_community:**
- **Screenshot reading** (takes seconds): upload → message in queue → worker calls Claude → result saved → app shows the confirm screen.
- **Sleeper sync:** EventBridge Scheduler adds one message per linked league every few minutes → workers sync them.
- **Reputation and notifications** after votes.
- **Retries:** if a job fails, SQS retries it; after a few failures it goes to a **dead-letter queue** to inspect.
- **Rate limiting Sleeper:** limit how many workers run at once so we stay under 1000 calls/minute.

### Step 14 — Sharding (partitioning)

**Sharding** splits one database into several, each holding part of the data (e.g. users A–M on shard 1, N–Z on shard 2). It's used when **one database server can't handle the writes or storage**, even at the biggest size.

- **Shard key:** decides where each row goes. Good keys spread data evenly and keep related data together. For FF_community, `league_id` or `user_id` could work.
- **Costs:** queries across shards (like a global feed) become hard; joins across shards don't work; moving data between shards (resharding) is painful. **Consistent hashing** reduces how much data moves when shards are added.
- **Before sharding, try:** bigger database server → read replicas → caching → moving old data to archive tables.

**For FF_community:** by Step 2's math, one Postgres server handles **millions of users' worth** of questions. **We do not shard.** It's in this guide so you know when you would.

### Step 15 — Rate limiting and abuse protection

- Limit requests per user/IP (e.g. 10 posts per hour, 100 votes per hour) to stop spam and bots.
- Implemented with a counter in Redis, or **AWS WAF** in front of the load balancer.
- Also protects our Claude API bill (screenshot limit per day).

### Step 16 — Monitoring and observability

You can't fix what you can't see.
- **Logs:** every request and error → CloudWatch Logs.
- **Metrics:** requests per second, error rate, response time (p95), database CPU, queue length.
- **Alarms:** email/Slack when the error rate or response time is too high, or the budget alert fires.
- **Tracing** (later): follow one request through API → database → queue (AWS X-Ray).

### Step 17 — How FF_community grows (put it together)

| Stage | Users | Setup |
|---|---|---|
| **v1** (Phase 7) | up to ~1,000 | Route 53 + CloudFront/S3 website; **1** App Runner service (built-in load balancer); **1** RDS Postgres with backups; S3 screenshots; Lambda workers + SQS; CloudWatch |
| **Growth** | ~10,000–100,000 | 2+ app servers across availability zones + auto scaling; **RDS Multi-AZ** (failover); ElastiCache Redis; WAF rate limiting |
| **Large** | 1,000,000+ | Read replicas for feeds; CDN caching for public pages; search service (OpenSearch) for "relevant posts"; backups copied to a second region |
| **Very large** | 10,000,000+ | Consider sharding or a NoSQL store for the hottest tables; multi-region |

**Move to the next stage only when monitoring (Step 16) shows you need it.**

### Step 18 — Practice checklist

When designing any feature (now or in an interview), walk through:
1. Requirements (functional + non-functional)
2. Estimates (users, requests per second, storage)
3. API
4. Data model + SQL or NoSQL
5. High-level diagram
6. Deep dives: caching, replication, queues, scaling, sharding
7. Failures and how the system survives them
8. Monitoring and cost
