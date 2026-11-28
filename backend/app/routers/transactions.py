"""Sales (invoices), purchases and expenses. Sales/purchases update stock and party balances atomically."""
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import audit
from ..database import get_db
from ..models import Business, Customer, Expense, OnlineOrder, Product, Purchase, PurchaseItem, Sale, SaleItem, Supplier
from ..schemas import ExpenseIn, ExpenseOut, PurchaseIn, PurchaseOut, SaleIn, SaleOut
from ..security import Ctx, current_user

router = APIRouter(tags=["transactions"])
TWO = Decimal("0.01")


def _product(db: Session, user: Ctx, pid: int) -> Product:
    p = db.get(Product, pid, with_for_update=True)
    if not p or p.business_id != user.business_id:
        raise HTTPException(400, f"Unknown product {pid}")
    return p


def _party(db: Session, model, user: Ctx, pid: int | None):
    if pid is None:
        return None
    obj = db.get(model, pid, with_for_update=True)
    if not obj or obj.business_id != user.business_id:
        raise HTTPException(400, f"Unknown {model.__tablename__[:-1]} {pid}")
    return obj


# ---------------- sales ----------------
@router.post("/sales", response_model=SaleOut)
def create_sale(data: SaleIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    if data.client_ref:
        existing = db.scalar(select(Sale).where(Sale.business_id == user.business_id,
                                                Sale.client_ref == data.client_ref))
        if existing:
            return existing  # already synced; safe to retry
    customer = _party(db, Customer, user, data.customer_id)
    order = None
    if data.order_id is not None:
        order = db.get(OnlineOrder, data.order_id, with_for_update=True)
        if not order or order.business_id != user.business_id:
            raise HTTPException(400, "Unknown online order")
        if order.status == "completed":
            raise HTTPException(400, "This online order was already turned into a sale")
    items, subtotal, cost_total = [], Decimal(0), Decimal(0)
    for line in data.items:
        p = _product(db, user, line.product_id)
        price = line.price if line.price is not None else p.sale_price
        line_total = (price * line.qty).quantize(TWO)
        items.append(SaleItem(product_id=p.id, product_name=p.name, qty=line.qty,
                              unit_price=price, line_total=line_total))
        subtotal += line_total
        cost_total += p.cost_price * line.qty
        p.stock_qty = p.stock_qty - line.qty  # negative stock allowed; shopkeepers often sell before entering purchases

    if data.discount > subtotal:
        raise HTTPException(400, "Discount larger than subtotal")
    total = subtotal - data.discount
    paid = total if data.paid is None else data.paid
    if paid > total:
        raise HTTPException(400, "Paid amount larger than total")
    due = total - paid
    if due > 0 and customer is None:
        raise HTTPException(400, "A customer is required for credit (baki) sales")

    biz = db.get(Business, user.business_id, with_for_update=True)
    biz.invoice_counter += 1
    sale = Sale(business_id=user.business_id, client_ref=data.client_ref, invoice_no=f"INV-{biz.invoice_counter:06d}",
                customer_id=data.customer_id, sale_date=data.sale_date or date.today(),
                subtotal=subtotal, discount=data.discount, total=total, paid=paid, due=due,
                cost_total=cost_total.quantize(TWO), created_by=user.id, items=items)
    if customer and due > 0:
        customer.balance = customer.balance + due
    db.add(sale)
    if order:
        db.flush()
        order.status, order.sale_id = "completed", sale.id
    db.commit()
    db.refresh(sale)
    audit.record(db, user, "sale.create", sale.id, f"{sale.invoice_no} ৳{sale.total} due ৳{sale.due}"
                 + (f" (online order #{order.order_no})" if order else ""))
    return sale


@router.get("/sales", response_model=list[SaleOut])
def list_sales(start: date | None = None, end: date | None = None, customer_id: int | None = None,
               limit: int = 100, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Sale).options(selectinload(Sale.items)).where(Sale.business_id == user.business_id)
    if start:
        stmt = stmt.where(Sale.sale_date >= start)
    if end:
        stmt = stmt.where(Sale.sale_date <= end)
    if customer_id:
        stmt = stmt.where(Sale.customer_id == customer_id)
    return db.scalars(stmt.order_by(Sale.id.desc()).limit(min(limit, 500))).all()


@router.get("/sales/{sale_id}", response_model=SaleOut)
def get_sale(sale_id: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(Sale, sale_id)
    if not s or s.business_id != user.business_id:
        raise HTTPException(404, "Sale not found")
    return s


# ---------------- purchases ----------------
@router.post("/purchases", response_model=PurchaseOut)
def create_purchase(data: PurchaseIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    supplier = _party(db, Supplier, user, data.supplier_id)
    items, total = [], Decimal(0)
    for line in data.items:
        p = _product(db, user, line.product_id)
        cost = line.price if line.price is not None else p.cost_price
        line_total = (cost * line.qty).quantize(TWO)
        items.append(PurchaseItem(product_id=p.id, product_name=p.name, qty=line.qty,
                                  unit_cost=cost, line_total=line_total))
        total += line_total
        p.stock_qty = p.stock_qty + line.qty
        p.cost_price = cost  # last purchase price becomes current cost
    paid = total if data.paid is None else data.paid
    if paid > total:
        raise HTTPException(400, "Paid amount larger than total")
    due = total - paid
    if due > 0 and supplier is None:
        raise HTTPException(400, "A supplier is required for credit purchases")
    purchase = Purchase(business_id=user.business_id, supplier_id=data.supplier_id,
                        purchase_date=data.purchase_date or date.today(),
                        total=total, paid=paid, due=due, items=items)
    if supplier and due > 0:
        supplier.balance = supplier.balance + due
    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    audit.record(db, user, "purchase.create", purchase.id, f"৳{purchase.total} due ৳{purchase.due}")
    return purchase


@router.get("/purchases", response_model=list[PurchaseOut])
def list_purchases(limit: int = 100, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    stmt = (select(Purchase).options(selectinload(Purchase.items))
            .where(Purchase.business_id == user.business_id)
            .order_by(Purchase.id.desc()).limit(min(limit, 500)))
    return db.scalars(stmt).all()


# ---------------- expenses ----------------
@router.post("/expenses", response_model=ExpenseOut)
def create_expense(data: ExpenseIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    e = Expense(business_id=user.business_id, category=data.category, amount=data.amount,
                note=data.note, expense_date=data.expense_date or date.today())
    db.add(e)
    db.commit()
    db.refresh(e)
    audit.record(db, user, "expense.create", e.id, f"{e.category} ৳{e.amount}")
    return e


@router.get("/expenses", response_model=list[ExpenseOut])
def list_expenses(start: date | None = None, end: date | None = None, limit: int = 200,
                  user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Expense).where(Expense.business_id == user.business_id)
    if start:
        stmt = stmt.where(Expense.expense_date >= start)
    if end:
        stmt = stmt.where(Expense.expense_date <= end)
    return db.scalars(stmt.order_by(Expense.expense_date.desc(), Expense.id.desc()).limit(min(limit, 500))).all()


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    e = db.get(Expense, expense_id)
    if not e or e.business_id != user.business_id:
        raise HTTPException(404, "Expense not found")
    detail = f"{e.category} ৳{e.amount} {e.expense_date}"
    db.delete(e)
    db.commit()
    audit.record(db, user, "expense.delete", expense_id, detail)
