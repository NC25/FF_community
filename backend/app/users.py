"""User account helpers."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from .models import User


def delete_user(db: Session, user: User) -> None:
    """Delete an account but keep its questions and answers readable (DESIGN.md Edge Cases).

    Personal details are removed; posts stay and show "[deleted]" as the author.
    """
    user.username = f"deleted-{user.id}"
    user.email = None
    user.auth_sub = None
    user.deleted_at = func.now()
    db.flush()


def display_name(user: User) -> str:
    return "[deleted]" if user.deleted_at else user.username
