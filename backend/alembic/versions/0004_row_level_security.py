"""row-level security: the database itself keeps shops apart

The API connects as `sme_app`, a role that is NOT the table owner and cannot bypass row-level
security. Each transaction sets `app.business_id` (see app/database.py). Policies below only let
that role see or write rows of that one shop. If the setting is missing, it sees nothing.
The owner account (`sme`) used for migrations and backups is unaffected.

PostgreSQL only (SQLite, used in development, has no row-level security).

Revision ID: 0004
Revises: 0003
"""
from alembic import op

from app.config import settings

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

APP_ROLE = "sme_app"
TENANT = "NULLIF(current_setting('app.business_id', true), '')::int"
TENANT_TABLES = ["products", "customers", "suppliers", "sales", "purchases", "expenses", "payments",
                 "sms_logs", "online_orders", "audit_log"]
# child tables have no business_id; they follow their parent row (which is itself protected)
CHILD_TABLES = {"sale_items": ("sales", "sale_id"), "purchase_items": ("purchases", "purchase_id"),
                "online_order_items": ("online_orders", "order_id")}


def _literal(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    if not settings.app_db_password:
        raise RuntimeError("APP_DB_PASSWORD is not set; deploy.sh adds it to .env")

    op.execute(f"""DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN CREATE ROLE {APP_ROLE}; END IF;
    END $$""")
    op.execute(f"ALTER ROLE {APP_ROLE} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS "
               f"PASSWORD {_literal(settings.app_db_password)}")
    op.execute(f"DO $$ BEGIN EXECUTE format('GRANT CONNECT ON DATABASE %I TO {APP_ROLE}', current_database()); END $$")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE}")
    op.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {APP_ROLE}")
    op.execute(f"REVOKE ALL ON alembic_version FROM {APP_ROLE}")
    # tables created by future migrations (run as the owner) are usable by the app role too
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APP_ROLE}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {APP_ROLE}")

    for t in TENANT_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t}")
        op.execute(f"CREATE POLICY tenant_isolation ON {t} TO {APP_ROLE} "
                   f"USING (business_id = {TENANT}) WITH CHECK (business_id = {TENANT})")
    for child, (parent, fk) in CHILD_TABLES.items():
        cond = f"EXISTS (SELECT 1 FROM {parent} p WHERE p.id = {child}.{fk})"
        op.execute(f"ALTER TABLE {child} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {child}")
        op.execute(f"CREATE POLICY tenant_isolation ON {child} TO {APP_ROLE} USING ({cond}) WITH CHECK ({cond})")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for t in TENANT_TABLES + list(CHILD_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t}")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
