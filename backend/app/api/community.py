"""Comments, votes, player search and the dev login (PLAN.md Phase 2)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import check_rate_limit, current_user, get_db
from ..models import Answer, Comment, Player, Question, User, Vote
from ..schemas import CommentIn, CommentOut, PlayerOut, UserOut, VoteIn, VoteOut
from ..votes import VoteError, set_vote
from .serialize import comment_out, player_out, user_out

router = APIRouter()


@router.post("/answers/{answer_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED,
             tags=["questions"])
def comment_on_answer(answer_id: int, body: CommentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, user, "comment", Comment, Comment.author_id, Comment.created_at)
    answer = db.scalar(
        select(Answer).join(Question).where(Answer.id == answer_id, Answer.deleted_at.is_(None),
                                            Question.deleted_at.is_(None))
    )
    if answer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Answer not found")
    c = Comment(answer_id=answer_id, author_id=user.id, body=body.body)
    db.add(c)
    db.commit()
    c.author = user
    return comment_out(c)


@router.post("/votes", response_model=VoteOut, tags=["votes"])
def vote(body: VoteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Set your vote: 1 (up), -1 (down) or 0 (remove). Sending the same vote twice changes nothing."""
    if body.value != 0:
        check_rate_limit(db, user, "vote", Vote, Vote.user_id, Vote.created_at)
    try:
        score = set_vote(db, user.id, body.target_type, body.target_id, body.value)
    except VoteError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e)) from e
    except LookupError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{body.target_type.capitalize()} not found") from e
    db.commit()
    return VoteOut(target_type=body.target_type, target_id=body.target_id, value=body.value, score=score)


@router.get("/players/search", response_model=list[PlayerOut], tags=["players"])
def search_players(q: str = Query(min_length=2, max_length=50), limit: int = Query(10, ge=1, le=25),
                   db: Session = Depends(get_db)):
    """Find players to tag in a question. Names starting with the text come first."""
    text = q.strip().lower().replace("%", "").replace("_", "")
    name = func.lower(Player.full_name)
    rows = db.scalars(
        select(Player)
        .where(Player.active.is_(True), name.contains(text))
        .order_by(case((name.startswith(text), 0), else_=1), Player.team.is_(None), Player.full_name)
        .limit(limit)
    )
    return [player_out(p) for p in rows]


@router.get("/me", response_model=UserOut, tags=["auth"])
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.get("/auth/dev-users", response_model=list[UserOut], tags=["auth"])
def dev_users(db: Session = Depends(get_db)):
    """Users you can "log in" as while building (dev login only)."""
    if get_settings().auth_mode != "dev":
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return [user_out(u) for u in db.scalars(select(User).where(User.deleted_at.is_(None)).order_by(User.username))]
