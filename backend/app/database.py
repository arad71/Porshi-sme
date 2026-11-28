from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True,
                       pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------------------------
# Shop isolation inside PostgreSQL (row-level security, migration 0004).
# Every transaction tells the database which shop it is working for; the database then refuses
# to read or write any other shop's rows, even if application code forgets a filter.
# The setting is transaction-local (set_config(..., true)), so pooled connections never leak it.
# ---------------------------------------------------------------------------------------------
def _apply_tenant(connection, business_id: int | None) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(text("SELECT set_config('app.business_id', :b, true)"),
                           {"b": "" if business_id is None else str(business_id)})


@event.listens_for(Session, "after_begin")
def _tenant_on_begin(session, transaction, connection):
    _apply_tenant(connection, session.info.get("business_id"))


def set_tenant(db: Session, business_id: int | None) -> None:
    """Scope this session (current and later transactions) to one shop."""
    db.info["business_id"] = business_id
    if db.in_transaction():
        _apply_tenant(db.connection(), business_id)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
