from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Business, Membership, User
from ..schemas import (BusinessOut, LoginIn, MemberOut, RegisterIn, ShopIn, ShopOut, StaffIn, SwitchIn,
                       TokenOut, UserOut)
from ..security import Ctx, create_token, current_user, hash_password, membership, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def normalize_phone(phone: str) -> str:
    """Accept 01XXXXXXXXX, +8801XXXXXXXXX, 8801XXXXXXXXX -> 01XXXXXXXXX."""
    p = "".join(ch for ch in phone if ch.isdigit())
    if p.startswith("880"):
        p = p[2:]
    return p


def user_out(db: Session, user: User, m: Membership) -> UserOut:
    ms = db.scalars(select(Membership).where(Membership.user_id == user.id).order_by(Membership.id)).all()
    return UserOut(
        id=user.id, name=user.name, phone=user.phone, role=m.role,
        business=BusinessOut.model_validate(m.business),
        shops=[ShopOut(id=x.business.id, name=x.business.name, business_type=x.business.business_type,
                       address=x.business.address, plan=x.business.plan, role=x.role) for x in ms],
    )


def issue(db: Session, user: User, m: Membership) -> TokenOut:
    if user.business_id != m.business_id:  # remember as default shop for next login
        user.business_id = m.business_id
        db.commit()
    return TokenOut(access_token=create_token(user.id, m.business_id), user=user_out(db, user, m))


def new_shop(db: Session, user: User, data: ShopIn | RegisterIn) -> Membership:
    biz = Business(name=data.business_name, business_type=data.business_type, address=data.address)
    db.add(biz)
    db.flush()
    m = Membership(user_id=user.id, business_id=biz.id, role="owner")
    db.add(m)
    db.flush()
    return m


@router.post("/register", response_model=TokenOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    phone = normalize_phone(data.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(400, "Phone already registered. Log in, then add a new shop from More.")
    biz = Business(name=data.business_name, business_type=data.business_type, address=data.address)
    db.add(biz)
    db.flush()
    user = User(business_id=biz.id, name=data.name, phone=phone,
                password_hash=hash_password(data.password), role="owner")
    db.add(user)
    db.flush()
    m = Membership(user_id=user.id, business_id=biz.id, role="owner")
    db.add(m)
    db.commit()
    return issue(db, user, m)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == normalize_phone(data.phone)))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong phone or password")
    m = membership(db, user.id, user.business_id) or db.scalar(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.id))
    if m is None:
        raise HTTPException(403, "This account has no shop. Ask the shop owner to add you again.")
    return issue(db, user, m)


@router.get("/me", response_model=UserOut)
def me(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(db, ctx.user, membership(db, ctx.id, ctx.business_id))


# ---------------- shops ----------------
@router.post("/shops", response_model=TokenOut)
def create_shop(data: ShopIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Open another shop under the same login; the new shop becomes the active one."""
    m = new_shop(db, ctx.user, data)
    db.commit()
    return issue(db, ctx.user, m)


@router.post("/switch", response_model=TokenOut)
def switch_shop(data: SwitchIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    m = membership(db, ctx.id, data.business_id)
    if m is None:
        raise HTTPException(403, "You don't have access to that shop")
    return issue(db, ctx.user, m)


# ---------------- staff (members of the active shop) ----------------
def _owner(ctx: Ctx):
    if ctx.role != "owner":
        raise HTTPException(403, "Only the shop owner can manage staff")


@router.get("/members", response_model=list[MemberOut])
def list_members(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    ms = db.scalars(select(Membership).where(Membership.business_id == ctx.business_id).order_by(Membership.id)).all()
    return [MemberOut(user_id=m.user.id, name=m.user.name, phone=m.user.phone, role=m.role) for m in ms]


@router.post("/staff", response_model=MemberOut)
def add_staff(data: StaffIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Give someone staff access to the active shop. If their phone already has an account
    (e.g. they own another shop), the existing login is reused and their password is not changed."""
    _owner(ctx)
    phone = normalize_phone(data.phone)
    person = db.scalar(select(User).where(User.phone == phone))
    if person is None:
        if not data.password:
            raise HTTPException(400, "Password required for a new staff account")
        person = User(business_id=ctx.business_id, name=data.name, phone=phone,
                      password_hash=hash_password(data.password), role="staff")
        db.add(person)
        db.flush()
    elif membership(db, person.id, ctx.business_id):
        raise HTTPException(400, "Already has access to this shop")
    db.add(Membership(user_id=person.id, business_id=ctx.business_id, role="staff"))
    db.commit()
    return MemberOut(user_id=person.id, name=person.name, phone=person.phone, role="staff")


@router.delete("/members/{user_id}", status_code=204)
def remove_member(user_id: int, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Take away someone's access to the active shop (their other shops are unaffected)."""
    _owner(ctx)
    if user_id == ctx.id:
        raise HTTPException(400, "You can't remove yourself")
    m = membership(db, user_id, ctx.business_id)
    if m is None:
        raise HTTPException(404, "Not a member of this shop")
    if m.role == "owner":
        raise HTTPException(400, "Can't remove another owner")
    db.delete(m)
    db.commit()
