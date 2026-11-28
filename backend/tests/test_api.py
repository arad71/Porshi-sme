import os
import tempfile

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_db.name}"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def make_client(phone="01711000001"):
    c = TestClient(app)
    c.__enter__()
    r = c.post("/api/auth/register", json={
        "business_name": "রহিম হার্ডওয়্যার", "name": "Rahim", "phone": phone, "password": "secret123"})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return c


def test_full_flow():
    c = make_client()
    # login with +880 format works
    assert c.post("/api/auth/login", json={"phone": "+8801711000001", "password": "secret123"}).status_code == 200

    p = c.post("/api/products", json={"name": "রড ১০মিমি", "unit": "kg", "cost_price": 90,
                                      "sale_price": 100, "stock_qty": 50, "low_stock_threshold": 10}).json()
    cust = c.post("/api/customers", json={"name": "Karim", "phone": "01800000000"}).json()

    # credit sale: 45 kg, discount 50, pays 3000 -> due 1450
    r = c.post("/api/sales", json={"customer_id": cust["id"], "discount": 50, "paid": 3000,
                                   "items": [{"product_id": p["id"], "qty": 45}]})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["invoice_no"] == "INV-000001"
    assert float(s["total"]) == 4450 and float(s["due"]) == 1450

    assert float(c.get(f"/api/customers/{cust['id']}").json()["balance"]) == 1450
    assert float(c.get("/api/products").json()[0]["stock_qty"]) == 5

    # baki collection
    c.post(f"/api/customers/{cust['id']}/payments", json={"amount": 450, "method": "bkash"})
    assert float(c.get(f"/api/customers/{cust['id']}").json()["balance"]) == 1000

    # purchase restocks
    sup = c.post("/api/suppliers", json={"name": "Dhaka Steel"}).json()
    r = c.post("/api/purchases", json={"supplier_id": sup["id"], "paid": 0,
                                       "items": [{"product_id": p["id"], "qty": 100, "price": 92}]})
    assert r.status_code == 200, r.text
    assert float(c.get(f"/api/suppliers/{sup['id']}").json()["balance"]) == 9200

    c.post("/api/expenses", json={"category": "electricity", "amount": 800})

    d = c.get("/api/dashboard").json()
    assert float(d["today_sales"]) == 4450
    assert float(d["today_collected"]) == 3450
    assert float(d["receivables"]) == 1000
    assert float(d["payables"]) == 9200
    assert float(d["today_expenses"]) == 800
    assert float(d["month_gross_profit"]) == 4450 - 45 * 90
    assert d["low_stock_count"] == 0
    assert len(d["last_7_days"]) == 7


def test_rules_and_isolation():
    a = make_client("01711000002")
    b = make_client("01711000003")
    p = a.post("/api/products", json={"name": "Bulb", "sale_price": 120}).json()
    # cash sale without customer must be fully paid
    r = a.post("/api/sales", json={"paid": 50, "items": [{"product_id": p["id"], "qty": 1}]})
    assert r.status_code == 400
    # other business cannot see or sell this product
    assert b.get("/api/products").json() == []
    assert b.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 1}]}).status_code == 400
    assert a.get("/api/products").status_code == 200
    assert TestClient(app).get("/api/products").status_code == 401


def test_offline_sync_is_idempotent():
    c = make_client("01711000004")
    p = c.post("/api/products", json={"name": "Fan", "sale_price": 2500, "stock_qty": 10}).json()
    body = {"client_ref": "dev1-abc-001", "sale_date": "2026-11-20",
            "items": [{"product_id": p["id"], "qty": 2}]}
    first = c.post("/api/sales", json=body).json()
    again = c.post("/api/sales", json=body).json()  # retry after a dropped connection
    assert first["id"] == again["id"]
    assert first["sale_date"] == "2026-11-20"
    assert len(c.get("/api/sales").json()) == 1
    assert float(c.get("/api/products").json()[0]["stock_qty"]) == 8


def test_sale_includes_customer_for_memo():
    c = make_client("01711000005")
    p = c.post("/api/products", json={"name": "Shirt", "sale_price": 500}).json()
    cu = c.post("/api/customers", json={"name": "Salma", "phone": "01911111111", "opening_balance": 200}).json()
    s = c.post("/api/sales", json={"customer_id": cu["id"], "paid": 300,
                                   "items": [{"product_id": p["id"], "qty": 1}]}).json()
    got = c.get(f"/api/sales/{s['id']}").json()
    assert got["customer"]["name"] == "Salma" and float(got["customer"]["balance"]) == 400


