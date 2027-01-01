"""Sample data for local development (PLAN.md Phase 1)."""

import pytest
from sqlalchemy import select

from app import seed
from app.models import Answer, Question, Roster, User

pytestmark = pytest.mark.db


def test_seed_creates_a_usable_community(db):
    counts = seed.seed(db)
    assert counts["users"] == 5 and counts["leagues"] == 2 and counts["rosters"] == 4
    assert counts["questions"] == 4 and counts["answers"] == 3 and counts["votes"] == 4

    q = db.scalar(select(Question).where(Question.title.like("Start Derrick Henry%")))
    assert q.status == "answered" and q.answer_count == 2 and q.score == 1
    assert {p["name"] for p in q.context_snapshot["roster"]} >= {"Derrick Henry", "Garrett Wilson"}
    best = db.scalar(select(Answer).where(Answer.question_id == q.id, Answer.is_best))
    db.refresh(best)
    author = db.get(User, best.author_id)
    db.refresh(author)
    assert best.score == 2 and author.reputation == 2 * 10 + 15  # two upvotes + best answer


def test_no_player_is_on_two_teams_in_one_league(db):
    seed.seed(db)
    for league_id in {r.league_id for r in db.scalars(select(Roster))}:
        ids = [rp.player_id for r in db.scalars(select(Roster).where(Roster.league_id == league_id)) for rp in r.players]
        assert len(ids) == len(set(ids))


def test_reset_then_seed_again(db):
    seed.seed(db)
    seed.reset(db)
    assert db.scalars(select(User)).all() == []
    assert seed.seed(db)["questions"] == 4


def test_seed_refuses_a_remote_database(db, monkeypatch):
    class FakeBind:
        url = "postgresql+psycopg://u:p@prod-db.example.com:5432/real"

    monkeypatch.setattr(db, "get_bind", lambda *a, **k: FakeBind())
    with pytest.raises(SystemExit, match="prod-db.example.com"):
        seed._check_local(db)
