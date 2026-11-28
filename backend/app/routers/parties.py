"""Customers (receivables / baki) and suppliers (payables)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..database import get_db
from ..models import Customer, Payment, Supplier
from ..schemas import PartyIn, PartyOut, PaymentIn, PaymentOut
from ..security import Ctx, current_user


def build_router(model, party_type: str, prefix: str) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[prefix.strip("/")])

    def owned(db: Session, user: Ctx, pid: int):
        obj = db.get(model, pid)
        if not obj or obj.business_id != user.business_id:
            raise HTTPException(404, f"{party_type.title()} not found")
        return obj

    @router.get("", response_model=list[PartyOut])
    def list_(q: str | None = None, with_balance: bool = False,
              user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        stmt = select(model).where(model.business_id == user.business_id)
        if q:
            stmt = stmt.where(model.name.ilike(f"%{q}%") | model.phone.ilike(f"%{q}%"))
        if with_balance:
            stmt = stmt.where(model.balance > 0)
        return db.scalars(stmt.order_by(model.balance.desc(), model.name)).all()

    @router.post("", response_model=PartyOut)
    def create(data: PartyIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        obj = model(business_id=user.business_id, name=data.name, phone=data.phone,
                    address=data.address, balance=data.opening_balance)
        db.add(obj)
        db.commit()
        db.refresh(obj)
        audit.record(db, user, f"{party_type}.create", obj.id, f"{obj.name} opening due ৳{obj.balance}")
        return obj

    @router.get("/{pid}", response_model=PartyOut)
    def get(pid: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        return owned(db, user, pid)

    @router.put("/{pid}", response_model=PartyOut)
    def update(pid: int, data: PartyIn, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        obj = owned(db, user, pid)
        obj.name, obj.phone, obj.address = data.name, data.phone, data.address
        db.commit()
        db.refresh(obj)
        audit.record(db, user, f"{party_type}.update", obj.id, obj.name)
        return obj

    @router.post("/{pid}/payments", response_model=PaymentOut)
    def record_payment(pid: int, data: PaymentIn,
                       user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        """Customer pays off baki, or we pay a supplier. Reduces the outstanding balance."""
        obj = owned(db, user, pid)
        pay = Payment(business_id=user.business_id, party_type=party_type, party_id=obj.id,
                      amount=data.amount, method=data.method, note=data.note,
                      payment_date=data.payment_date or date.today())
        obj.balance = obj.balance - data.amount
        db.add(pay)
        db.commit()
        db.refresh(pay)
        audit.record(db, user, f"payment.{party_type}", obj.id, f"{obj.name} ৳{pay.amount} {pay.method}")
        return pay

    @router.get("/{pid}/payments", response_model=list[PaymentOut])
    def list_payments(pid: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
        owned(db, user, pid)
        return db.scalars(select(Payment).where(
            Payment.business_id == user.business_id, Payment.party_type == party_type,
            Payment.party_id == pid).order_by(Payment.payment_date.desc(), Payment.id.desc())).all()

    return router


customers_router = build_router(Customer, "customer", "/customers")
suppliers_router = build_router(Supplier, "supplier", "/suppliers")
