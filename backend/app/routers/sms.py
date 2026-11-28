from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, sms
from ..database import get_db
from ..models import Customer, SmsLog
from ..schemas import SmsLogOut, SmsResult
from ..security import Ctx, current_user

router = APIRouter(tags=["sms"])
THROTTLE = timedelta(hours=24)  # never remind the same customer twice in a day


def _used_this_month(db: Session, business_id: int) -> int:
    start = datetime.combine(date.today().replace(day=1), datetime.min.time())
    return db.scalar(select(func.count()).select_from(SmsLog).where(
        SmsLog.business_id == business_id, SmsLog.status == "sent", SmsLog.created_at >= start)) or 0


def _remind(db: Session, user: Ctx, customers: list[Customer]) -> SmsResult:
    biz = user.business
    remaining = sms.plan_quota(biz.plan) - _used_this_month(db, biz.id)
    gw = sms.gateway()
    since = datetime.now() - THROTTLE
    sent = skipped = failed = 0
    detail: list[str] = []
    for c in customers:
        if c.balance <= 0:
            skipped += 1; detail.append(f"{c.name}: no due"); continue
        if not sms.valid_bd_mobile(c.phone):
            skipped += 1; detail.append(f"{c.name}: no valid mobile"); continue
        recent = db.scalar(select(SmsLog.id).where(
            SmsLog.customer_id == c.id, SmsLog.status == "sent", SmsLog.created_at >= since).limit(1))
        if recent:
            skipped += 1; detail.append(f"{c.name}: reminded in last 24h"); continue
        if remaining <= 0:
            skipped += 1; detail.append(f"{c.name}: monthly SMS quota used"); continue
        text = sms.reminder_text(c.name, biz.name, user.phone, c.balance)
        res = gw.send(c.phone, text)
        db.add(SmsLog(business_id=biz.id, customer_id=c.id, phone=c.phone, message=text,
                      status="sent" if res.ok else "failed", provider_response=res.response))
        db.commit()  # commit per message so a crash mid-batch can't cause re-sends
        if res.ok:
            sent += 1; remaining -= 1
        else:
            failed += 1; detail.append(f"{c.name}: gateway error")
    if sent or failed:
        audit.record(db, user, "sms.reminder", None, f"sent {sent}, failed {failed}")
    return SmsResult(sent=sent, skipped=skipped, failed=failed, remaining_quota=max(0, remaining), detail=detail)


@router.post("/customers/{customer_id}/remind", response_model=SmsResult)
def remind_one(customer_id: int, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Customer, customer_id)
    if not c or c.business_id != user.business_id:
        raise HTTPException(404, "Customer not found")
    return _remind(db, user, [c])


@router.post("/customers/remind-all", response_model=SmsResult)
def remind_all(user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    customers = db.scalars(select(Customer).where(
        Customer.business_id == user.business_id, Customer.balance > 0).order_by(Customer.balance.desc())).all()
    return _remind(db, user, list(customers))


@router.get("/sms/logs", response_model=list[SmsLogOut])
def logs(limit: int = 100, user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(SmsLog).where(SmsLog.business_id == user.business_id)
                      .order_by(SmsLog.id.desc()).limit(min(limit, 500))).all()


@router.get("/sms/quota")
def quota(user: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    total = sms.plan_quota(user.business.plan)
    used = _used_this_month(db, user.business_id)
    return {"plan": user.business.plan, "monthly": total, "used": used, "remaining": max(0, total - used)}
