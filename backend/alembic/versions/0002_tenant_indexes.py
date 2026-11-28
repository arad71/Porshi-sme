"""indexes matching how the app queries: always one shop, usually a date range

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# (index name, table, columns)
INDEXES = [
    ("ix_sales_biz_date", "sales", ["business_id", "sale_date"]),
    ("ix_sales_biz_customer", "sales", ["business_id", "customer_id"]),
    ("ix_purchases_biz_date", "purchases", ["business_id", "purchase_date"]),
    ("ix_expenses_biz_date", "expenses", ["business_id", "expense_date"]),
    ("ix_payments_biz_party", "payments", ["business_id", "party_type", "party_id"]),
    ("ix_payments_biz_date", "payments", ["business_id", "payment_date"]),
    ("ix_products_biz_name", "products", ["business_id", "name"]),
    ("ix_customers_biz_name", "customers", ["business_id", "name"]),
    ("ix_suppliers_biz_name", "suppliers", ["business_id", "name"]),
    ("ix_online_orders_biz_status", "online_orders", ["business_id", "status"]),
    ("ix_sms_logs_biz_created", "sms_logs", ["business_id", "created_at"]),
    ("ix_sale_items_product", "sale_items", ["product_id"]),
]


def upgrade() -> None:
    for name, table, cols in INDEXES:
        op.create_index(name, table, cols, if_not_exists=True)


def downgrade() -> None:
    for name, table, _ in INDEXES:
        op.drop_index(name, table_name=table, if_exists=True)
