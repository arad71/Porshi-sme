from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..database import get_db
from ..models import Product
from ..schemas import ProductIn, ProductOut, StockAdjustIn
from ..security import Ctx, current_user

router = APIRouter(prefix="/products", tags=["products"])


def get_owned(db: Session, user: Ctx, product_id: int) -> Product:
    p = db.get(Product, product_id)
    if not p or p.business_id != user.business_id:
        raise HTTPException(404, "Product not found")
    return p


@router.get("", response_model=list[ProductOut])
def list_products(q: str | None = None, low_stock: bool = False,
                  user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.business_id == user.business_id, Product.active.is_(True))
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%") | Product.sku.ilike(f"%{q}%"))
    if low_stock:
        stmt = stmt.where(Product.stock_qty <= Product.low_stock_threshold)
    return db.scalars(stmt.order_by(Product.name)).all()


@router.post("", response_model=ProductOut)
def create_product(data: ProductIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    p = Product(business_id=user.business_id, **data.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    audit.record(db, user, "product.create", p.id, f"{p.name} ৳{p.sale_price} stock {p.stock_qty}")
    return p


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductIn,
                   user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    before = f"৳{p.sale_price}/{p.cost_price}"
    for k, v in data.model_dump(exclude={"stock_qty"}).items():
        setattr(p, k, v)  # stock changes go through sales/purchases/adjust
    db.commit()
    db.refresh(p)
    audit.record(db, user, "product.update", p.id, f"{p.name} price {before} -> ৳{p.sale_price}/{p.cost_price}")
    return p


@router.post("/{product_id}/adjust", response_model=ProductOut)
def adjust_stock(product_id: int, data: StockAdjustIn,
                 user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    p.stock_qty = p.stock_qty + data.delta
    db.commit()
    db.refresh(p)
    audit.record(db, user, "stock.adjust", p.id, f"{p.name} {data.delta:+} -> {p.stock_qty} {data.reason or ''}")
    return p


@router.delete("/{product_id}", status_code=204)
def archive_product(product_id: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    p.active = False  # soft delete keeps invoice history intact
    db.commit()
    audit.record(db, user, "product.delete", p.id, p.name)
