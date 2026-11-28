"""Platform admin API (/api/admin). Only platform admins create shops, edit shop details/plan,
suspend shops and choose owners. Admins see shop details and members, never sales/customers."""
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit, ratelimit
from ..database import get_db
from ..models import AdminAudit, Business, Membership, PlatformAdmin, ShopSite, User
from ..security import create_admin_token, current_admin, hash_password, verify_password
from .auth import normalize_phone

router = APIRouter(prefix="/admin", tags=["platform admin"])
PLANS = ("basic", "business", "pro")
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o/1/l/i: easy to read out over the phone


def temp_password() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def log(db: Session, admin: PlatformAdmin, action: str, business_id: int | None = None, detail: str = "") -> None:
    db.add(AdminAudit(admin_id=admin.id, admin_name=admin.name, action=action, business_id=business_id,
                      detail=detail[:500] or None, ip=audit.client_ip.get()))
    db.commit()


# ---------------- schemas ----------------
class AdminLoginIn(BaseModel):
    phone: str
    password: str


class PersonIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=10, max_length=20)
    password: str | None = Field(default=None, min_length=6)  # empty: a temporary password is generated


class ShopCreateIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=200)
    business_type: str = "retail"
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=20)
    plan: str = "basic"
    notes: str | None = Field(default=None, max_length=1000)
    owner: PersonIn


class ShopUpdateIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=200)
    business_type: str = "retail"
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=20)
    plan: str = "basic"
    notes: str | None = Field(default=None, max_length=1000)
    active: bool = True


class MemberRow(BaseModel):
    user_id: int
    name: str
    phone: str
    role: str
    must_change_password: bool


class ShopRow(BaseModel):
    id: int
    name: str
    business_type: str
    address: str | None
    phone: str | None
    plan: str
    active: bool
    notes: str | None
    created_at: str
    website: str | None
    owners: list[MemberRow]
    staff_count: int


class ShopDetail(ShopRow):
    members: list[MemberRow]


class PersonResult(BaseModel):
    user_id: int
    name: str
    phone: str
    existing_account: bool
    temporary_password: str | None = None  # shown once; give it to the person


class ShopCreated(BaseModel):
    shop: ShopDetail
    owner: PersonResult


# ---------------- helpers ----------------
def _members(db: Session, bid: int) -> list[MemberRow]:
    rows = db.execute(select(Membership, User).join(User, User.id == Membership.user_id)
                      .where(Membership.business_id == bid).order_by(Membership.role.desc(), Membership.id)).all()
    return [MemberRow(user_id=u.id, name=u.name, phone=u.phone, role=m.role,
                      must_change_password=bool(u.must_change_password)) for m, u in rows]


def _row(db: Session, b: Business, detail: bool = False):
    members = _members(db, b.id)
    site = db.get(ShopSite, b.id)
    data = dict(id=b.id, name=b.name, business_type=b.business_type, address=b.address, phone=b.phone,
                plan=b.plan, active=b.active, notes=b.notes, created_at=str(b.created_at)[:16],
                website=site.slug if site else None,
                owners=[m for m in members if m.role == "owner"],
                staff_count=sum(1 for m in members if m.role != "owner"))
    return ShopDetail(**data, members=members) if detail else ShopRow(**data)


def _shop(db: Session, bid: int) -> Business:
    b = db.get(Business, bid)
    if not b:
        raise HTTPException(404, "Shop not found")
    return b


