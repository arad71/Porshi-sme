from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, SessionLocal, engine
from .migrations import backfill_memberships, ensure_columns
from .routers import auth, dashboard, products, site_admin, sms, storefront, transactions
from .routers.parties import customers_router, suppliers_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # MVP: create tables on boot. Switch to Alembic migrations before the first real customer.
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    with SessionLocal() as db:
        backfill_memberships(db)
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
          transactions.router, dashboard.router, sms.router, site_admin.router):
    app.include_router(r, prefix="/api")
app.include_router(storefront.router)  # public shop websites (no /api prefix)


@app.get("/api/health")
def health():
    return {"ok": True}
