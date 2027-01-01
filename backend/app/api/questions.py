"""Questions, answers, best answers and the feed (PLAN.md Phase 2)."""

import base64
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, tuple_, update
from sqlalchemy.orm import Session, selectinload

from ..context import context_snapshot
from ..deps import check_rate_limit, current_user, get_db, optional_user
from ..models import Answer, Comment, Player, Question, QuestionPlayer, Roster, RosterPlayer, User, Vote
from ..schemas import AnswerIn, AnswerOut, BestAnswerIn, FeedPage, QuestionIn, QuestionOut
from ..votes import VoteError, choose_best_answer
from .serialize import answer_out, question_out, summary

router = APIRouter(tags=["questions"])

_SUMMARY_LOAD = (selectinload(Question.author), selectinload(Question.players).selectinload(QuestionPlayer.player))


def _load_question(db: Session, question_id: int) -> Question:
    q = db.scalar(
        select(Question)
        .where(Question.id == question_id, Question.deleted_at.is_(None))
        .options(
            *_SUMMARY_LOAD,
            selectinload(Question.answers).selectinload(Answer.author),
            selectinload(Question.answers).selectinload(Answer.comments).selectinload(Comment.author),
        )
    )
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return q


def _my_votes(db: Session, user: User | None, q: Question) -> dict:
    if user is None:
        return {}
    targets = [("question", q.id)] + [("answer", a.id) for a in q.answers]
    rows = db.scalars(select(Vote).where(Vote.user_id == user.id, tuple_(Vote.target_type, Vote.target_id).in_(targets)))
    return {(v.target_type, v.target_id): v.value for v in rows}


@router.post("/questions", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
def ask_question(body: QuestionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, user, "question", Question, Question.author_id, Question.created_at)

    found = set(db.scalars(select(Player.id).where(Player.id.in_(body.player_ids)))) if body.player_ids else set()
    missing = [pid for pid in body.player_ids if pid not in found]
    if missing:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown player ids: {', '.join(missing)}")

    snapshot, league_id = None, None
    if body.roster_id is not None:
        roster = db.scalar(
            select(Roster)
            .where(Roster.id == body.roster_id)
            .options(selectinload(Roster.league), selectinload(Roster.players).selectinload(RosterPlayer.player))
        )
        if roster is None or roster.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "That team isn't one of yours")
        snapshot, league_id = context_snapshot(roster), roster.league_id

    q = Question(author_id=user.id, title=body.title, body=body.body, tags=body.tags,
                 league_id=league_id, context_snapshot=snapshot)
    q.players = [QuestionPlayer(player_id=pid) for pid in body.player_ids]
    db.add(q)
    db.commit()
    return question_out(_load_question(db, q.id), {})


@router.get("/questions/{question_id}", response_model=QuestionOut)
def get_question(question_id: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    q = _load_question(db, question_id)
    return question_out(q, _my_votes(db, user, q))


@router.post("/questions/{question_id}/answers", response_model=AnswerOut, status_code=status.HTTP_201_CREATED)
def answer_question(question_id: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, user, "answer", Answer, Answer.author_id, Answer.created_at)
    exists = db.scalar(select(Question.id).where(Question.id == question_id, Question.deleted_at.is_(None)))
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    a = Answer(question_id=question_id, author_id=user.id, body=body.body)
    db.add(a)
    # Counted in the database itself, so two answers at the same moment both count.
    db.execute(update(Question).where(Question.id == question_id).values(answer_count=Question.answer_count + 1))
    db.commit()
    a = db.scalar(select(Answer).where(Answer.id == a.id).options(selectinload(Answer.author), selectinload(Answer.comments)))
    return answer_out(a, {})


@router.post("/questions/{question_id}/best-answer", response_model=QuestionOut)
def pick_best_answer(question_id: int, body: BestAnswerIn, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    try:
        choose_best_answer(db, user.id, question_id, body.answer_id)
    except VoteError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e)) from e
    except LookupError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e)) from e
    db.commit()
    db.expire_all()
    q = _load_question(db, question_id)
    return question_out(q, _my_votes(db, user, q))


def _encode_cursor(q: Question) -> str:
    return base64.urlsafe_b64encode(f"{q.created_at.isoformat()}|{q.id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        when, qid = base64.urlsafe_b64decode(cursor.encode()).decode().rsplit("|", 1)
        return datetime.fromisoformat(when), int(qid)
    except Exception as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Bad cursor") from e


@router.get("/feed", response_model=FeedPage)
def feed(
    filter: str = Query("recent", pattern="^(recent|unanswered)$"),
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Newest questions first, 20 at a time. Pass next_cursor back to get the next page
    (DESIGN.md section 16, Step 3: never return everything at once)."""
    stmt = select(Question).where(Question.deleted_at.is_(None)).options(*_SUMMARY_LOAD)
    if filter == "unanswered":
        stmt = stmt.where(Question.answer_count == 0)
    if cursor:
        when, qid = _decode_cursor(cursor)
        stmt = stmt.where(tuple_(Question.created_at, Question.id) < tuple_(when, qid))
    rows = db.scalars(stmt.order_by(Question.created_at.desc(), Question.id.desc()).limit(limit + 1)).all()
    page, more = rows[:limit], len(rows) > limit
    return FeedPage(items=[summary(q) for q in page], next_cursor=_encode_cursor(page[-1]) if more else None)
