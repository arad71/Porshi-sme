"""Small data fixes run at startup until Alembic is introduced. Each must be safe to run every boot."""
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .models import Membership, User


def backfill_memberships(db: Session) -> int:
    """Accounts created before multi-shop support: give each user a membership for their shop."""
    have = select(Membership.id).where(Membership.user_id == User.id, Membership.business_id == User.business_id)
    missing = db.scalars(select(User).where(~have.exists())).all()
    for u in missing:
        db.add(Membership(user_id=u.id, business_id=u.business_id, role=u.role or "owner"))
    db.commit()
    return len(missing)


def ensure_columns(engine: Engine) -> list[str]:
    """create_all() makes new tables but never adds columns to existing ones; add them here.
    Works on PostgreSQL and SQLite."""
    wanted = {
        ("products", "show_online"): "BOOLEAN NOT NULL DEFAULT TRUE",
    }
    added = []
    insp = inspect(engine)
    for (table, col), ddl in wanted.items():
        if table in insp.get_table_names() and col not in {c["name"] for c in insp.get_columns(table)}:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))
            added.append(f"{table}.{col}")
    return added
