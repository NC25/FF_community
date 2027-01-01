"""Turn database rows into API responses."""

from ..models import Answer, Comment, Player, Question, User
from ..schemas import AnswerOut, CommentOut, PlayerOut, QuestionOut, QuestionSummary, UserOut
from ..users import display_name


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, username=display_name(u), reputation=0 if u.deleted_at else u.reputation)


def player_out(p: Player) -> PlayerOut:
    return PlayerOut(id=p.id, full_name=p.full_name, position=p.position, team=p.team, injury_status=p.injury_status)


def summary(q: Question) -> QuestionSummary:
    league = (q.context_snapshot or {}).get("league") or {}
    return QuestionSummary(
        id=q.id,
        author=user_out(q.author),
        title=q.title,
        tags=list(q.tags or []),
        players=[player_out(qp.player) for qp in q.players],
        status=q.status,
        score=q.score,
        answer_count=q.answer_count,
        league_name=league.get("name"),
        scoring_format=league.get("scoring_format"),
        created_at=q.created_at,
    )


def comment_out(c: Comment) -> CommentOut:
    return CommentOut(id=c.id, author=user_out(c.author), body=c.body, created_at=c.created_at)


def answer_out(a: Answer, my_votes: dict) -> AnswerOut:
    return AnswerOut(
        id=a.id,
        author=user_out(a.author),
        body=a.body,
        score=a.score,
        is_best=a.is_best,
        my_vote=my_votes.get(("answer", a.id), 0),
        created_at=a.created_at,
        comments=[comment_out(c) for c in sorted(a.comments, key=lambda c: c.created_at) if c.deleted_at is None],
    )


def question_out(q: Question, my_votes: dict) -> QuestionOut:
    # Best answer first, then the most helpful, then the oldest.
    answers = sorted((a for a in q.answers if a.deleted_at is None), key=lambda a: (not a.is_best, -a.score, a.created_at))
    return QuestionOut(
        **summary(q).model_dump(),
        body=q.body,
        context=q.context_snapshot,
        my_vote=my_votes.get(("question", q.id), 0),
        answers=[answer_out(a, my_votes) for a in answers],
    )