def _person(db: Session, p: PersonIn, default_business_id: int) -> tuple[User, PersonResult]:
    """Find the account for this phone, or create it (with the given or a temporary password)."""
    phone = normalize_phone(p.phone)
    if not (len(phone) == 11 and phone.startswith("01")):
        raise HTTPException(400, "Enter a Bangladeshi mobile number like 01XXXXXXXXX")
    user = db.scalar(select(User).where(User.phone == phone))
    if user:
        return user, PersonResult(user_id=user.id, name=user.name, phone=user.phone, existing_account=True)
    pw = p.password or temp_password()
    user = User(business_id=default_business_id, name=p.name.strip(), phone=phone, password_hash=hash_password(pw),
                role="owner", must_change_password=True)
    db.add(user)
    db.flush()
    # the admin knows this password either way, so the person must choose their own at first login;
    # only a generated one is sent back (once) — a typed one is never echoed
    return user, PersonResult(user_id=user.id, name=user.name, phone=user.phone, existing_account=False,
                              temporary_password=None if p.password else pw)


# ---------------- auth ----------------
@router.post("/login")
def admin_login(data: AdminLoginIn, req: Request, db: Session = Depends(get_db)):
    phone = normalize_phone(data.phone)
    k_phone, k_ip = f"admin:{phone}", f"adminip:{audit.ip_from(req)}"
    window = timedelta(minutes=15)
    if ratelimit.count(db, k_phone, window) >= 5 or ratelimit.count(db, k_ip, window) >= 20:
        raise HTTPException(429, "Too many attempts. Please wait 15 minutes and try again.")
    admin = db.scalar(select(PlatformAdmin).where(PlatformAdmin.phone == phone))
    if not admin or not admin.active or not verify_password(data.password, admin.password_hash):
        ratelimit.hit(db, k_phone)
        ratelimit.hit(db, k_ip)
        raise HTTPException(401, "Wrong phone or password")
    ratelimit.clear(db, k_phone)
    log(db, admin, "admin.login")
    return {"access_token": create_admin_token(admin), "admin": {"id": admin.id, "name": admin.name, "phone": admin.phone}}


@router.get("/me")
def admin_me(admin: PlatformAdmin = Depends(current_admin)):
    return {"id": admin.id, "name": admin.name, "phone": admin.phone}


