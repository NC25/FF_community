"""Database tables (DESIGN.md section 6, PLAN.md Phase 1).

Conventions:
- Fixed choices (platform, status, ...) are plain strings with a CHECK rule, not Postgres enums,
  so adding a choice later is a one-line migration.
- Times are stored with a time zone (UTC).
- Users, questions, answers and comments are "soft deleted" (deleted_at is set) so that
  conversations stay readable when someone deletes their account (DESIGN.md Edge Cases).
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

PLATFORMS = ("sleeper", "espn", "yahoo", "manual")
TX_SOURCES = ("sleeper", "screenshot", "manual")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(254))  # cleared when the account is deleted
    auth_sub: Mapped[str | None] = mapped_column(String(128), unique=True)  # Cognito user id (Phase 7)
    reputation: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = _created()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    questions: Mapped[list["Question"]] = relationship(back_populates="author")
    answers: Mapped[list["Answer"]] = relationship(back_populates="author")

    __table_args__ = (
        # Usernames are unique ignoring case ("Nithu" and "nithu" can't both exist).
        Index("uq_users_username_lower", func.lower(username), unique=True),
        Index("uq_users_email_lower", func.lower(email), unique=True, postgresql_where=text("email IS NOT NULL")),
    )


class Player(Base):
    """An NFL player or team defense, from Sleeper's player list (refreshed at most once a day)."""

    __tablename__ = "players"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # Sleeper player id, e.g. "4046"; "KC" for defenses
    full_name: Mapped[str] = mapped_column(String(100))
    position: Mapped[str] = mapped_column(String(8))
    fantasy_positions: Mapped[list[str]] = mapped_column(ARRAY(String(8)), default=list)
    team: Mapped[str | None] = mapped_column(String(8))  # None = free agent
    number: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[str | None] = mapped_column(String(32))  # "Active", "Injured Reserve", ...
    injury_status: Mapped[str | None] = mapped_column(String(32))  # "Questionable", "IR", ...
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("ix_players_full_name_lower", func.lower(full_name)),)


class League(Base):
    __tablename__ = "leagues"

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(16))
    platform_league_id: Mapped[str | None] = mapped_column(String(64))  # None for manual leagues
    season: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(String(100))
    scoring_format: Mapped[str] = mapped_column(String(16), default="ppr")
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)  # roster slots, scoring details, league size...
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()

    rosters: Mapped[list["Roster"]] = relationship(back_populates="league", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(_in("platform", PLATFORMS), name="platform_valid"),
        CheckConstraint(_in("scoring_format", ("standard", "half_ppr", "ppr", "custom")), name="scoring_format_valid"),
        # A Sleeper league is stored once, however many of our users are in it.
        Index(
            "uq_leagues_platform_league",
            "platform",
            "platform_league_id",
            unique=True,
            postgresql_where=text("platform_league_id IS NOT NULL"),
        ),
    )


class Roster(Base):
    """One team in a league. user_id is set when the team's manager is one of our users."""

    __tablename__ = "rosters"

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    platform_owner_id: Mapped[str | None] = mapped_column(String(64))  # e.g. the manager's Sleeper user id
    team_name: Mapped[str | None] = mapped_column(String(100))
    wins: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    losses: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    ties: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    # Bumped on every change; an edit based on an old version is rejected (DESIGN.md "optimistic locking").
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    league: Mapped[League] = relationship(back_populates="rosters")
    players: Mapped[list["RosterPlayer"]] = relationship(cascade="all, delete-orphan")

    __mapper_args__ = {"version_id_col": version}


class RosterPlayer(Base):
    __tablename__ = "roster_players"

    roster_id: Mapped[int] = mapped_column(ForeignKey("rosters.id", ondelete="CASCADE"), primary_key=True)
    player_id: Mapped[str] = mapped_column(ForeignKey("players.id"), primary_key=True, index=True)
    slot: Mapped[str] = mapped_column(String(8), default="bench")

    player: Mapped[Player] = relationship()

    __table_args__ = (CheckConstraint(_in("slot", ("starter", "bench", "ir", "taxi")), name="slot_valid"),)


