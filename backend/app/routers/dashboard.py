from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Customer, Expense, OnlineOrder, Payment, Product, Sale, SaleItem, Supplier
from ..schemas import DashboardOut, DayPoint, TopProduct
from ..security import Ctx, current_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _sum(db: Session, col, *where) -> Decimal:
    return Decimal(db.scalar(select(func.coalesce(func.sum(col), 0)).where(*where)) or 0)


@router.get("", response_model=DashboardOut)
def dashboard(user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    bid = user.business_id
    today = date.today()
    month_start = today.replace(day=1)
    week_start = today - timedelta(days=6)

    today_sales = _sum(db, Sale.total, Sale.business_id == bid, Sale.sale_date == today)
    today_expenses = _sum(db, Expense.amount, Expense.business_id == bid, Expense.expense_date == today)
    # cash in today = cash portion of today's sales + baki collected today
    today_collected = _sum(db, Sale.paid, Sale.business_id == bid, Sale.sale_date == today) + _sum(
        db, Payment.amount, Payment.business_id == bid, Payment.party_type == "customer",
        Payment.payment_date == today)

    month_sales = _sum(db, Sale.total, Sale.business_id == bid, Sale.sale_date >= month_start)
    month_cost = _sum(db, Sale.cost_total, Sale.business_id == bid, Sale.sale_date >= month_start)
    month_expenses = _sum(db, Expense.amount, Expense.business_id == bid, Expense.expense_date >= month_start)

    receivables = _sum(db, Customer.balance, Customer.business_id == bid, Customer.balance > 0)
    payables = _sum(db, Supplier.balance, Supplier.business_id == bid, Supplier.balance > 0)
    low_stock = db.scalar(select(func.count()).select_from(Product).where(
        Product.business_id == bid, Product.active.is_(True),
        Product.stock_qty <= Product.low_stock_threshold)) or 0

    rows = db.execute(select(Sale.sale_date, func.sum(Sale.total)).where(
        Sale.business_id == bid, Sale.sale_date >= week_start).group_by(Sale.sale_date)).all()
    by_day = {d: Decimal(v) for d, v in rows}
    last_7 = [DayPoint(day=week_start + timedelta(days=i),
                       sales=by_day.get(week_start + timedelta(days=i), Decimal(0))) for i in range(7)]

    top = db.execute(
        select(SaleItem.product_id, SaleItem.product_name,
               func.sum(SaleItem.qty).label("qty"), func.sum(SaleItem.line_total).label("rev"))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(Sale.business_id == bid, Sale.sale_date >= month_start)
        .group_by(SaleItem.product_id, SaleItem.product_name)
        .order_by(func.sum(SaleItem.line_total).desc()).limit(5)).all()

    return DashboardOut(
        today_sales=today_sales, today_expenses=today_expenses, today_collected=today_collected,
        month_sales=month_sales, month_expenses=month_expenses,
        month_gross_profit=month_sales - month_cost,
        receivables=receivables, payables=payables, low_stock_count=low_stock,
        new_orders=db.scalar(select(func.count()).select_from(OnlineOrder).where(
            OnlineOrder.business_id == bid, OnlineOrder.status == "new")) or 0,
        last_7_days=last_7,
        top_products=[TopProduct(product_id=r[0], name=r[1], qty=Decimal(r[2]), revenue=Decimal(r[3])) for r in top],
    )
