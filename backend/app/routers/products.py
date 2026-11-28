from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product, User
from ..schemas import ProductIn, ProductOut, StockAdjustIn
from ..security import current_user

router = APIRouter(prefix="/products", tags=["products"])


def get_owned(db: Session, user: User, product_id: int) -> Product:
    p = db.get(Product, product_id)
    if not p or p.business_id != user.business_id:
        raise HTTPException(404, "Product not found")
    return p


@router.get("", response_model=list[ProductOut])
def list_products(q: str | None = None, low_stock: bool = False,
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.business_id == user.business_id, Product.active.is_(True))
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%") | Product.sku.ilike(f"%{q}%"))
    if low_stock:
        stmt = stmt.where(Product.stock_qty <= Product.low_stock_threshold)
    return db.scalars(stmt.order_by(Product.name)).all()


@router.post("", response_model=ProductOut)
def create_product(data: ProductIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = Product(business_id=user.business_id, **data.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductIn,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    for k, v in data.model_dump(exclude={"stock_qty"}).items():
        setattr(p, k, v)  # stock changes go through sales/purchases/adjust
    db.commit()
    db.refresh(p)
    return p


@router.post("/{product_id}/adjust", response_model=ProductOut)
def adjust_stock(product_id: int, data: StockAdjustIn,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    p.stock_qty = p.stock_qty + data.delta
    db.commit()
    db.refresh(p)
    return p


@router.delete("/{product_id}", status_code=204)
def archive_product(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_owned(db, user, product_id)
    p.active = False  # soft delete keeps invoice history intact
    db.commit()
