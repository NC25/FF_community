"""Votes stay correct when many people vote at the same moment (DESIGN.md section 16, CAP).

Unlike other tests this uses real, separate database connections that commit, so it cleans up
after itself."""

import threading

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Answer, Question, User, Vote
from app.reputation import VOTE_POINTS
from app.votes import set_vote

pytestmark = pytest.mark.db

VOTERS = 10


def test_ten_votes_at_once_are_all_counted(db_engine):
    with Session(db_engine) as s:
        users = [User(username=f"racer{i}", email=f"racer{i}@example.com") for i in range(VOTERS + 1)]
        s.add_all(users)
        s.flush()
        q = Question(author_id=users[0].id, title="Concurrency test question", body="b")
        s.add(q)
        s.flush()
        a = Answer(question_id=q.id, author_id=users[0].id, body="a")
        s.add(a)
        s.commit()
        author_id, answer_id, question_id = users[0].id, a.id, q.id
        voter_ids = [u.id for u in users[1:]]

    start = threading.Barrier(VOTERS)
    errors = []

    def vote(user_id):
        try:
            with Session(db_engine) as s:
                start.wait()  # everyone votes at the same moment
                set_vote(s, user_id, "answer", answer_id, 1)
                s.commit()
        except Exception as e:  # pragma: no cover - reported below
            errors.append(e)

    threads = [threading.Thread(target=vote, args=(uid,)) for uid in voter_ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        assert errors == []
        with Session(db_engine) as s:
            assert s.get(Answer, answer_id).score == VOTERS
            assert s.get(User, author_id).reputation == VOTERS * VOTE_POINTS[("answer", 1)]
    finally:
        with Session(db_engine) as s:
            s.execute(delete(Vote).where(Vote.target_id == answer_id))
            s.execute(delete(Answer).where(Answer.id == answer_id))
            s.execute(delete(Question).where(Question.id == question_id))
            s.execute(delete(User).where(User.username.like("racer%")))
            s.commit()
