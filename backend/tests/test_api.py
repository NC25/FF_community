"""The core loop through the API: ask -> answer -> vote -> best answer, plus the feed
(PLAN.md Phase 2). Runs against the test database."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import deps
from app.config import get_settings
from app.deps import get_db
from app.main import app
from app.models import League, Question, Roster, RosterPlayer, User
from app.reputation import BEST_ANSWER_POINTS, VOTE_POINTS
from app.sources.sleeper import import_players
from app.users import delete_user

pytestmark = pytest.mark.db

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "data" / "sleeper_players_sample.json").read_text())
MAHOMES, CHASE, BIJAN = "4046", None, "9509"


@pytest.fixture
def api(db):
    import_players(db, SAMPLE)
    for name in ("alice", "bob", "carol"):
        db.add(User(username=name, email=f"{name}@example.com"))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    yield client, db
    app.dependency_overrides.clear()


def as_(name):
    return {"X-Dev-User": name}


def rep(db, name):
    user = db.scalar(select(User).where(User.username == name))
    db.refresh(user)
    return user.reputation


def ask(client, who="alice", **extra):
    body = {"title": "Start Mahomes or bench him this week?", "body": "Full PPR league.", **extra}
    r = client.post("/questions", json=body, headers=as_(who))
    assert r.status_code == 201, r.text
    return r.json()


def answer(client, qid, who="bob", text="Start him."):
    r = client.post(f"/questions/{qid}/answers", json={"body": text}, headers=as_(who))
    assert r.status_code == 201, r.text
    return r.json()


# ---------- login ----------

def test_posting_needs_a_login(api):
    client, _ = api
    assert client.post("/questions", json={"title": "x" * 20, "body": "b"}).status_code == 401
    assert client.post("/questions", json={"title": "x" * 20, "body": "b"}, headers=as_("nobody")).status_code == 401
    assert client.get("/me", headers=as_("Alice")).json()["username"] == "alice"  # any capitalization


def test_dev_login_is_off_unless_in_dev_mode(api, monkeypatch):
    client, _ = api
    monkeypatch.setattr(get_settings(), "auth_mode", "cognito")
    assert client.get("/me", headers=as_("alice")).status_code == 501
    assert client.get("/auth/dev-users").status_code == 404


# ---------- asking ----------

def test_ask_a_question_with_players_tags_and_my_team(api):
    client, db = api
    alice = db.scalar(select(User).where(User.username == "alice"))
    league = League(platform="manual", season=2026, name="Office League", scoring_format="ppr")
    roster = Roster(league=league, user_id=alice.id, team_name="Alice FC", wins=7, losses=6)
    roster.players.append(RosterPlayer(player_id=MAHOMES, slot="starter"))
    db.add_all([league, roster])
    db.flush()

    q = ask(client, tags=["Start-Sit", "start-sit", "qb"], player_ids=[MAHOMES, MAHOMES], roster_id=roster.id)
    assert q["tags"] == ["start-sit", "qb"]  # cleaned and de-duplicated
    assert [p["full_name"] for p in q["players"]] == ["Patrick Mahomes"]
    assert q["league_name"] == "Office League" and q["scoring_format"] == "ppr"
    assert q["context"]["record"] == {"wins": 7, "losses": 6, "ties": 0}
    assert q["status"] == "open" and q["answers"] == [] and q["author"]["username"] == "alice"

    # Someone else's team can't be attached.
    r = client.post("/questions", json={"title": "Whose team is this anyway?", "body": "b", "roster_id": roster.id},
                    headers=as_("bob"))
    assert r.status_code == 404


@pytest.mark.parametrize("bad", [
    {"title": "short", "body": "b"},  # title under 10 characters
    {"title": "A fine title here", "body": "   "},  # blank body
    {"title": "A fine title here", "body": "b", "tags": ["no spaces allowed"]},
    {"title": "A fine title here", "body": "b", "tags": ["a", "b", "c", "d", "e", "f"]},  # max 5 tags
    {"title": "A fine title here", "body": "b", "player_ids": ["not-a-player"]},
])
def test_bad_questions_are_rejected_with_422(api, bad):
    client, _ = api
    assert client.post("/questions", json=bad, headers=as_("alice")).status_code == 422


def test_missing_question_is_404(api):
    client, _ = api
    assert client.get("/questions/999999").status_code == 404
    assert client.post("/questions/999999/answers", json={"body": "hi"}, headers=as_("bob")).status_code == 404


# ---------- answering and comments ----------

def test_answers_and_comments(api):
    client, _ = api
    q = ask(client)
    a = answer(client, q["id"])
    c = client.post(f"/answers/{a['id']}/comments", json={"body": "Agreed"}, headers=as_("carol"))
    assert c.status_code == 201 and c.json()["author"]["username"] == "carol"
    assert client.post("/answers/999999/comments", json={"body": "x"}, headers=as_("carol")).status_code == 404

    full = client.get(f"/questions/{q['id']}").json()
    assert full["answer_count"] == 1
    assert full["answers"][0]["body"] == "Start him."
    assert full["answers"][0]["comments"][0]["body"] == "Agreed"


# ---------- voting ----------

def test_voting_updates_score_and_reputation(api):
    client, db = api
    q = ask(client)
    a = answer(client, q["id"], who="bob")
    up = VOTE_POINTS[("answer", 1)]
    down = VOTE_POINTS[("answer", -1)]

    def vote(value, who="carol"):
        r = client.post("/votes", json={"target_type": "answer", "target_id": a["id"], "value": value}, headers=as_(who))
        assert r.status_code == 200, r.text
        return r.json()["score"]

    assert vote(1) == 1 and rep(db, "bob") == up
    assert vote(1) == 1 and rep(db, "bob") == up  # same vote twice: counted once
    assert vote(-1) == -1 and rep(db, "bob") == down  # changed mind
    assert vote(0) == 0 and rep(db, "bob") == 0  # removed: back to zero
    assert vote(1, who="alice") == 1

    mine = client.get(f"/questions/{q['id']}", headers=as_("alice")).json()
    assert mine["answers"][0]["my_vote"] == 1 and mine["my_vote"] == 0


def test_vote_rules(api):
    client, _ = api
    q = ask(client)
    own = client.post("/votes", json={"target_type": "question", "target_id": q["id"], "value": 1}, headers=as_("alice"))
    assert own.status_code == 403  # can't vote on your own post
    missing = client.post("/votes", json={"target_type": "answer", "target_id": 999999, "value": 1}, headers=as_("bob"))
    assert missing.status_code == 404
    bad = client.post("/votes", json={"target_type": "question", "target_id": q["id"], "value": 5}, headers=as_("bob"))
    assert bad.status_code == 422
    q_up = client.post("/votes", json={"target_type": "question", "target_id": q["id"], "value": 1}, headers=as_("bob"))
    assert q_up.json()["score"] == 1


# ---------- best answer ----------

def test_best_answer_rules_and_points(api):
    client, db = api
    q = ask(client, who="alice")
    bob_answer = answer(client, q["id"], who="bob")
    carol_answer = answer(client, q["id"], who="carol", text="Bench him.")
    own_answer = answer(client, q["id"], who="alice", text="Answering myself.")

    def pick(answer_id, who="alice"):
        return client.post(f"/questions/{q['id']}/best-answer", json={"answer_id": answer_id}, headers=as_(who))

    assert pick(bob_answer["id"], who="bob").status_code == 403  # only the asker picks
    other_q = ask(client, who="alice")
    assert pick(answer(client, other_q["id"])["id"]).status_code == 404  # answer from another question

    r = pick(carol_answer["id"])
    assert r.status_code == 200 and r.json()["status"] == "answered"
    assert r.json()["answers"][0]["id"] == carol_answer["id"] and r.json()["answers"][0]["is_best"]  # shown first
    assert rep(db, "carol") == BEST_ANSWER_POINTS

    pick(bob_answer["id"])  # switch: points move from carol to bob
    assert rep(db, "carol") == 0 and rep(db, "bob") == BEST_ANSWER_POINTS
    best = [x for x in client.get(f"/questions/{q['id']}").json()["answers"] if x["is_best"]]
    assert [x["id"] for x in best] == [bob_answer["id"]]

    pick(own_answer["id"])  # picking your own answer earns nothing
    assert rep(db, "alice") == 0 and rep(db, "bob") == 0

    r = pick(None)  # clear it
    assert r.json()["status"] == "open" and not any(x["is_best"] for x in r.json()["answers"])


# ---------- deleted users ----------

def test_deleted_users_show_as_deleted(api):
    client, db = api
    q = ask(client)
    answer(client, q["id"], who="bob")
    delete_user(db, db.scalar(select(User).where(User.username == "bob")))
    shown = client.get(f"/questions/{q['id']}").json()["answers"][0]
    assert shown["author"]["username"] == "[deleted]" and shown["body"] == "Start him."
    assert client.post("/questions", json={"title": "x" * 20, "body": "b"}, headers=as_("bob")).status_code == 401


# ---------- feed ----------

def test_feed_pages_through_newest_first_without_repeats(api):
    client, db = api
    for i in range(25):
        db.add(Question(author_id=db.scalar(select(User.id).where(User.username == "alice")),
                        title=f"Question number {i:02d}", body="b"))
        db.flush()
    seen, cursor, pages = [], None, 0
    while True:
        r = client.get("/feed", params={"limit": 10, **({"cursor": cursor} if cursor else {})}).json()
        seen += [item["title"] for item in r["items"]]
        pages += 1
        cursor = r["next_cursor"]
        if not cursor:
            break
    assert pages == 3 and len(seen) == len(set(seen)) == 25
    assert seen[0] == "Question number 24" and seen[-1] == "Question number 00"
    assert client.get("/feed", params={"cursor": "garbage"}).status_code == 422


def test_unanswered_feed(api):
    client, _ = api
    answered = ask(client)
    answer(client, answered["id"])
    waiting = ask(client)
    ids = [q["id"] for q in client.get("/feed", params={"filter": "unanswered"}).json()["items"]]
    assert waiting["id"] in ids and answered["id"] not in ids


# ---------- limits ----------

def test_rate_limit_on_questions(api, monkeypatch):
    client, _ = api
    monkeypatch.setitem(deps.LIMITS_PER_HOUR, "question", 2)
    ask(client)
    ask(client)
    r = client.post("/questions", json={"title": "One too many questions", "body": "b"}, headers=as_("alice"))
    assert r.status_code == 429 and "per hour" in r.json()["detail"]
    ask(client, who="bob")  # limits are per user


# ---------- players ----------

def test_player_search(api):
    client, _ = api
    names = [(p["full_name"], p["position"]) for p in client.get("/players/search", params={"q": "jefferson"}).json()]
    assert names == [("Justin Jefferson", "WR")]  # the linebacker isn't a fantasy player
    first = client.get("/players/search", params={"q": "ma"}).json()[0]["full_name"]
    assert first.lower().startswith("ma")  # names starting with the text come first
    assert client.get("/players/search", params={"q": "a"}).status_code == 422  # at least 2 letters
