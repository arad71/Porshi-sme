from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class RegisterIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=200)
    business_type: str = "retail"
    address: str | None = None
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=6)


class LoginIn(BaseModel):
    phone: str
    password: str


class BusinessOut(ORM):
    id: int
    name: str
    business_type: str
    address: str | None
    plan: str


class ShopOut(BaseModel):
    id: int
    name: str
    business_type: str
    address: str | None
    plan: str
    role: str  # this user's role in the shop
    active: bool = True


class UserOut(BaseModel):
    id: int
    name: str
    phone: str
    role: str               # role in the active shop
    must_change_password: bool = False
    business: BusinessOut   # active shop
    shops: list[ShopOut]    # every shop this user can open


class TokenOut(BaseModel):
    access_token: str
    user: UserOut


class ShopIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=200)
    business_type: str = "retail"
    address: str | None = None


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6)


class ForgotIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)


class ResetIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    code: str = Field(min_length=4, max_length=10)
    new_password: str = Field(min_length=6)


class AuditOut(ORM):
    id: int
    user_name: str | None
    action: str
    entity_id: int | None
    detail: str | None
    ip: str | None
    created_at: datetime


class SwitchIn(BaseModel):
    business_id: int


class StaffIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=20)
    password: str | None = Field(default=None, min_length=6)  # only needed if the phone is new


class MemberOut(BaseModel):
    user_id: int
    name: str
    phone: str
    role: str


# ---------- products ----------
class ProductIn(BaseModel):
    name: str = Field(min_length=1)
    show_online: bool = True
    sku: str | None = None
    unit: str = "pcs"
    cost_price: Decimal = Field(default=Decimal(0), ge=0)
    sale_price: Decimal = Field(default=Decimal(0), ge=0)
    stock_qty: Decimal = Decimal(0)
    low_stock_threshold: Decimal = Field(default=Decimal(0), ge=0)


class ProductOut(ORM):
    id: int
    name: str
    sku: str | None
    unit: str
    cost_price: Decimal
    sale_price: Decimal
    stock_qty: Decimal
    low_stock_threshold: Decimal
    active: bool
    show_online: bool = True


class StockAdjustIn(BaseModel):
    delta: Decimal
    reason: str | None = None


# ---------- parties ----------
class PartyIn(BaseModel):
    name: str = Field(min_length=1)
    phone: str | None = None
    address: str | None = None
    opening_balance: Decimal = Decimal(0)


class PartyOut(ORM):
    id: int
    name: str
    phone: str | None
    address: str | None
    balance: Decimal


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)
    method: str = "cash"
    note: str | None = None
    payment_date: date | None = None


class PaymentOut(ORM):
    id: int
    party_type: str
    party_id: int
    amount: Decimal
    method: str
    note: str | None
    payment_date: date


# ---------- sales ----------
class LineIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)
    price: Decimal | None = Field(default=None, ge=0)  # override; defaults to product price


class SaleIn(BaseModel):
    client_ref: str | None = Field(default=None, max_length=40)
    order_id: int | None = None  # online order this sale fulfils (marked completed)
    customer_id: int | None = None
    items: list[LineIn] = Field(min_length=1)
    discount: Decimal = Field(default=Decimal(0), ge=0)
    paid: Decimal | None = Field(default=None, ge=0)  # None = paid in full
    sale_date: date | None = None


class SaleItemOut(ORM):
    product_id: int
    product_name: str
    qty: Decimal
    unit_price: Decimal
    line_total: Decimal


class SaleCustomer(ORM):
    id: int
    name: str
    phone: str | None
    balance: Decimal


class SaleOut(ORM):
    id: int
    client_ref: str | None = None
    invoice_no: str
    customer_id: int | None
    customer: SaleCustomer | None = None
    sale_date: date
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    paid: Decimal
    due: Decimal
    items: list[SaleItemOut]


# ---------- purchases ----------
class PurchaseIn(BaseModel):
    supplier_id: int | None = None
    items: list[LineIn] = Field(min_length=1)  # price = unit cost
    paid: Decimal | None = Field(default=None, ge=0)
    purchase_date: date | None = None


class PurchaseItemOut(ORM):
    product_id: int
    product_name: str
    qty: Decimal
    unit_cost: Decimal
    line_total: Decimal


class PurchaseOut(ORM):
    id: int
    supplier_id: int | None
    purchase_date: date
    total: Decimal
    paid: Decimal
    due: Decimal
    items: list[PurchaseItemOut]


# ---------- expenses ----------
class ExpenseIn(BaseModel):
    category: str = Field(min_length=1)
    amount: Decimal = Field(gt=0)
    note: str | None = None
    expense_date: date | None = None


class ExpenseOut(ORM):
    id: int
    category: str
    amount: Decimal
    note: str | None
    expense_date: date


# ---------- dashboard ----------
class DayPoint(BaseModel):
    day: date
    sales: Decimal


class TopProduct(BaseModel):
    product_id: int
    name: str
    qty: Decimal
    revenue: Decimal


class DashboardOut(BaseModel):
    today_sales: Decimal
    today_expenses: Decimal
    today_collected: Decimal
    month_sales: Decimal
    month_expenses: Decimal
    month_gross_profit: Decimal
    receivables: Decimal
    payables: Decimal
    low_stock_count: int
    new_orders: int = 0
    last_7_days: list[DayPoint]
    top_products: list[TopProduct]


# ---------- sms ----------
class SmsResult(BaseModel):
    sent: int
    skipped: int
    failed: int
    remaining_quota: int
    detail: list[str] = []


class SmsLogOut(ORM):
    id: int
    customer_id: int | None
    phone: str
    message: str
    status: str
    created_at: datetime


# ---------- shop website ----------
class SiteIn(BaseModel):
    slug: str = Field(min_length=3, max_length=40)
    custom_domain: str | None = Field(default=None, max_length=253)
    enabled: bool = True
    accept_orders: bool = True
    about: str | None = Field(default=None, max_length=1000)
    phone: str | None = Field(default=None, max_length=20)
    whatsapp: str | None = Field(default=None, max_length=20)
    hours: str | None = Field(default=None, max_length=120)
    color: str = "teal"


class SiteOut(SiteIn):
    url: str
    custom_url: str | None
    server_ip_hint: str | None = None


# ---------- online orders ----------
class OrderLineIn(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0, le=10000)


class PublicOrderIn(BaseModel):
    customer_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=20)
    address: str | None = Field(default=None, max_length=300)
    note: str | None = Field(default=None, max_length=500)
    items: list[OrderLineIn] = Field(min_length=1, max_length=50)
    website: str | None = None  # honeypot: real customers never fill this hidden field


class OrderItemOut(ORM):
    product_id: int
    product_name: str
    qty: Decimal
    unit_price: Decimal
    line_total: Decimal


class OrderOut(ORM):
    id: int
    order_no: int
    customer_name: str
    phone: str
    address: str | None
    note: str | None
    total: Decimal
    status: str
    sale_id: int | None
    created_at: datetime
    items: list[OrderItemOut]


class OrderStatusIn(BaseModel):
    status: str = Field(pattern="^(accepted|rejected|new)$")
