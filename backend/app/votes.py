"""Voting and best answers. Each function changes the vote, the post's score and the author's
reputation together, inside the caller's transaction (DESIGN.md section 16, CAP: these must be
consistent). The post's row is locked first, so two votes at the same moment can't miscount.

These functions flush but don't commit; the API endpoint commits.
"""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .models import Answer, Question, User, Vote
from .reputation import BEST_ANSWER_POINTS, vote_points

MODELS = {"question": Question, "answer": Answer}


class VoteError(Exception):
    """A vote that isn't allowed (e.g. on your own post)."""


def _lock_post(db: Session, target_type: str, target_id: int):
    model = MODELS[target_type]
    post = db.scalar(select(model).where(model.id == target_id, model.deleted_at.is_(None)).with_for_update())
    if post is None:
        raise LookupError(f"{target_type} {target_id} not found")
    return post


def _add_reputation(db: Session, user_id: int, points: int) -> None:
    if points:
        db.execute(update(User).where(User.id == user_id).values(reputation=User.reputation + points))


def set_vote(db: Session, user_id: int, target_type: str, target_id: int, value: int) -> int:
    """Set this user's vote on a post to +1, -1 or 0 (no vote). Voting the same way twice changes
    nothing, so a retried request never double-counts. Returns the post's new score."""
    if value not in (-1, 0, 1):
        raise ValueError("value must be -1, 0 or 1")
    post = _lock_post(db, target_type, target_id)
    if post.author_id == user_id:
        raise VoteError("You can't vote on your own post")

    existing = db.get(Vote, (user_id, target_type, target_id))
    old = existing.value if existing else 0
    if old == value:
        return post.score

    if existing and value == 0:
        db.delete(existing)
    elif existing:
        existing.value = value
    else:
        db.add(Vote(user_id=user_id, target_type=target_type, target_id=target_id, value=value))

    post.score += value - old
    _add_reputation(db, post.author_id, vote_points(target_type, value) - vote_points(target_type, old))
    db.flush()
    return post.score


def choose_best_answer(db: Session, user_id: int, question_id: int, answer_id: int | None) -> Question:
    """The asker picks the best answer (or clears it with None). Switching moves the bonus points
    from the old answer's author to the new one's."""
    question = _lock_post(db, "question", question_id)
    if question.author_id != user_id:
        raise VoteError("Only the person who asked can pick the best answer")

    new = None
    if answer_id is not None:
        new = db.scalar(select(Answer).where(Answer.id == answer_id, Answer.deleted_at.is_(None)))
        if new is None or new.question_id != question_id:
            raise LookupError("That answer isn't on this question")

    old = db.scalar(select(Answer).where(Answer.question_id == question_id, Answer.is_best).with_for_update())
    if old is not None and (new is None or old.id != new.id):
        old.is_best = False
        db.flush()  # clear the old one first: the database allows only one best answer
        if old.author_id != user_id:
            _add_reputation(db, old.author_id, -BEST_ANSWER_POINTS)
    if new is not None and not new.is_best:
        new.is_best = True
        if new.author_id != user_id:  # no points for picking your own answer
            _add_reputation(db, new.author_id, BEST_ANSWER_POINTS)

    question.status = "answered" if new is not None else "open"
    db.flush()
    return question