# ---------------- shops ----------------
@router.get("/shops", response_model=list[ShopRow])
def list_shops(q: str | None = None, status: str | None = None, limit: int = 200,
               admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    stmt = select(Business)
    if q:
        like = f"%{q.strip()}%"
        owner_match = select(Membership.business_id).join(User, User.id == Membership.user_id).where(
            or_(User.phone.ilike(like), User.name.ilike(like)))
        stmt = stmt.where(or_(Business.name.ilike(like), Business.address.ilike(like), Business.phone.ilike(like),
                              Business.id.in_(owner_match)))
    if status == "active":
        stmt = stmt.where(Business.active.is_(True))
    elif status == "suspended":
        stmt = stmt.where(Business.active.is_(False))
    return [_row(db, b) for b in db.scalars(stmt.order_by(Business.id.desc()).limit(min(limit, 1000)))]


@router.get("/stats")
def stats(admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    by_plan = dict(db.execute(select(Business.plan, func.count()).where(Business.active.is_(True))
                              .group_by(Business.plan)).all())
    return {"shops": db.scalar(select(func.count()).select_from(Business)) or 0,
            "active": sum(by_plan.values()), "by_plan": by_plan,
            "users": db.scalar(select(func.count()).select_from(User)) or 0}


@router.post("/shops", response_model=ShopCreated)
def create_shop(data: ShopCreateIn, admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    if data.plan not in PLANS:
        raise HTTPException(400, "Unknown plan")
    b = Business(name=data.business_name.strip(), business_type=data.business_type, address=data.address,
                 phone=data.phone, plan=data.plan, notes=data.notes, active=True)
    db.add(b)
    db.flush()
    user, result = _person(db, data.owner, b.id)
    db.add(Membership(user_id=user.id, business_id=b.id, role="owner"))
    db.commit()
    log(db, admin, "shop.create", b.id, f"{b.name} plan={b.plan} owner={user.phone}"
        + (" (new account)" if not result.existing_account else " (existing account)"))
    return ShopCreated(shop=_row(db, b, detail=True), owner=result)


@router.get("/shops/{bid}", response_model=ShopDetail)
def get_shop(bid: int, admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    return _row(db, _shop(db, bid), detail=True)


@router.put("/shops/{bid}", response_model=ShopDetail)
def update_shop(bid: int, data: ShopUpdateIn, admin: PlatformAdmin = Depends(current_admin),
                db: Session = Depends(get_db)):
    if data.plan not in PLANS:
        raise HTTPException(400, "Unknown plan")
    b = _shop(db, bid)
    before = f"{b.name}|{b.plan}|{'on' if b.active else 'suspended'}"
    b.name, b.business_type, b.address, b.phone = data.business_name.strip(), data.business_type, data.address, data.phone
    b.plan, b.notes, b.active = data.plan, data.notes, data.active
    db.commit()
    after = f"{b.name}|{b.plan}|{'on' if b.active else 'suspended'}"
    log(db, admin, "shop.update", b.id, f"{before} -> {after}")
    return _row(db, b, detail=True)


# ---------------- owners ----------------
@router.post("/shops/{bid}/owners", response_model=PersonResult)
def add_owner(bid: int, data: PersonIn, admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    """Make someone an owner of this shop: a new account, an existing account, or a current staff member."""
    b = _shop(db, bid)
    user, result = _person(db, data, b.id)
    m = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.business_id == bid))
    if m and m.role == "owner":
        raise HTTPException(400, "Already an owner of this shop")
    if m:
        m.role = "owner"
        action = "owner.promote"
    else:
        db.add(Membership(user_id=user.id, business_id=bid, role="owner"))
        action = "owner.add"
    db.commit()
    log(db, admin, action, bid, f"{user.name} {user.phone}")
    return result


@router.delete("/shops/{bid}/owners/{user_id}", status_code=204)
def remove_owner(bid: int, user_id: int, keep_as_staff: bool = False,
                 admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    m = db.scalar(select(Membership).where(Membership.user_id == user_id, Membership.business_id == bid,
                                           Membership.role == "owner"))
    if not m:
        raise HTTPException(404, "Not an owner of this shop")
    owners = db.scalar(select(func.count()).select_from(Membership).where(
        Membership.business_id == bid, Membership.role == "owner")) or 0
    if owners <= 1:
        raise HTTPException(400, "A shop needs at least one owner. Add the new owner first.")
    who = f"{m.user.name} {m.user.phone}"
    if keep_as_staff:
        m.role = "staff"
    else:
        db.delete(m)
    db.commit()
    log(db, admin, "owner.demote" if keep_as_staff else "owner.remove", bid, who)


@router.post("/users/{user_id}/reset-password", response_model=PersonResult)
def reset_user_password(user_id: int, admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    """For a locked-out shop user: new temporary password, all their sessions end, must change at next login."""
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    pw = temp_password()
    u.password_hash = hash_password(pw)
    u.must_change_password = True
    u.token_version = (u.token_version or 0) + 1
    db.commit()
    ratelimit.clear(db, f"login:{u.phone}")
    log(db, admin, "user.reset_password", u.business_id, f"{u.name} {u.phone}")
    return PersonResult(user_id=u.id, name=u.name, phone=u.phone, existing_account=True, temporary_password=pw)


@router.get("/audit")
def admin_audit(limit: int = 200, business_id: int | None = None,
                admin: PlatformAdmin = Depends(current_admin), db: Session = Depends(get_db)):
    stmt = select(AdminAudit)
    if business_id:
        stmt = stmt.where(AdminAudit.business_id == business_id)
    rows = db.scalars(stmt.order_by(AdminAudit.id.desc()).limit(min(limit, 1000))).all()
    return [{"id": r.id, "admin": r.admin_name, "action": r.action, "business_id": r.business_id,
             "detail": r.detail, "ip": r.ip, "created_at": str(r.created_at)[:19]} for r in rows]
