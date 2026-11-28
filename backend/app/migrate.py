"""Bring the database schema up to date.

  python -m app.migrate        (docker runs this before starting the API, as the owner account)

Databases created before versioned migrations (by the old create_all() start-up) are first brought up
to the 0001 baseline and stamped, then upgraded normally — so the live server upgrades in place.
"""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from .config import settings

ROOT = Path(__file__).resolve().parent.parent
# tables that existed at baseline 0001; later tables are only ever created by their own migration
BASELINE_TABLES = [
    "businesses", "users", "memberships", "products", "customers", "suppliers", "sales", "sale_items",
    "purchases", "purchase_items", "expenses", "payments", "sms_logs", "shop_sites", "online_orders",
    "online_order_items",
]


def _config(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.attributes["url"] = url
    return cfg


def _adopt_legacy_database(engine) -> None:
    from sqlalchemy.orm import Session

    from . import models  # noqa: F401  (registers every table on Base.metadata)
    from .database import Base
    from .migrations import backfill_memberships, ensure_columns

    existing = set(inspect(engine).get_table_names())
    missing = [Base.metadata.tables[t] for t in BASELINE_TABLES if t not in existing]
    if missing:  # e.g. a server still on the version before multi-shop / shop websites
        Base.metadata.create_all(engine, tables=missing)
    ensure_columns(engine)
    with Session(engine) as db:
        backfill_memberships(db)


def _sync_app_role_password(engine) -> None:
    """Keep the restricted role's password equal to APP_DB_PASSWORD in .env (e.g. after rotating it)."""
    if engine.dialect.name != "postgresql" or not settings.app_db_password:
        return
    from sqlalchemy import text
    pw = settings.app_db_password.replace("'", "''")
    with engine.begin() as conn:
        if conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'sme_app'")).scalar():
            conn.execute(text(f"ALTER ROLE sme_app PASSWORD '{pw}'"))


def run(url: str | None = None) -> None:
    url = url or settings.migration_database_url or settings.database_url
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        cfg = _config(url)
        if "alembic_version" not in tables and "businesses" in tables:
            print("migrate: adopting existing database (pre-migrations) at baseline 0001")
            _adopt_legacy_database(engine)
            command.stamp(cfg, "0001")
        command.upgrade(cfg, "head")
        _sync_app_role_password(engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    run()