def test_sms_reminders():
    c = make_client("01711000006")
    a = c.post("/api/customers", json={"name": "A", "phone": "01711222333", "opening_balance": 1500}).json()
    c.post("/api/customers", json={"name": "B", "phone": "123", "opening_balance": 100})    # bad number
    c.post("/api/customers", json={"name": "C", "phone": "01811222333", "opening_balance": 0})  # no due
    r = c.post("/api/customers/remind-all").json()
    assert r["sent"] == 1 and r["skipped"] == 1  # C excluded (no balance), B skipped (bad number)
    logs = c.get("/api/sms/logs").json()
    assert "৳১,৫০০" in logs[0]["message"]
    # throttled within 24h
    r2 = c.post(f"/api/customers/{a['id']}/remind").json()
    assert r2["sent"] == 0 and "24h" in r2["detail"][0]
    q = c.get("/api/sms/quota").json()
    assert q["used"] == 1 and q["remaining"] == q["monthly"] - 1


def _auth(c, token):
    c.headers["Authorization"] = f"Bearer {token}"


def test_one_user_many_shops():
    c = make_client("01711000010")
    me = c.get("/api/auth/me").json()
    shop_a = me["business"]["id"]
    assert [s["id"] for s in me["shops"]] == [shop_a]
    c.post("/api/products", json={"name": "Rod", "sale_price": 100})

    # open a second shop: becomes active, starts empty
    r = c.post("/api/auth/shops", json={"business_name": "রহিম ফার্মেসি", "business_type": "pharmacy"}).json()
    _auth(c, r["access_token"])
    shop_b = r["user"]["business"]["id"]
    assert shop_b != shop_a and len(r["user"]["shops"]) == 2 and r["user"]["role"] == "owner"
    assert c.get("/api/products").json() == []
    c.post("/api/products", json={"name": "Napa", "sale_price": 12})
    # invoice numbers are per shop
    p = c.get("/api/products").json()[0]
    assert c.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 1}]}).json()["invoice_no"] == "INV-000001"

    # switch back: shop A's data only
    r = c.post("/api/auth/switch", json={"business_id": shop_a}).json()
    _auth(c, r["access_token"])
    assert [x["name"] for x in c.get("/api/products").json()] == ["Rod"]

    # next login opens the last used shop (A)
    r = c.post("/api/auth/login", json={"phone": "01711000010", "password": "secret123"}).json()
    assert r["user"]["business"]["id"] == shop_a

    # can't switch into someone else's shop
    other = make_client("01711000011")
    foreign = other.get("/api/auth/me").json()["business"]["id"]
    assert c.post("/api/auth/switch", json={"business_id": foreign}).status_code == 403
    # a token for my shop can't be reused to reach another shop's product
    their = other.post("/api/products", json={"name": "Secret", "sale_price": 1}).json()
    assert c.put(f"/api/products/{their['id']}", json={"name": "x"}).status_code == 404


def test_staff_across_shops():
    owner = make_client("01711000020")
    # brand-new staff member
    r = owner.post("/api/auth/staff", json={"name": "Jamal", "phone": "01722000001", "password": "jamal123"})
    assert r.status_code == 200, r.text
    # someone who already owns a shop becomes staff here too; their password is untouched
    other = make_client("01711000021")
    r = owner.post("/api/auth/staff", json={"name": "ignored", "phone": "01711000021"})
    assert r.status_code == 200 and r.json()["name"] != "ignored"
    assert owner.post("/api/auth/staff", json={"name": "x", "phone": "01711000021"}).status_code == 400

    login = TestClient(app).post("/api/auth/login", json={"phone": "01711000021", "password": "secret123"}).json()
    assert len(login["user"]["shops"]) == 2
    assert sorted(s["role"] for s in login["user"]["shops"]) == ["owner", "staff"]

    members = owner.get("/api/auth/members").json()
    assert {m["role"] for m in members} == {"owner", "staff"} and len(members) == 3

    # staff can sell but can't manage staff
    s = TestClient(app)
    s.__enter__()
    _auth(s, s.post("/api/auth/login", json={"phone": "01722000001", "password": "jamal123"}).json()["access_token"])
    assert s.get("/api/products").status_code == 200
    assert s.post("/api/auth/staff", json={"name": "y", "phone": "01722000009", "password": "abcdef"}).status_code == 403

    # removing staff revokes their existing token immediately
    jamal = next(m for m in members if m["phone"] == "01722000001")
    assert owner.delete(f"/api/auth/members/{jamal['user_id']}").status_code == 204
    assert s.get("/api/products").status_code == 401
    me = owner.get("/api/auth/me").json()
    assert owner.delete(f"/api/auth/members/{me['id']}").status_code == 400


