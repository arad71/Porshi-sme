from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Business, User
from ..schemas import LoginIn, RegisterIn, StaffIn, TokenOut, UserOut
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def normalize_phone(phone: str) -> str:
    """Accept 01XXXXXXXXX, +8801XXXXXXXXX, 8801XXXXXXXXX -> 01XXXXXXXXX."""
    p = "".join(ch for ch in phone if ch.isdigit())
    if p.startswith("880"):
        p = p[2:]
    return p


@router.post("/register", response_model=TokenOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    phone = normalize_phone(data.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(400, "Phone already registered")
    biz = Business(name=data.business_name, business_type=data.business_type, address=data.address)
    db.add(biz)
    db.flush()
    user = User(business_id=biz.id, name=data.name, phone=phone,
                password_hash=hash_password(data.password), role="owner")
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == normalize_phone(data.phone)))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong phone or password")
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/staff", response_model=UserOut)
def add_staff(data: StaffIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "owner":
        raise HTTPException(403, "Only the owner can add staff")
    phone = normalize_phone(data.phone)
    if db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(400, "Phone already registered")
    staff = User(business_id=user.business_id, name=data.name, phone=phone,
                 password_hash=hash_password(data.password), role="staff")
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff
