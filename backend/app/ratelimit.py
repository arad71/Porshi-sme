"""Attempt counting in the database (survives restarts, works with several API processes)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import LoginAttempt


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # naive UTC, as stored


def count(db: Session, key: str, window: timedelta) -> int:
    return db.scalar(select(func.count()).select_from(LoginAttempt).where(
        LoginAttempt.key == key, LoginAttempt.created_at > _now() - window)) or 0


def hit(db: Session, key: str) -> None:
    db.add(LoginAttempt(key=key[:80], created_at=_now()))
    db.commit()


def clear(db: Session, key: str) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.key == key))
    db.commit()


def prune(db: Session, older_than: timedelta = timedelta(days=2)) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < _now() - older_than))
    db.commit()
