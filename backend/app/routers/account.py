"""The shop's control over its own data: activity log, full export, permanent deletion."""
import csv
import io
import zipfile
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import audit
from ..database import get_db
from ..models import (AuditLog, Business, Customer, Expense, Membership, OnlineOrder, OnlineOrderItem, Payment,
                      Product, Purchase, PurchaseItem, Sale, SaleItem, ShopSite, SmsLog, Supplier, User)
from ..schemas import AuditOut, TokenOut
from ..security import Ctx, current_user, verify_password
from .auth import default_membership, issue

router = APIRouter(tags=["account"])


def _owner(ctx: Ctx):
    if ctx.role != "owner":
        raise HTTPException(403, "Only the shop owner can do this")


@router.get("/audit", response_model=list[AuditOut])
def activity_log(limit: int = 100, before_id: int | None = None,
                 ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    _owner(ctx)
    stmt = select(AuditLog).where(AuditLog.business_id == ctx.business_id)
    if before_id:
        stmt = stmt.where(AuditLog.id < before_id)
    return db.scalars(stmt.order_by(AuditLog.id.desc()).limit(min(limit, 500))).all()


# ---------------- export ----------------
EXPORT = [  # (file, table, parent table for child rows or None)
    ("products", Product, None), ("customers", Customer, None), ("suppliers", Supplier, None),
    ("sales", Sale, None), ("sale_items", SaleItem, Sale), ("purchases", Purchase, None),
    ("purchase_items", PurchaseItem, Purchase), ("expenses", Expense, None), ("payments", Payment, None),
    ("online_orders", OnlineOrder, None), ("online_order_items", OnlineOrderItem, OnlineOrder),
    ("sms_log", SmsLog, None), ("activity_log", AuditLog, None),
]
CHILD_FK = {SaleItem: SaleItem.sale_id, PurchaseItem: PurchaseItem.purchase_id, OnlineOrderItem: OnlineOrderItem.order_id}


@router.get("/export")
def export_data(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Everything this shop has, as CSV files (open in Excel; Bangla shows correctly) in one zip."""
    _owner(ctx)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, model, parent in EXPORT:
            cols = [c for c in model.__table__.columns]
            if parent is None:
                stmt = select(*cols).where(model.business_id == ctx.business_id).order_by(model.id)
            else:
                stmt = (select(*cols).join(parent, parent.id == CHILD_FK[model])
                        .where(parent.business_id == ctx.business_id).order_by(model.id))
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow([c.name for c in cols])
            for row in db.execute(stmt):
                w.writerow(["" if v is None else v for v in row])
            z.writestr(f"{name}.csv", "﻿" + out.getvalue())  # BOM so Excel reads UTF-8 Bangla
        biz = ctx.business
        z.writestr("shop.txt", f"{biz.name}\n{biz.address or ''}\nplan: {biz.plan}\nexported: {date.today()}\n")
    audit.record(db, ctx, "data.export")
    fname = f"hisab-khata-shop{ctx.business_id}-{date.today()}.zip"
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


# ---------------- delete shop ----------------
class DeleteShopIn(BaseModel):
    confirm_name: str
    password: str


class DeleteShopOut(BaseModel):
    deleted: bool
    account_deleted: bool
    next: TokenOut | None = None  # signed in to another of the owner's shops, if any


def _delete_or_detach(db: Session, u: User) -> bool:
    """Delete an account that no longer belongs to any shop. If other shops' records still point at it
    (e.g. sales they made while staff elsewhere), keep the row but detach it; it can no longer log in."""
    sp = db.begin_nested()
    try:
        db.delete(u)
        db.flush()
        sp.commit()
        return True
    except Exception:
        sp.rollback()
        db.refresh(u)
        u.business_id = None
        return False


@router.post("/shop/delete", response_model=DeleteShopOut)
def delete_shop(data: DeleteShopIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Permanently delete this shop and all its data. Backups expire within 30 days."""
    _owner(ctx)
    if data.confirm_name.strip() != ctx.business.name.strip():
        raise HTTPException(400, "Type the shop name exactly to confirm")
    if not verify_password(data.password, ctx.user.password_hash):
        raise HTTPException(400, "Password is wrong")
    bid = ctx.business_id
    owner_id = ctx.id

    def kids(child, fk, parent):
        db.execute(delete(child).where(fk.in_(select(parent.id).where(parent.business_id == bid))))

    kids(OnlineOrderItem, OnlineOrderItem.order_id, OnlineOrder)
    kids(SaleItem, SaleItem.sale_id, Sale)
    kids(PurchaseItem, PurchaseItem.purchase_id, Purchase)
    for model in (OnlineOrder, Sale, Purchase, Payment, Expense, SmsLog, Customer, Supplier, Product, AuditLog):
        db.execute(delete(model).where(model.business_id == bid))
    db.execute(delete(ShopSite).where(ShopSite.business_id == bid))
    member_ids = db.scalars(select(Membership.user_id).where(Membership.business_id == bid)).all()
    db.execute(delete(Membership).where(Membership.business_id == bid))

    # people who belonged to this shop: point them at another shop they have, or delete the account
    owner_deleted = False
    for uid in set(member_ids):
        u = db.get(User, uid)
        other = db.scalar(select(Membership).where(Membership.user_id == uid).order_by(Membership.id))
        if other:
            u.business_id = other.business_id
            continue
        owner_deleted |= _delete_or_detach(db, u) and uid == owner_id
    # people removed from this shop earlier whose default shop was still this one
    for u in db.scalars(select(User).where(User.business_id == bid)).all():
        other = db.scalar(select(Membership).where(Membership.user_id == u.id).order_by(Membership.id))
        if other:
            u.business_id = other.business_id
        else:
            _delete_or_detach(db, u)
    db.flush()  # write the new default shops before the shop row goes
    db.execute(delete(Business).where(Business.id == bid))
    db.commit()

    nxt = None
    if not owner_deleted:
        owner = db.get(User, owner_id)
        m = owner and default_membership(db, owner)
        if m:
            nxt = issue(db, owner, m)
    return DeleteShopOut(deleted=True, account_deleted=owner_deleted, next=nxt)