def test_backfill_existing_accounts():
    """Accounts created before multi-shop support get a membership on startup."""
    from app.database import SessionLocal
    from app.migrations import backfill_memberships
    from app.models import Business, Membership, User
    from app.security import hash_password
    with SessionLocal() as db:
        b = Business(name="Old shop")
        db.add(b); db.flush()
        u = User(business_id=b.id, name="Old", phone="01799000001", password_hash=hash_password("oldpass1"), role="owner")
        db.add(u); db.commit()
        assert backfill_memberships(db) >= 1
        assert backfill_memberships(db) == 0  # idempotent
        assert db.query(Membership).filter_by(user_id=u.id, business_id=b.id, role="owner").count() == 1
    r = TestClient(app).post("/api/auth/login", json={"phone": "01799000001", "password": "oldpass1"})
    assert r.status_code == 200 and r.json()["user"]["shops"][0]["name"] == "Old shop"


# ---------------- shop websites & online orders ----------------
def _site(c, **kw):
    body = {"slug": "rahim-hardware", "about": "সব ধরনের ইলেকট্রিক মাল", "phone": "01711000030",
            "whatsapp": "01711000030", "hours": "সকাল ৯টা – রাত ১০টা", "color": "blue"} | kw
    return c.put("/api/site", json=body)


