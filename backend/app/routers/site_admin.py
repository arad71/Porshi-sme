"""Shop owner side: website settings and incoming online orders."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import audit, sites
from ..config import settings
from ..database import get_db
from ..models import OnlineOrder, ShopSite
from ..schemas import OrderOut, OrderStatusIn, SiteIn, SiteOut
from ..security import Ctx, current_user

router = APIRouter(tags=["website"])


def _out(site: ShopSite) -> SiteOut:
    return SiteOut(
        slug=site.slug, custom_domain=site.custom_domain, enabled=site.enabled, accept_orders=site.accept_orders,
        about=site.about, phone=site.phone, whatsapp=site.whatsapp, hours=site.hours, color=site.color,
        url=sites.site_url(site), custom_url=f"https://{site.custom_domain}" if site.custom_domain else None,
        server_ip_hint=settings.server_ip or None,
    )


@router.get("/site", response_model=SiteOut | None)
def get_site(ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    site = db.get(ShopSite, ctx.business_id)
    return _out(site) if site else None


@router.get("/site/slug-check")
def slug_check(slug: str, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    s = sites.clean_slug(slug)
    problem = sites.slug_problem(s)
    if not problem:
        taken = db.scalar(select(ShopSite).where(ShopSite.slug == s, ShopSite.business_id != ctx.business_id))
        problem = "Already taken by another shop" if taken else None
    return {"slug": s, "available": problem is None, "problem": problem,
            "url": f"https://{s}.{sites.main_domain()}"}


@router.put("/site", response_model=SiteOut)
def save_site(data: SiteIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    if ctx.role != "owner":
        raise HTTPException(403, "Only the shop owner can change the website")
    slug = sites.clean_slug(data.slug)
    if p := sites.slug_problem(slug):
        raise HTTPException(400, p)
    if db.scalar(select(ShopSite).where(ShopSite.slug == slug, ShopSite.business_id != ctx.business_id)):
        raise HTTPException(400, "That web address is already taken by another shop")
    domain = sites.canonical_domain(data.custom_domain) if data.custom_domain else None
    if domain:
        if p := sites.domain_problem(domain):
            raise HTTPException(400, p)
        if db.scalar(select(ShopSite).where(ShopSite.custom_domain == domain, ShopSite.business_id != ctx.business_id)):
            raise HTTPException(400, "That domain is already connected to another shop")
    if data.color not in sites.COLORS:
        raise HTTPException(400, "Unknown colour")

    site = db.get(ShopSite, ctx.business_id) or ShopSite(business_id=ctx.business_id)
    site.slug, site.custom_domain = slug, domain
    for k in ("enabled", "accept_orders", "about", "phone", "whatsapp", "hours", "color"):
        v = getattr(data, k)
        if isinstance(v, str):
            v = v.strip() or None
        setattr(site, k, v)
    db.add(site)
    db.commit()
    db.refresh(site)
    audit.record(db, ctx, "website.update", None, f"{site.slug} {site.custom_domain or ''} on={site.enabled}")
    return _out(site)


# ---------------- orders ----------------
def _order(db: Session, ctx: Ctx, order_id: int) -> OnlineOrder:
    o = db.get(OnlineOrder, order_id)
    if not o or o.business_id != ctx.business_id:
        raise HTTPException(404, "Order not found")
    return o


@router.get("/orders", response_model=list[OrderOut])
def list_orders(status: str | None = None, limit: int = 100,
                ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(OnlineOrder).options(selectinload(OnlineOrder.items)).where(OnlineOrder.business_id == ctx.business_id)
    if status:
        stmt = stmt.where(OnlineOrder.status.in_(status.split(",")))
    return db.scalars(stmt.order_by(OnlineOrder.id.desc()).limit(min(limit, 500))).all()


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    return _order(db, ctx, order_id)


@router.post("/orders/{order_id}/status", response_model=OrderOut)
def set_status(order_id: int, data: OrderStatusIn, ctx: Ctx = Depends(current_user), db: Session = Depends(get_db)):
    o = _order(db, ctx, order_id)
    if o.status == "completed":
        raise HTTPException(400, "Order already turned into a sale")
    o.status = data.status
    db.commit()
    db.refresh(o)
    audit.record(db, ctx, f"order.{data.status}", o.id, f"#{o.order_no} {o.customer_name} ৳{o.total}")
    return o
