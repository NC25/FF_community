"""Tables and the rules the database enforces (PLAN.md Phase 1)."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.context import context_snapshot
from app.models import (
    Answer,
    League,
    LeagueTransaction,
    LinkedAccount,
    Player,
    Question,
    QuestionPlayer,
    Roster,
    RosterPlayer,
    User,
    Vote,
)
from app.users import delete_user, display_name

pytestmark = pytest.mark.db


@pytest.fixture
def players(db):
    rows = [
        Player(id="1", full_name="Star Quarterback", position="QB", fantasy_positions=["QB"], team="KC"),
        Player(id="2", full_name="Fast Receiver", position="WR", fantasy_positions=["WR"], team="CIN"),
        Player(id="3", full_name="Power Runner", position="RB", fantasy_positions=["RB"], team="BAL"),
    ]
    db.add_all(rows)
    db.flush()
    return rows


@pytest.fixture
def alice(db):
    u = User(username="alice", email="alice@example.com")
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def bob(db):
    u = User(username="bob", email="bob@example.com")
    db.add(u)
    db.flush()
    return u


def _expect_rejected(db, *objects):
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add_all(objects)
            db.flush()


def test_usernames_and_emails_are_unique_ignoring_case(db, alice):
    _expect_rejected(db, User(username="ALICE", email="other@example.com"))
    _expect_rejected(db, User(username="alice2", email="Alice@Example.com"))


def test_question_answer_and_vote(db, alice, bob, players):
    q = Question(author_id=alice.id, title="Start or sit?", body="Help", tags=["start-sit"])
    q.players.append(QuestionPlayer(player_id="1"))
    db.add(q)
    db.flush()
    a = Answer(question_id=q.id, author_id=bob.id, body="Start him")
    db.add(a)
    db.add(Vote(user_id=alice.id, target_type="answer", target_id=1, value=1))
    db.flush()
    db.refresh(q)
    assert q.status == "open" and q.answers == [a] and q.players[0].player_id == "1"
    assert q.created_at is not None and q.tags == ["start-sit"]


def test_one_vote_per_user_per_post(db, alice, bob):
    db.add(Vote(user_id=alice.id, target_type="question", target_id=7, value=1))
    db.flush()
    _expect_rejected(db, Vote(user_id=alice.id, target_type="question", target_id=7, value=-1))
    db.add(Vote(user_id=bob.id, target_type="question", target_id=7, value=1))  # someone else can vote
    db.flush()


def test_votes_are_only_plus_or_minus_one(db, alice):
    _expect_rejected(db, Vote(user_id=alice.id, target_type="answer", target_id=1, value=5))
    _expect_rejected(db, Vote(user_id=alice.id, target_type="comment", target_id=1, value=1))


def test_only_one_best_answer_per_question(db, alice, bob):
    q = Question(author_id=alice.id, title="T", body="B")
    db.add(q)
    db.flush()
    db.add(Answer(question_id=q.id, author_id=bob.id, body="first", is_best=True))
    db.add(Answer(question_id=q.id, author_id=alice.id, body="second"))  # not best: fine
    db.flush()
    _expect_rejected(db, Answer(question_id=q.id, author_id=bob.id, body="third", is_best=True))


def test_deleting_a_user_keeps_their_answers_readable(db, alice, bob):
    q = Question(author_id=alice.id, title="T", body="B")
    db.add(q)
    db.flush()
    a = Answer(question_id=q.id, author_id=bob.id, body="Great answer")
    db.add(a)
    db.flush()

    delete_user(db, bob)
    db.refresh(a)
    assert a.body == "Great answer" and a.author_id == bob.id
    assert display_name(a.author) == "[deleted]" and bob.email is None
    db.add(User(username="bob", email="bob@example.com"))  # the name is free again
    db.flush()


def test_question_context_does_not_change_when_the_roster_does(db, alice, players):
    league = League(platform="manual", season=2026, name="Office League", scoring_format="ppr",
                    settings={"teams": 12})
    roster = Roster(league=league, user_id=alice.id, team_name="Alice's Team", wins=7, losses=6)
    roster.players.append(RosterPlayer(player_id="1", slot="starter"))
    db.add_all([league, roster])
    db.flush()
    db.refresh(roster)

    q = Question(author_id=alice.id, title="T", body="B", league_id=league.id, context_snapshot=context_snapshot(roster))
    db.add(q)
    db.flush()

    roster.players.append(RosterPlayer(player_id="2"))  # she makes a move after posting
    roster.wins = 8
    db.flush()
    db.refresh(q)
    assert [p["name"] for p in q.context_snapshot["roster"]] == ["Star Quarterback"]
    assert q.context_snapshot["record"] == {"wins": 7, "losses": 6, "ties": 0}
    assert q.context_snapshot["league"]["scoring_format"] == "ppr"


def test_roster_edit_from_an_old_version_is_rejected(db, alice, db_engine):
    league = League(platform="manual", season=2026, name="L")
    roster = Roster(league=league, user_id=alice.id)
    db.add_all([league, roster])
    db.flush()
    assert roster.version == 1
    roster.wins = 1
    db.flush()
    assert roster.version == 2  # every change bumps the version

    # Another tab still thinks it's version 1: its save must fail instead of overwriting.
    db.execute(Roster.__table__.update().where(Roster.id == roster.id).values(version=3))
    roster.wins = 2
    with pytest.raises(StaleDataError):
        db.flush()
    db.rollback()


def test_a_sleeper_league_and_move_are_stored_once(db):
    db.add(League(platform="sleeper", platform_league_id="123", season=2026, name="A"))
    db.flush()
    _expect_rejected(db, League(platform="sleeper", platform_league_id="123", season=2026, name="A again"))
    # Manual leagues have no platform id, so any number can exist.
    db.add_all([League(platform="manual", season=2026, name="M1"), League(platform="manual", season=2026, name="M2")])
    db.flush()

    league = db.scalar(select(League).where(League.platform_league_id == "123"))
    db.add(LeagueTransaction(league_id=league.id, source="sleeper", platform_transaction_id="tx1", type="waiver",
                             adds={"1": 1}))
    db.flush()
    _expect_rejected(db, LeagueTransaction(league_id=league.id, source="sleeper", platform_transaction_id="tx1",
                                           type="waiver"))


def test_invalid_choices_are_rejected(db, alice):
    _expect_rejected(db, League(platform="myspace", season=2026, name="X"))
    _expect_rejected(db, League(platform="manual", season=2026, name="X", scoring_format="10ppr"))
    _expect_rejected(db, Question(author_id=alice.id, title="T", body="B", status="closed"))


def test_one_sleeper_account_per_user(db, alice):
    db.add(LinkedAccount(user_id=alice.id, platform="sleeper", platform_user_id="s1", platform_username="al"))
    db.flush()
    _expect_rejected(db, LinkedAccount(user_id=alice.id, platform="sleeper", platform_user_id="s2",
                                       platform_username="al2"))


def test_deleting_a_league_removes_its_rosters(db, alice, players):
    league = League(platform="manual", season=2026, name="L")
    roster = Roster(league=league, user_id=alice.id)
    roster.players.append(RosterPlayer(player_id="1"))
    db.add_all([league, roster])
    db.flush()
    db.delete(league)
    db.flush()
    assert db.scalars(select(Roster)).all() == [] and db.scalars(select(RosterPlayer)).all() == []
    assert db.get(Player, "1") is not None  # players are never deleted with a roster
