from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db, set_tenant
from .models import Business, Membership, PlatformAdmin, User

bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    return bcrypt.checkpw(pw.encode(), hashed.encode())


def create_token(user_id: int, business_id: int, token_version: int = 0) -> str:
    """The token names the shop it was issued for; switching shop issues a new token.
    tv must match users.token_version, so changing the password logs out every device."""
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    payload = {"typ": "user", "sub": str(user_id), "bid": business_id, "tv": token_version, "exp": exp}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


@dataclass
class Ctx:
    """The logged-in user acting inside one shop. Routers scope every query by business_id."""
    id: int
    name: str
    phone: str
    role: str
    business_id: int
    business: Business
    user: User


def membership(db: Session, user_id: int, business_id: int) -> Membership | None:
    return db.scalar(select(Membership).where(Membership.user_id == user_id,
                                              Membership.business_id == business_id))


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Ctx:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    if payload.get("typ", "user") != "user":  # admin tokens can't act inside shops
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    if int(payload.get("tv", 0)) != (user.token_version or 0):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Logged out (password changed)")
    m = membership(db, user.id, int(payload.get("bid") or user.business_id))
    if m is None:  # removed from this shop since the token was issued
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No access to this shop")
    if not m.business.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This shop is suspended. Please contact support.")
    set_tenant(db, m.business_id)
    return Ctx(id=user.id, name=user.name, phone=user.phone, role=m.role,
               business_id=m.business_id, business=m.business, user=user)


# ---------------- platform admins ----------------
def create_admin_token(admin: PlatformAdmin) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.admin_token_minutes)
    payload = {"typ": "admin", "sub": str(admin.id), "tv": admin.token_version or 0, "exp": exp}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def current_admin(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> PlatformAdmin:
    denied = HTTPException(status.HTTP_401_UNAUTHORIZED, "Admin login required")
    if creds is None:
        raise denied
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        raise denied
    if payload.get("typ") != "admin":  # shop users' tokens never work here
        raise denied
    admin = db.get(PlatformAdmin, int(payload["sub"]))
    if admin is None or not admin.active or int(payload.get("tv", 0)) != (admin.token_version or 0):
        raise denied
    return admin
