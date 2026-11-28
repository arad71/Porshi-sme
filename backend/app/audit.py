"""Audit log: who did what in a shop. Shown to owners (More → Activity log)."""
from contextvars import ContextVar

from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog

client_ip: ContextVar[str | None] = ContextVar("client_ip", default=None)


def ip_from(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (req.client.host if req.client else "?"))[:64]


def record(db: Session, ctx, action: str, entity_id: int | None = None, detail: str | None = None) -> None:
    """Add one audit entry for the current shop and commit it."""
    db.add(AuditLog(business_id=ctx.business_id, user_id=ctx.id, user_name=ctx.name, action=action,
                    entity_id=entity_id, detail=(detail or "")[:500] or None, ip=client_ip.get()))
    db.commit()
