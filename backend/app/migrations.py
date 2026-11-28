"""Small data fixes run at startup until Alembic is introduced. Each must be safe to run every boot."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Membership, User


def backfill_memberships(db: Session) -> int:
    """Accounts created before multi-shop support: give each user a membership for their shop."""
    have = select(Membership.id).where(Membership.user_id == User.id, Membership.business_id == User.business_id)
    missing = db.scalars(select(User).where(~have.exists())).all()
    for u in missing:
        db.add(Membership(user_id=u.id, business_id=u.business_id, role=u.role or "owner"))
    db.commit()
    return len(missing)
