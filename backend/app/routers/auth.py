import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import audit, ratelimit, sms
from ..ratelimit import _now as utcnow
from ..config import settings
from ..database import get_db
from ..models import Business, Membership, PasswordReset, User
from ..schemas import (BusinessOut, ForgotIn, LoginIn, MemberOut, PasswordChangeIn, RegisterIn, ResetIn, ShopIn,
                       ShopOut, StaffIn, SwitchIn, TokenOut, UserOut)
from ..security import Ctx, create_token, current_user, hash_password, membership, verify_password

# login: 5 wrong passwords per phone / 30 per IP in 15 minutes; reset codes: 3 per phone / 10 per IP per hour
LOGIN_WINDOW, LOGIN_PER_PHONE, LOGIN_PER_IP = timedelta(minutes=15), 5, 30
RESET_WINDOW, RESET_PER_PHONE, RESET_PER_IP = timedelta(hours=1), 3, 10
CODE_TTL, CODE_TRIES = timedelta(minutes=10), 5
TOO_MANY = "Too many attempts. Please wait 15 minutes and try again."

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
        must_change_password=bool(user.must_change_password),
        business=BusinessOut.model_validate(m.business),
        shops=[ShopOut(id=x.business.id, name=x.business.name, business_type=x.business.business_type,
                       address=x.business.address, plan=x.business.plan, role=x.role,
                       active=x.business.active) for x in ms],
    )


def issue(db: Session, user: User, m: Membership) -> TokenOut:
    if user.business_id != m.business_id:  # remember as default shop for next login
        user.business_id = m.business_id
        db.commit()
    return TokenOut(access_token=create_token(user.id, m.business_id, user.token_version or 0),
                    user=user_out(db, user, m))


def new_shop(db: Session, user: User, data: ShopIn | RegisterIn) -> Membership:
    biz = Business(name=data.business_name, business_type=data.business_type, address=data.address)
    db.add(biz)
    db.flush()
    m = Membership(user_id=user.id, business_id=biz.id, role="owner")
    db.add(m)
    db.flush()
    return m


def _self_signup_only():
    if not settings.allow_self_signup:
        raise HTTPException(403, "New shops are set up by Hisab Khata. Please contact us.")


@router.post("/register", response_model=TokenOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    _self_signup_only()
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


def default_membership(db: Session, user: User) -> Membership | None:
    """Last used shop if still active, else the first active one, else any (login then says suspended)."""
    m = membership(db, user.id, user.business_id) if user.business_id else None
    if m and m.business.active:
        return m
    ms = db.scalars(select(Membership).where(Membership.user_id == user.id).order_by(Membership.id)).all()
    return next((x for x in ms if x.business.active), m or (ms[0] if ms else None))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, req: Request, db: Session = Depends(get_db)):
    phone = normalize_phone(data.phone)
    k_phone, k_ip = f"login:{phone}", f"loginip:{audit.ip_from(req)}"
    if (ratelimit.count(db, k_phone, LOGIN_WINDOW) >= LOGIN_PER_PHONE
            or ratelimit.count(db, k_ip, LOGIN_WINDOW) >= LOGIN_PER_IP):
        raise HTTPException(429, TOO_MANY)
    user = db.scalar(select(User).where(User.phone == phone))
    if not user or not verify_password(data.password, user.password_hash):
        ratelimit.hit(db, k_phone)
        ratelimit.hit(db, k_ip)
        raise HTTPException(401, "Wrong phone or password")
    ratelimit.clear(db, k_phone)
    m = default_membership(db, user)
    if m is not None and not m.business.active:
        raise HTTPException(403, "This shop is suspended. Please contact support.")
    if m is None:
        raise HTTPException(403, "This account has no shop. Ask the shop owner to add you again.")
    return issue(db, user, m)


