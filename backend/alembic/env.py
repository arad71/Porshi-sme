from alembic import context
from sqlalchemy import create_engine, pool

from app import models  # noqa: F401  (registers tables)
from app.config import settings
from app.database import Base

target_metadata = Base.metadata


def url() -> str:
    return context.config.attributes.get("url") or settings.migration_database_url or settings.database_url


def run_online():
    connectable = context.config.attributes.get("connection")
    if connectable is None:
        engine = create_engine(url(), poolclass=pool.NullPool)
        with engine.connect() as conn:
            _run(conn)
    else:
        _run(connectable)


def include_object(obj, name, type_, reflected, compare_to):
    # indexes/policies created by hand-written migrations (e.g. 0002) aren't in the models: keep them
    if type_ == "index" and reflected and compare_to is None:
        return False
    return True


def _run(conn):
    context.configure(connection=conn, target_metadata=target_metadata, include_object=include_object,
                      render_as_batch=conn.dialect.name == "sqlite", compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


run_online()