def test_shop_website_and_orders():
    from app.config import settings
    settings.main_domain = "dokan.porshi.tech"
    from app.routers import storefront
    storefront._hits.clear()

    c = make_client("01711000030")
    bulb = c.post("/api/products", json={"name": "এলইডি বাল্ব", "sale_price": 150, "stock_qty": 20}).json()
    hidden = c.post("/api/products", json={"name": "Internal", "sale_price": 1, "stock_qty": 5, "show_online": False}).json()
    empty = c.post("/api/products", json={"name": "সিমেন্ট", "sale_price": 550, "stock_qty": 0}).json()

    assert c.get("/api/site").json() is None
    assert c.get("/api/site/slug-check?slug=Rahim Hardware").json()["slug"] == "rahim-hardware"
    assert _site(c, slug="www").status_code == 400                      # reserved
    assert _site(c, slug="ab").status_code == 422                       # too short
    assert _site(c, custom_domain="x.dokan.porshi.tech").status_code == 400
    r = _site(c, custom_domain="https://WWW.RahimHardware.com/shop")
    assert r.status_code == 200, r.text
    site = r.json()
    assert site["url"] == "https://rahim-hardware.dokan.porshi.tech"
    assert site["custom_domain"] == "rahimhardware.com"

    other = make_client("01711000031")
    assert other.get("/api/site/slug-check?slug=rahim-hardware").json()["available"] is False
    assert _site(other).status_code == 400

    pub = TestClient(app)
    # the same shop is reachable three ways
    for host in ("rahim-hardware.dokan.porshi.tech", "rahimhardware.com", "www.rahimhardware.com", "RahimHardware.com:443"):
        page = pub.get("/_site/", headers={"host": host})
        assert page.status_code == 200 and "এলইডি বাল্ব" in page.text, host
        assert "Internal" not in page.text and "স্টকে নেই" in page.text
    assert pub.get("/s/rahim-hardware/").status_code == 200
    assert pub.get("/_site/", headers={"host": "nobody.dokan.porshi.tech"}).status_code == 404
    assert "<script>alert" not in pub.get("/s/rahim-hardware/?q=<script>alert(1)</script>").text  # escaped

    # Caddy certificate check: only real shop hostnames
    assert pub.get("/api/public/tls-check?domain=rahim-hardware.dokan.porshi.tech").status_code == 200
    assert pub.get("/api/public/tls-check?domain=rahimhardware.com").status_code == 200
    assert pub.get("/api/public/tls-check?domain=www.rahimhardware.com").status_code == 200
    assert pub.get("/api/public/tls-check?domain=evil.example.com").status_code == 404

    # ordering: price always from server
    order = {"customer_name": "সালমা", "phone": "+8801911223344", "address": "থানাপাড়া",
             "items": [{"product_id": bulb["id"], "qty": 2}, {"product_id": bulb["id"], "qty": 1}]}
    r = pub.post("/s/rahim-hardware/order", json=order)
    assert r.status_code == 200, r.text
    assert r.json()["order_no"] == 1 and float(r.json()["total"]) == 450
    bad = [
        order | {"phone": "0123456789"},
        order | {"items": [{"product_id": hidden["id"], "qty": 1}]},
        order | {"items": [{"product_id": empty["id"], "qty": 1}]},
    ]
    for b in bad:
        assert pub.post("/s/rahim-hardware/order", json=b).status_code == 400
    other_p = other.post("/api/products", json={"name": "X", "sale_price": 1, "stock_qty": 1}).json()
    assert pub.post("/s/rahim-hardware/order", json=order | {"items": [{"product_id": other_p["id"], "qty": 1}]}).status_code == 400
    # honeypot: looks fine to the bot, nothing stored
    assert pub.post("/s/rahim-hardware/order", json=order | {"website": "http://spam"}).json()["order_no"] == 0

    # shop sees the order
    assert c.get("/api/dashboard").json()["new_orders"] == 1
    orders = c.get("/api/orders").json()
    assert len(orders) == 1 and orders[0]["phone"] == "01911223344" and len(orders[0]["items"]) == 1
    assert float(orders[0]["items"][0]["qty"]) == 3
    assert other.get("/api/orders").json() == []
    oid = orders[0]["id"]
    assert c.post(f"/api/orders/{oid}/status", json={"status": "accepted"}).json()["status"] == "accepted"

    # turn it into a sale
    s = c.post("/api/sales", json={"order_id": oid, "items": [{"product_id": bulb["id"], "qty": 3}]})
    assert s.status_code == 200, s.text
    o = c.get(f"/api/orders/{oid}").json()
    assert o["status"] == "completed" and o["sale_id"] == s.json()["id"]
    assert c.post("/api/sales", json={"order_id": oid, "items": [{"product_id": bulb["id"], "qty": 1}]}).status_code == 400
    assert c.get("/api/dashboard").json()["new_orders"] == 0

    # rate limit per IP
    for i in range(10):
        last = pub.post("/s/rahim-hardware/order", json=order | {"items": [{"product_id": bulb["id"], "qty": 1}]})
    assert last.status_code == 429

    # orders off / site off
    _site(c, accept_orders=False)
    assert pub.post("/s/rahim-hardware/order", json=order).status_code == 400
    assert "কার্টে নিন" not in pub.get("/s/rahim-hardware/").text
    _site(c, enabled=False)
    assert pub.get("/s/rahim-hardware/").status_code == 404
    assert pub.get("/api/public/tls-check?domain=rahim-hardware.dokan.porshi.tech").status_code == 404


def test_staff_cannot_change_website():
    owner = make_client("01711000040")
    owner.post("/api/auth/staff", json={"name": "S", "phone": "01722000040", "password": "staff123"})
    s = TestClient(app)
    tok = s.post("/api/auth/login", json={"phone": "01722000040", "password": "staff123"}).json()["access_token"]
    s.headers["Authorization"] = f"Bearer {tok}"
    assert _site(s, slug="staff-shop").status_code == 403
    assert s.get("/api/orders").status_code == 200  # but can handle orders


def test_add_column_to_existing_database():
    """A database made before show_online existed gets the column added on startup."""
    import sqlalchemy as sa
    from app.migrations import ensure_columns
    eng = sa.create_engine("sqlite://")
    with eng.begin() as conn:
        conn.execute(sa.text("CREATE TABLE products (id INTEGER PRIMARY KEY, name VARCHAR)"))
        conn.execute(sa.text("INSERT INTO products (name) VALUES ('old')"))
    assert ensure_columns(eng) == ["products.show_online"]
    assert ensure_columns(eng) == []
    with eng.begin() as conn:
        assert conn.execute(sa.text("SELECT show_online FROM products")).scalar() in (1, True)
