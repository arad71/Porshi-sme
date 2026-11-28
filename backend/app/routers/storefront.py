"""Public shop websites (no login).

  <slug>.<main domain>/        -> nginx sends to /_site/ with the original Host header
  shop's own domain/            -> same
  <main domain>/s/<slug>/       -> path form, works before any DNS setup
"""
import json
import time
from collections import defaultdict, deque
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import sites, sms
from ..database import get_db, set_tenant
from ..models import Business, OnlineOrder, OnlineOrderItem, Product, ShopSite
from ..schemas import PublicOrderIn

router = APIRouter(include_in_schema=False)
TWO = Decimal("0.01")

jinja = Environment(loader=FileSystemLoader(Path(__file__).parent.parent / "templates"),
                    autoescape=select_autoescape(["html"]))
jinja.filters["bn"] = lambda v: sms.bn_amount(Decimal(v))
UNITS = {"pcs": "পিস", "kg": "কেজি", "litre": "লিটার", "metre": "মিটার", "feet": "ফুট",
         "box": "বক্স", "bag": "ব্যাগ", "dozen": "ডজন"}


# ---------------- simple per-IP rate limit for order spam ----------------
_hits: dict[str, deque] = defaultdict(deque)
ORDER_LIMIT, ORDER_WINDOW = 5, 600  # 5 orders per 10 minutes per IP per shop


def _client_ip(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "?")


def _rate_ok(key: str) -> bool:
    now, q = time.monotonic(), _hits[key]
    while q and now - q[0] > ORDER_WINDOW:
        q.popleft()
    if len(q) >= ORDER_LIMIT:
        return False
    q.append(now)
    return True


# ---------------- rendering ----------------
def _render(name: str, status: int = 200, **ctx) -> HTMLResponse:
    return HTMLResponse(jinja.get_template(name).render(**ctx), status_code=status)


def _not_found() -> HTMLResponse:
    return _render("shop_404.html", status=404, main=f"https://{sites.main_domain()}")


def _live(site: ShopSite | None) -> bool:
    """Website on, and the shop not suspended by the platform admin."""
    return bool(site and site.enabled and site.business.active)


def _shop_page(db: Session, site: ShopSite | None, base: str, q: str | None) -> HTMLResponse:
    if not _live(site):
        return _not_found()
    set_tenant(db, site.business_id)
    biz = db.get(Business, site.business_id)
    stmt = select(Product).where(Product.business_id == biz.id, Product.active.is_(True),
                                 Product.show_online.is_(True))
    if q:
        stmt = stmt.where(Product.name.ilike(f"%{q}%"))
    products = db.scalars(stmt.order_by(Product.name).limit(500)).all()
    wa = sms.to_intl(site.whatsapp) if site.whatsapp else None
    catalog = [{"id": p.id, "name": p.name, "price": float(p.sale_price), "unit": UNITS.get(p.unit, p.unit),
                "stock": p.stock_qty > 0} for p in products]
    catalog_json = json.dumps(catalog, ensure_ascii=False).replace("</", "<\\/")
    return _render("shop.html", site=site, biz=biz, products=products, q=q or "", base=base, units=UNITS,
                   catalog_json=catalog_json, can_order=site.accept_orders,
                   color=sites.COLORS.get(site.color, sites.COLORS["teal"]), whatsapp=wa,
                   main=f"https://{sites.main_domain()}")


def _place_order(db: Session, site: ShopSite | None, data: PublicOrderIn, req: Request) -> dict:
    if not _live(site):
        raise HTTPException(404, "Shop not found")
    if not site.accept_orders:
        raise HTTPException(400, "এই দোকান এখন অনলাইন অর্ডার নিচ্ছে না")
    set_tenant(db, site.business_id)
    if data.website:  # honeypot filled -> bot; pretend success, store nothing
        return {"ok": True, "order_no": 0, "total": "0"}
    if not sms.valid_bd_mobile(data.phone):
        raise HTTPException(400, "সঠিক মোবাইল নম্বর দিন (01XXXXXXXXX)")
    if not _rate_ok(f"{_client_ip(req)}:{site.business_id}"):
        raise HTTPException(429, "অনেকগুলো অর্ডার হয়েছে, কিছুক্ষণ পরে আবার চেষ্টা করুন")

    merged: dict[int, Decimal] = {}
    for line in data.items:
        merged[line.product_id] = merged.get(line.product_id, Decimal(0)) + line.qty
    items, total = [], Decimal(0)
    for pid, qty in merged.items():
        p = db.get(Product, pid)
        if not p or p.business_id != site.business_id or not p.active or not p.show_online:
            raise HTTPException(400, "একটি পণ্য আর পাওয়া যাচ্ছে না, পেজটি রিফ্রেশ করুন")
        if p.stock_qty <= 0:
            raise HTTPException(400, f"{p.name} এখন স্টকে নেই")
        line_total = (p.sale_price * qty).quantize(TWO)  # price always from the server, never the browser
        items.append(OnlineOrderItem(product_id=p.id, product_name=p.name, qty=qty,
                                     unit_price=p.sale_price, line_total=line_total))
        total += line_total

    db.get(Business, site.business_id, with_for_update=True)  # serialise order numbers per shop
    last = db.scalar(select(func.max(OnlineOrder.order_no)).where(OnlineOrder.business_id == site.business_id)) or 0
    order = OnlineOrder(business_id=site.business_id, order_no=last + 1, customer_name=data.customer_name.strip(),
                        phone="0" + sms.to_intl(data.phone)[3:], address=(data.address or "").strip() or None,
                        note=(data.note or "").strip() or None, total=total, items=items)
    db.add(order)
    db.commit()
    return {"ok": True, "order_no": order.order_no, "total": str(total)}


# ---------------- host-based: <slug>.<domain> and custom domains ----------------
@router.get("/_site/", response_class=HTMLResponse)
def host_home(req: Request, q: str | None = None, db: Session = Depends(get_db)):
    return _shop_page(db, sites.find_by_host(db, req.headers.get("host", "")), "", q)


@router.post("/_site/order")
def host_order(data: PublicOrderIn, req: Request, db: Session = Depends(get_db)):
    return _place_order(db, sites.find_by_host(db, req.headers.get("host", "")), data, req)


@router.get("/_site/{rest:path}")
def host_other(rest: str):
    return RedirectResponse("/", status_code=302)


# ---------------- path-based: <main domain>/s/<slug>/ ----------------
@router.get("/s/{slug}")
def path_redirect(slug: str):
    return RedirectResponse(f"/s/{slug}/", status_code=301)


@router.get("/s/{slug}/", response_class=HTMLResponse)
def path_home(slug: str, q: str | None = None, db: Session = Depends(get_db)):
    site = db.scalar(select(ShopSite).where(ShopSite.slug == slug.lower()))
    return _shop_page(db, site, f"/s/{slug.lower()}", q)


@router.post("/s/{slug}/order")
def path_order(slug: str, data: PublicOrderIn, req: Request, db: Session = Depends(get_db)):
    site = db.scalar(select(ShopSite).where(ShopSite.slug == slug.lower()))
    return _place_order(db, site, data, req)


# ---------------- certificate permission for Caddy on-demand TLS ----------------
@router.get("/api/public/tls-check")
def tls_check(domain: str, db: Session = Depends(get_db)):
    """Caddy asks before getting a certificate for an unknown hostname. Only real, enabled shop
    addresses get one, so nobody can make the server request certificates for random names."""
    site = sites.find_by_host(db, domain)
    if _live(site):
        return Response(status_code=200)
    return Response(status_code=404)