class LeagueTransaction(Base):
    """A roster move: trade, waiver claim or free-agent pickup."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(16))
    platform_transaction_id: Mapped[str | None] = mapped_column(String(64))
    type: Mapped[str] = mapped_column(String(16))
    adds: Mapped[dict] = mapped_column(JSONB, default=dict)  # {player_id: roster_id}
    drops: Mapped[dict] = mapped_column(JSONB, default=dict)  # {player_id: roster_id}
    created_at: Mapped[datetime] = _created()

    __table_args__ = (
        CheckConstraint(_in("source", TX_SOURCES), name="source_valid"),
        CheckConstraint(_in("type", ("trade", "waiver", "free_agent")), name="type_valid"),
        # The same Sleeper move is never saved twice.
        Index(
            "uq_transactions_platform_id",
            "league_id",
            "source",
            "platform_transaction_id",
            unique=True,
            postgresql_where=text("platform_transaction_id IS NOT NULL"),
        ),
    )


class LinkedAccount(Base):
    """A user's account on a fantasy platform (Sleeper first)."""

    __tablename__ = "linked_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    platform: Mapped[str] = mapped_column(String(16))
    platform_user_id: Mapped[str] = mapped_column(String(64))
    platform_username: Mapped[str] = mapped_column(String(64))
    verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    linked_at: Mapped[datetime] = _created()

    __table_args__ = (
        CheckConstraint(_in("platform", PLATFORMS), name="platform_valid"),
        UniqueConstraint("user_id", "platform", name="uq_linked_accounts_user_platform"),  # one Sleeper account per user
        Index("ix_linked_accounts_platform_user", "platform", "platform_user_id"),
    )


class ScreenshotImport(Base):
    """A screenshot of a roster move, read by AI and confirmed by the user (Phase 6)."""

    __tablename__ = "screenshot_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id", ondelete="SET NULL"))
    s3_key: Mapped[str | None] = mapped_column(String(256))  # cleared once the image is deleted
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    parsed: Mapped[dict | None] = mapped_column(JSONB)  # what the AI read: adds, drops, move type
    created_at: Mapped[datetime] = _created()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(_in("status", ("pending", "confirmed", "rejected", "failed")), name="status_valid"),
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id", ondelete="SET NULL"))
    # A copy of the league context when the question was posted (scoring, roster, record), so answers
    # still make sense after the roster changes (DESIGN.md section 6).
    context_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list, server_default="{}")
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # sum of votes, kept up to date
    answer_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    author: Mapped[User] = relationship(back_populates="questions")
    answers: Mapped[list["Answer"]] = relationship(back_populates="question", cascade="all, delete-orphan")
    players: Mapped[list["QuestionPlayer"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(_in("status", ("open", "answered")), name="status_valid"),
        Index("ix_questions_created_at", "created_at"),  # the "recent" feed
        Index("ix_questions_unanswered", "created_at", postgresql_where=text("answer_count = 0 AND deleted_at IS NULL")),
    )


class QuestionPlayer(Base):
    """Players tagged in a question, so we can find questions about players on your roster."""

    __tablename__ = "question_players"

    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    player_id: Mapped[str] = mapped_column(ForeignKey("players.id"), primary_key=True, index=True)

    player: Mapped[Player] = relationship()


class Answer(Base):
    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_best: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    question: Mapped[Question] = relationship(back_populates="answers")
    author: Mapped[User] = relationship(back_populates="answers")
    comments: Mapped[list["Comment"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        # The database itself guarantees at most one best answer per question.
        Index("uq_answers_one_best_per_question", "question_id", unique=True, postgresql_where=text("is_best")),
    )


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    author: Mapped[User] = relationship()


class Vote(Base):
    """One vote per user per question or answer (+1 or -1)."""

    __tablename__ = "votes"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    target_type: Mapped[str] = mapped_column(String(8), primary_key=True)
    target_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    value: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = _created()

    __table_args__ = (
        CheckConstraint(_in("target_type", ("question", "answer")), name="target_type_valid"),
        CheckConstraint("value IN (-1, 1)", name="value_valid"),
        Index("ix_votes_target", "target_type", "target_id"),
    )


class DataImport(Base):
    """When each outside data source was last loaded (e.g. Sleeper players: at most once a day)."""

    __tablename__ = "data_imports"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    last_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rows: Mapped[int] = mapped_column(Integer, default=0)
