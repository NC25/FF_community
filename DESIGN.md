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

## 5. UI

- **Pages / screens:** home feed, question page, ask-a-question form, profile, login
- **Wireframes / sketches:** _(link or paste here)_
- **Key UX questions:**
  - How does someone add league context without it feeling like a long form?
  - Mobile first? (Game-day questions happen on phones.)

## 6. Data Structures

Draft data model _(idea)_:

| Entity | Key fields |
|---|---|
| User | id, username, email, reputation, created_at, team |
| Question | id, author_id, title, body, league_context (scoring, roster size, etc.), players[], tags[], status (open/answered), created_at |
| Answer | id, question_id, author_id, body, votes, is_best, created_at |
| Vote | user_id, target_id (question or answer), value (+1 / −1) |
| Player | id, name, position, team (from a public NFL data source) |

- **Relational (Postgres) or NoSQL (DynamoDB)?** List the queries the app needs first, then pick.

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
| Database | RDS (Postgres) or DynamoDB | depends on section 6 |
| User accounts / login | Cognito | |
| Images / avatars | S3 | |
| Notifications / email | SES, SNS | later |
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

## 10. Testing

- **Unit tests:** data validation, vote counting, reputation math
- **Integration tests:** API endpoints with a test database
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

## 15. Planning


A Better Workflow for Using Your .md Spec

1. Feed the whole doc for context first: Paste or attach the .md file and tell Claude: "Read this spec and confirm you understand the architecture, tech stack, and constraints. Do not write code yet."
2. Ask for an implementation plan: Have Claude break the .md doc down into 3–6 logical phases (e.g., Phase 1: Database schema & models, Phase 2: Core backend API, Phase 3: Frontend UI).
3. Build and verify one phase at a time: Prompt Claude to implement only Phase 1. Run the code, verify it works, and fix any issues before moving to Phase 2.
4. Keep the .md doc updated: If you change how something works mid-build, update your Markdown file so Claude’s source of truth stays accurate.

