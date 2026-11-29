from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .audit import client_ip, ip_from

from .config import settings
from . import migrate
from .routers import account, admin, auth, dashboard, products, site_admin, sms, storefront, transactions
from .routers.parties import customers_router, suppliers_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Development / tests: migrate on start. In docker the migration runs first, as the DB owner,
    # and the API runs as a restricted role (AUTO_MIGRATE=false).
    if settings.auto_migrate:
        migrate.run()
    yield


app = FastAPI(title="Kushtia SME API", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, products.router, customers_router, suppliers_router,
          transactions.router, dashboard.router, sms.router, site_admin.router, account.router, admin.router):
    app.include_router(r, prefix="/api")
app.include_router(storefront.router)  # public shop websites (no /api prefix)


@app.middleware("http")
async def remember_client_ip(request: Request, call_next):
    token = client_ip.set(ip_from(request))
    try:
        return await call_next(request)
    finally:
        client_ip.reset(token)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/public/config")
def public_config(request: Request):
    """What the app should offer before login. When opened on a shop's own address
    (<slug>.<domain> or the shop's domain), also which shop that is, for a shop-branded login."""
    from .database import SessionLocal
    from .sites import COLORS, find_by_host

    shop = None
    with SessionLocal() as db:
        site = find_by_host(db, request.headers.get("host", ""))
        if site and site.enabled and site.business.active:
            shop = {"id": site.business_id, "name": site.business.name,
                    "color": COLORS.get(site.color, COLORS["teal"])}
    return {"self_signup": settings.allow_self_signup, "main_domain": settings.main_domain, "shop": shop}
