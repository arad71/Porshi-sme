"""Database models. Every business-owned row carries business_id (multi-tenant)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

Money = Numeric(14, 2)
Qty = Numeric(14, 3)


class Business(Base):
    __tablename__ = "businesses"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    business_type: Mapped[str] = mapped_column(String(50), default="retail")
    address: Mapped[str | None] = mapped_column(String(300))
    plan: Mapped[str] = mapped_column(String(20), default="basic")  # basic | business | pro
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")  # False = suspended by platform admin
    phone: Mapped[str | None] = mapped_column(String(20))
    notes: Mapped[str | None] = mapped_column(String(1000))  # platform admin's private notes (billing etc.)
    invoice_counter: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    # the shop opened by default at login (last one used). Access is decided by Membership, not this column.
    # Empty only for an account whose last shop was deleted while other shops still reference it.
    business_id: Mapped[int | None] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="owner")  # legacy; per-shop role lives in Membership
    # bumped on password change/reset: every token issued before is rejected ("log out everywhere")
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # set when a platform admin creates the account or resets its password; cleared on first change
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    business: Mapped[Business] = relationship()


class Membership(Base):
    """Which shops a user can open, and their role in each. One user can own or work in many shops."""
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "business_id", name="uq_membership"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")  # owner | staff
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    business: Mapped[Business] = relationship()
    user: Mapped[User] = relationship()


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    sku: Mapped[str | None] = mapped_column(String(60))
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    cost_price: Mapped[Decimal] = mapped_column(Money, default=0)
    sale_price: Mapped[Decimal] = mapped_column(Money, default=0)
    stock_qty: Mapped[Decimal] = mapped_column(Qty, default=0)
    low_stock_threshold: Mapped[Decimal] = mapped_column(Qty, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    show_online: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")  # listed on shop website


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(300))
    balance: Mapped[Decimal] = mapped_column(Money, default=0)  # amount customer owes (baki)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(300))
    balance: Mapped[Decimal] = mapped_column(Money, default=0)  # amount we owe supplier


class Sale(Base):
    __tablename__ = "sales"
    # client_ref makes offline sync idempotent: re-sending the same queued sale returns the original
    __table_args__ = (UniqueConstraint("business_id", "client_ref", name="uq_sale_client_ref"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    client_ref: Mapped[str | None] = mapped_column(String(40))
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    invoice_no: Mapped[str] = mapped_column(String(30))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    sale_date: Mapped[date] = mapped_column(Date, index=True)
    subtotal: Mapped[Decimal] = mapped_column(Money)
    discount: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money)
    paid: Mapped[Decimal] = mapped_column(Money)
    due: Mapped[Decimal] = mapped_column(Money)
    cost_total: Mapped[Decimal] = mapped_column(Money, default=0)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    items: Mapped[list["SaleItem"]] = relationship(cascade="all, delete-orphan")
    customer: Mapped[Customer | None] = relationship()


class SaleItem(Base):
    __tablename__ = "sale_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    line_total: Mapped[Decimal] = mapped_column(Money)


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))
    purchase_date: Mapped[date] = mapped_column(Date, index=True)
    total: Mapped[Decimal] = mapped_column(Money)
    paid: Mapped[Decimal] = mapped_column(Money)
    due: Mapped[Decimal] = mapped_column(Money)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    items: Mapped[list["PurchaseItem"]] = relationship(cascade="all, delete-orphan")
    supplier: Mapped[Supplier | None] = relationship()


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_cost: Mapped[Decimal] = mapped_column(Money)
    line_total: Mapped[Decimal] = mapped_column(Money)


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    category: Mapped[str] = mapped_column(String(60))
    amount: Mapped[Decimal] = mapped_column(Money)
    note: Mapped[str | None] = mapped_column(String(300))
    expense_date: Mapped[date] = mapped_column(Date, index=True)


class Payment(Base):
    """Money received from a customer (baki collection) or paid to a supplier."""
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    party_type: Mapped[str] = mapped_column(String(10))  # customer | supplier
    party_id: Mapped[int] = mapped_column(Integer, index=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    method: Mapped[str] = mapped_column(String(20), default="cash")  # cash | bkash | nagad | bank
    note: Mapped[str | None] = mapped_column(String(300))
    payment_date: Mapped[date] = mapped_column(Date, index=True)


class SmsLog(Base):
    __tablename__ = "sms_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), index=True)
    phone: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20))  # sent | failed
    provider_response: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class ShopSite(Base):
    """A shop's public website: <slug>.<main domain>, optionally the shop's own domain too."""
    __tablename__ = "shop_sites"
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    custom_domain: Mapped[str | None] = mapped_column(String(253), unique=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    accept_orders: Mapped[bool] = mapped_column(Boolean, default=True)
    about: Mapped[str | None] = mapped_column(String(1000))
    phone: Mapped[str | None] = mapped_column(String(20))
    whatsapp: Mapped[str | None] = mapped_column(String(20))
    hours: Mapped[str | None] = mapped_column(String(120))
    color: Mapped[str] = mapped_column(String(20), default="teal")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    business: Mapped[Business] = relationship()


class OnlineOrder(Base):
    __tablename__ = "online_orders"
    __table_args__ = (UniqueConstraint("business_id", "order_no", name="uq_online_order_no"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    order_no: Mapped[int] = mapped_column(Integer)
    customer_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(300))
    note: Mapped[str | None] = mapped_column(String(500))
    total: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)  # new|accepted|rejected|completed
    sale_id: Mapped[int | None] = mapped_column(ForeignKey("sales.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    items: Mapped[list["OnlineOrderItem"]] = relationship(cascade="all, delete-orphan")


class OnlineOrderItem(Base):
    __tablename__ = "online_order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("online_orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    qty: Mapped[Decimal] = mapped_column(Qty)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    line_total: Mapped[Decimal] = mapped_column(Money)


class LoginAttempt(Base):
    """Failed logins / reset requests, for rate limiting (kept in the DB so limits survive restarts)."""
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80), index=True)  # e.g. "login:01711..." or "ip:1.2.3.4"
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class PasswordReset(Base):
    __tablename__ = "password_resets"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AuditLog(Base):
    """Who did what in a shop. Append-only from the app's point of view."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(Integer)
    user_name: Mapped[str | None] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(40))     # e.g. sale.create, product.update, staff.remove
    entity_id: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(String(500))
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class PlatformAdmin(Base):
    """Operators of the platform (not shop users). Create with: python -m app.admin_cli create"""
    __tablename__ = "platform_admins"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AdminAudit(Base):
    """Every change a platform admin makes."""
    __tablename__ = "admin_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(Integer, index=True)
    admin_name: Mapped[str | None] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(40))
    business_id: Mapped[int | None] = mapped_column(Integer, index=True)
    detail: Mapped[str | None] = mapped_column(String(500))
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
