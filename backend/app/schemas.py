"""What the API accepts and returns. Pydantic checks every request against these before our
code runs, and answers 422 with a clear message if something's wrong."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

TAG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class _Strip(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


# ---------- requests ----------

class QuestionIn(_Strip):
    title: str = Field(min_length=10, max_length=200)
    body: str = Field(min_length=1, max_length=10_000)
    tags: list[str] = Field(default_factory=list, max_length=5)
    player_ids: list[str] = Field(default_factory=list, max_length=10)
    roster_id: int | None = None  # attach one of your teams as context

    @field_validator("tags")
    @classmethod
    def _tags(cls, tags: list[str]) -> list[str]:
        cleaned = []
        for t in tags:
            t = t.strip().lower()
            if not TAG.match(t) or len(t) > 32:
                raise ValueError(f"tag {t!r}: use lowercase letters, numbers and dashes, like 'start-sit'")
            if t not in cleaned:
                cleaned.append(t)
        return cleaned

    @field_validator("player_ids")
    @classmethod
    def _unique(cls, ids: list[str]) -> list[str]:
        return list(dict.fromkeys(ids))


class AnswerIn(_Strip):
    body: str = Field(min_length=1, max_length=10_000)


class CommentIn(_Strip):
    body: str = Field(min_length=1, max_length=2_000)


class VoteIn(BaseModel):
    target_type: Literal["question", "answer"]
    target_id: int
    value: Literal[-1, 0, 1]  # 0 removes your vote


class BestAnswerIn(BaseModel):
    answer_id: int | None  # None clears the best answer


# ---------- responses ----------

class UserOut(BaseModel):
    id: int
    username: str  # "[deleted]" for deleted accounts
    reputation: int


class PlayerOut(BaseModel):
    id: str
    full_name: str
    position: str
    team: str | None
    injury_status: str | None = None


class CommentOut(BaseModel):
    id: int
    author: UserOut
    body: str
    created_at: datetime


class AnswerOut(BaseModel):
    id: int
    author: UserOut
    body: str
    score: int
    is_best: bool
    my_vote: int = 0
    created_at: datetime
    comments: list[CommentOut]


class QuestionSummary(BaseModel):
    id: int
    author: UserOut
    title: str
    tags: list[str]
    players: list[PlayerOut]
    status: str
    score: int
    answer_count: int
    league_name: str | None  # from the attached context, if any
    scoring_format: str | None
    created_at: datetime


class QuestionOut(QuestionSummary):
    body: str
    context: dict | None  # the league/roster snapshot saved when it was posted
    my_vote: int = 0
    answers: list[AnswerOut]


class FeedPage(BaseModel):
    items: list[QuestionSummary]
    next_cursor: str | None  # pass back as ?cursor= for the next page; None = no more


class VoteOut(BaseModel):
    target_type: str
    target_id: int
    value: int
    score: int
