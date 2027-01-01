"""Shared pieces for API endpoints: the database session and who's logged in."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import SessionLocal
from .models import User


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


def optional_user(
    x_dev_user: str | None = Header(default=None, description="Dev login: a username (PLAN.md Phase 2)"),
    db: Session = Depends(get_db),
) -> User | None:
    """The logged-in user, or None. While building, the login is the X-Dev-User header; Phase 7
    swaps this for a real Cognito login without changing any endpoint."""
    if get_settings().auth_mode != "dev":
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Real login isn't built yet (Phase 7)")
    if not x_dev_user:
        return None
    user = db.scalar(select(User).where(func.lower(User.username) == x_dev_user.strip().lower(),
                                        User.deleted_at.is_(None)))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user")
    return user


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Log in first")
    return user


# Rate limits (DESIGN.md section 11): how many of each a user can create per hour.
LIMITS_PER_HOUR = {"question": 10, "answer": 30, "comment": 60, "vote": 200}


def check_rate_limit(db: Session, user: User, kind: str, model, author_column, time_column) -> None:
    """Counts the user's recent rows in the database, so it works with any number of servers."""
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    count = db.scalar(select(func.count()).select_from(model).where(author_column == user.id, time_column >= since))
    if count >= LIMITS_PER_HOUR[kind]:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"You've hit the limit of {LIMITS_PER_HOUR[kind]} {kind}s per hour. Try again later.")
