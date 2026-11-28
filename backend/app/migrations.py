"""Small data fixes run at startup until Alembic is introduced. Each must be safe to run every boot."""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session



def backfill_memberships(db: Session) -> int:
    """Accounts created before multi-shop support: give each user a membership for their shop.
    Plain SQL on purpose: runs against old databases whose tables lack newer model columns."""
    rows = db.execute(text(
        "SELECT u.id, u.business_id, u.role FROM users u WHERE NOT EXISTS "
        "(SELECT 1 FROM memberships m WHERE m.user_id = u.id AND m.business_id = u.business_id)")).all()
    for uid, bid, role in rows:
        db.execute(text("INSERT INTO memberships (user_id, business_id, role, created_at) "
                        "VALUES (:u, :b, :r, CURRENT_TIMESTAMP)"), {"u": uid, "b": bid, "r": role or "owner"})
    db.commit()
    return len(rows)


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
