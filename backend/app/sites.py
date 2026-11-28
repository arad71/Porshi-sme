"""Shop website helpers: address rules and finding the shop for an incoming hostname."""
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import ShopSite

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$")
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
RESERVED = {
    "www", "api", "app", "admin", "dokan", "mail", "smtp", "ftp", "s", "static", "assets", "downloads",
    "porshi", "help", "support", "status", "blog", "shop", "shops", "store", "test", "dev", "staging",
}
COLORS = {
    "teal": "#0F766E", "blue": "#1D4ED8", "green": "#15803D", "red": "#B91C1C",
    "purple": "#7E22CE", "orange": "#C2410C", "pink": "#BE185D", "slate": "#334155",
}


def main_domain() -> str:
    return settings.main_domain.lower().strip(".")


def clean_slug(s: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]", "-", s.strip().lower())).strip("-")


def slug_problem(slug: str) -> str | None:
    if not SLUG_RE.match(slug):
        return "Use 3–40 English letters, numbers or hyphens (e.g. rahim-hardware)"
    if slug in RESERVED:
        return "That name is reserved, please choose another"
    return None


def clean_domain(d: str) -> str:
    d = d.strip().lower()
    return re.sub(r"^[a-z]+://", "", d).split("/")[0].split(":")[0].strip(".")


def canonical_domain(d: str) -> str:
    """Store shop domains without www.; both example.com and www.example.com reach the shop."""
    d = clean_domain(d)
    return d[4:] if d.startswith("www.") else d


def domain_problem(d: str) -> str | None:
    if not HOST_RE.match(d):
        return "Enter a domain like rahimhardware.com"
    md = main_domain()
    if d == md or d.endswith("." + md):
        return f"Use the free {md} address instead, or a domain you own"
    return None


def site_url(site: ShopSite) -> str:
    return f"https://{site.slug}.{main_domain()}"


def find_by_host(db: Session, host: str) -> ShopSite | None:
    host = clean_domain(host or "")
    md = main_domain()
    if host.endswith("." + md):
        sub = host[: -len(md) - 1]
        if sub.startswith("www."):
            sub = sub[4:]
        return db.scalar(select(ShopSite).where(ShopSite.slug == sub))
    if host.startswith("www."):
        host = host[4:]
    return db.scalar(select(ShopSite).where(func.lower(ShopSite.custom_domain) == host))