@router.get("/me", response_model=UserOut)
def me(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(db, ctx.user, membership(db, ctx.id, ctx.business_id))


# ---------------- shops ----------------
@router.post("/shops", response_model=TokenOut)
def create_shop(data: ShopIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Open another shop under the same login; the new shop becomes the active one.
    Only when self sign-up is enabled; otherwise the platform admin creates shops."""
    _self_signup_only()
    m = new_shop(db, ctx.user, data)
    db.commit()
    return issue(db, ctx.user, m)


@router.post("/switch", response_model=TokenOut)
def switch_shop(data: SwitchIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    m = membership(db, ctx.id, data.business_id)
    if m is None:
        raise HTTPException(403, "You don't have access to that shop")
    if not m.business.active:
        raise HTTPException(403, "This shop is suspended. Please contact support.")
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
    audit.record(db, ctx, "staff.add", person.id, f"{person.name} {person.phone}")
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
    who = f"{m.user.name} {m.user.phone}"
    db.delete(m)
    db.commit()
    audit.record(db, ctx, "staff.remove", user_id, who)


# ---------------- passwords ----------------
def _new_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    user.must_change_password = False
    user.token_version = (user.token_version or 0) + 1  # every existing login is signed out
    db.commit()


@router.post("/password", response_model=TokenOut)
def change_password(data: PasswordChangeIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    """Change password while logged in. Other devices are logged out; this one gets a fresh token."""
    if not verify_password(data.current_password, ctx.user.password_hash):
        raise HTTPException(400, "Current password is wrong")
    _new_password(db, ctx.user, data.new_password)
    return issue(db, ctx.user, membership(db, ctx.id, ctx.business_id))


@router.post("/logout-all", status_code=204)
def logout_everywhere(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    ctx.user.token_version = (ctx.user.token_version or 0) + 1
    db.commit()


@router.post("/forgot")
def forgot_password(data: ForgotIn, req: Request, db: Session = Depends(get_db)):
    """Send a 6-digit code by SMS. Same answer whether or not the number has an account."""
    phone = normalize_phone(data.phone)
    k_phone, k_ip = f"reset:{phone}", f"resetip:{audit.ip_from(req)}"
    if (ratelimit.count(db, k_phone, RESET_WINDOW) >= RESET_PER_PHONE
            or ratelimit.count(db, k_ip, RESET_WINDOW) >= RESET_PER_IP):
        raise HTTPException(429, TOO_MANY)
    ratelimit.hit(db, k_phone)
    ratelimit.hit(db, k_ip)
    user = db.scalar(select(User).where(User.phone == phone))
    if user and sms.valid_bd_mobile(phone):
        db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used.is_(False))
                   .values(used=True))
        code = f"{secrets.randbelow(1_000_000):06d}"
        db.add(PasswordReset(user_id=user.id, code_hash=hash_password(code),
                             expires_at=utcnow() + CODE_TTL, attempts=0, used=False))
        db.commit()
        sms.gateway().send(phone, f"হিসাব খাতা পাসওয়ার্ড কোড: {code}। ১০ মিনিট বৈধ। কাউকে বলবেন না।")
    return {"ok": True}


@router.post("/reset", response_model=TokenOut)
def reset_password(data: ResetIn, db: Session = Depends(get_db)):
    bad = HTTPException(400, "Wrong or expired code")
    user = db.scalar(select(User).where(User.phone == normalize_phone(data.phone)))
    if not user:
        raise bad
    pr = db.scalar(select(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used.is_(False))
                   .order_by(PasswordReset.id.desc()))
    if not pr or pr.expires_at < utcnow():
        raise bad
    pr.attempts += 1
    if pr.attempts > CODE_TRIES:
        pr.used = True
        db.commit()
        raise bad
    if not verify_password(data.code.strip(), pr.code_hash):
        db.commit()
        raise bad
    pr.used = True
    _new_password(db, user, data.new_password)
    ratelimit.clear(db, f"login:{user.phone}")
    m = default_membership(db, user)
    if m is None:
        raise HTTPException(403, "This account has no shop.")
    return issue(db, user, m)
