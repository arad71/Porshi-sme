import os
import tempfile

# Default: throw-away SQLite. To test like production (PostgreSQL, restricted role, row-level security):
#   TEST_PG_OWNER_URL=postgresql+psycopg://sme@localhost:5433/sme pytest
os.environ.setdefault("ALLOW_SELF_SIGNUP", "true")  # most tests make shops quickly via sign-up
PG_OWNER = os.environ.get("TEST_PG_OWNER_URL")
if PG_OWNER:
    import sqlalchemy as _sa
    _eng = _sa.create_engine(PG_OWNER)
    with _eng.begin() as _c:  # fresh schema every run
        _c.execute(_sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public; GRANT ALL ON SCHEMA public TO public"))
    _eng.dispose()
    os.environ["APP_DB_PASSWORD"] = "test-app-pw"
    os.environ["MIGRATION_DATABASE_URL"] = PG_OWNER
    os.environ["DATABASE_URL"] = _sa.engine.make_url(PG_OWNER).set(username="sme_app", password="test-app-pw") \
        .render_as_string(hide_password=False)
    from app.migrate import run as _migrate
    _migrate(PG_OWNER)
    os.environ["AUTO_MIGRATE"] = "false"
else:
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


def test_row_level_security_blocks_other_shops():
    """PostgreSQL only: even raw SQL with no shop filter can't see another shop's rows."""
    import pytest
    if not PG_OWNER:
        pytest.skip("row-level security needs PostgreSQL (set TEST_PG_OWNER_URL)")
    import sqlalchemy as sa
    from app.database import SessionLocal, set_tenant

    a = make_client("01711000050")
    b = make_client("01711000051")
    a.post("/api/products", json={"name": "A-secret", "sale_price": 1, "stock_qty": 1})
    pb = b.post("/api/products", json={"name": "B-secret", "sale_price": 1, "stock_qty": 1}).json()
    b.post("/api/sales", json={"items": [{"product_id": pb["id"], "qty": 1}]})
    shop_a = a.get("/api/auth/me").json()["business"]["id"]
    shop_b = b.get("/api/auth/me").json()["business"]["id"]

    with SessionLocal() as db:
        assert db.execute(sa.text("SELECT current_user")).scalar() == "sme_app"
        # no shop set: sees nothing at all
        assert db.execute(sa.text("SELECT count(*) FROM products")).scalar() == 0
        assert db.execute(sa.text("SELECT count(*) FROM sale_items")).scalar() == 0
        # shop A: deliberately unfiltered queries still only return A's rows
        set_tenant(db, shop_a)
        names = db.execute(sa.text("SELECT name FROM products")).scalars().all()
        assert "A-secret" in names and "B-secret" not in names
        assert db.execute(sa.text("SELECT count(*) FROM sales")).scalar() == 0
        assert db.execute(sa.text("SELECT count(*) FROM sale_items")).scalar() == 0
        # can't change or delete B's rows either
        assert db.execute(sa.text("UPDATE products SET name='hacked' WHERE id=:i"), {"i": pb["id"]}).rowcount == 0
        assert db.execute(sa.text("DELETE FROM products WHERE id=:i"), {"i": pb["id"]}).rowcount == 0
        # and can't write rows into B
        with pytest.raises(sa.exc.ProgrammingError):
            db.execute(sa.text("INSERT INTO expenses (business_id, category, amount, expense_date) "
                               "VALUES (:b, 'x', 1, CURRENT_DATE)"), {"b": shop_b})
        db.rollback()
        # setting survives commits (applied at every new transaction)
        set_tenant(db, shop_b)
        db.commit()
        assert db.execute(sa.text("SELECT name FROM products")).scalars().all() == ["B-secret"]
    # the setting never leaks to the next request using the same pooled connection
    with SessionLocal() as db:
        assert db.execute(sa.text("SELECT count(*) FROM products")).scalar() == 0
    assert b.get("/api/products").json()[0]["name"] == "B-secret"


# ---------------- account security, audit, export, deletion ----------------
def _login(phone, pw="secret123"):
    return TestClient(app).post("/api/auth/login", json={"phone": phone, "password": pw})


def test_login_rate_limit():
    make_client("01711000060")
    for _ in range(5):
        assert _login("01711000060", "wrong-pass").status_code == 401
    assert _login("01711000060", "wrong-pass").status_code == 429
    assert _login("01711000060").status_code == 429  # even the right password waits out the lock
    assert _login("01711000061", "nope-nope").status_code == 401  # other numbers unaffected


def test_password_reset_and_logout_everywhere(monkeypatch):
    from app import sms
    sent = []

    class Capture:
        def send(self, phone, message):
            sent.append((phone, message))
            return sms.SendResult(True, "test")
    monkeypatch.setattr(sms, "gateway", lambda: Capture())

    c = make_client("01711000070")
    old_device = TestClient(app)
    old_device.headers["Authorization"] = c.headers["Authorization"]
    assert old_device.get("/api/products").status_code == 200

    # unknown number: same answer, no SMS
    assert TestClient(app).post("/api/auth/forgot", json={"phone": "01799999999"}).json() == {"ok": True}
    assert sent == []
    TestClient(app).post("/api/auth/forgot", json={"phone": "01711000070"})
    code = sent[-1][1].split(": ")[1][:6]
    assert code.isdigit() and "১০ মিনিট" in sent[-1][1]

    bad = TestClient(app).post("/api/auth/reset", json={"phone": "01711000070", "code": "000000" if code != "000000" else "111111", "new_password": "newpass1"})
    assert bad.status_code == 400
    r = TestClient(app).post("/api/auth/reset", json={"phone": "01711000070", "code": code, "new_password": "newpass1"})
    assert r.status_code == 200, r.text
    # code is single-use; old password and old devices stop working
    assert TestClient(app).post("/api/auth/reset", json={"phone": "01711000070", "code": code, "new_password": "x23456"}).status_code == 400
    assert old_device.get("/api/products").status_code == 401
    assert _login("01711000070").status_code == 401
    assert _login("01711000070", "newpass1").status_code == 200

    # change password while logged in: this device gets a new token, others are signed out
    me = TestClient(app)
    me.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    other = TestClient(app)
    other.headers["Authorization"] = me.headers["Authorization"]
    assert me.post("/api/auth/password", json={"current_password": "wrong", "new_password": "abcdef"}).status_code == 400
    r2 = me.post("/api/auth/password", json={"current_password": "newpass1", "new_password": "abcdef1"})
    assert r2.status_code == 200
    assert other.get("/api/products").status_code == 401
    me.headers["Authorization"] = f"Bearer {r2.json()['access_token']}"
    assert me.get("/api/products").status_code == 200

    # brute-forcing a code: locked after 5 tries
    TestClient(app).post("/api/auth/forgot", json={"phone": "01711000070"})
    real = sent[-1][1].split(": ")[1][:6]
    for i in range(5):
        guess = f"{(int(real) + i + 1) % 1000000:06d}"
        TestClient(app).post("/api/auth/reset", json={"phone": "01711000070", "code": guess, "new_password": "zzzzzz"})
    assert TestClient(app).post("/api/auth/reset", json={"phone": "01711000070", "code": real, "new_password": "zzzzzz"}).status_code == 400


def test_audit_log_and_export():
    import io
    import zipfile
    c = make_client("01711000080")
    p = c.post("/api/products", json={"name": "বাল্ব", "sale_price": 150, "stock_qty": 10}).json()
    c.put(f"/api/products/{p['id']}", json={"name": "বাল্ব", "sale_price": 160})
    c.post("/api/sales", json={"items": [{"product_id": p["id"], "qty": 2}]})
    e = c.post("/api/expenses", json={"category": "rent", "amount": 5000}).json()
    c.delete(f"/api/expenses/{e['id']}")
    c.post("/api/auth/staff", json={"name": "Kamal", "phone": "01722000080", "password": "kamal123"})

    log = c.get("/api/audit").json()
    actions = [x["action"] for x in log]
    for a in ("product.create", "product.update", "sale.create", "expense.create", "expense.delete", "staff.add"):
        assert a in actions, a
    assert "৳150" in next(x for x in log if x["action"] == "product.update")["detail"]
    assert log[0]["user_name"] == "Rahim"

    staff = TestClient(app)
    staff.headers["Authorization"] = f"Bearer {_login('01722000080', 'kamal123').json()['access_token']}"
    assert staff.get("/api/audit").status_code == 403
    assert staff.get("/api/export").status_code == 403
    other = make_client("01711000081")
    assert all(x["action"] != "product.create" or "বাল্ব" not in (x["detail"] or "") for x in other.get("/api/audit").json())

    r = c.get("/api/export")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert {"products.csv", "sales.csv", "sale_items.csv", "customers.csv", "activity_log.csv"} <= set(z.namelist())
    products_csv = z.read("products.csv").decode("utf-8-sig")
    assert "বাল্ব" in products_csv and products_csv.count("\n") == 2
    assert z.read("sale_items.csv").decode("utf-8-sig").count("\n") == 2


def test_delete_shop():
    owner = make_client("01711000090")
    p = owner.post("/api/products", json={"name": "Gone", "sale_price": 10, "stock_qty": 5}).json()
    cu = owner.post("/api/customers", json={"name": "C", "phone": "01911000090"}).json()
    owner.post("/api/sales", json={"customer_id": cu["id"], "paid": 0, "items": [{"product_id": p["id"], "qty": 1}]})
    owner.put("/api/site", json={"slug": "gone-shop"})
    owner.post("/api/auth/staff", json={"name": "S", "phone": "01722000090", "password": "staff123"})
    # a second shop survives
    second = owner.post("/api/auth/shops", json={"business_name": "Second"}).json()
    sw = owner.post("/api/auth/switch", json={"business_id": owner.get("/api/auth/me").json()["shops"][0]["id"]}).json()
    owner.headers["Authorization"] = f"Bearer {sw['access_token']}"
    name = sw["user"]["business"]["name"]

    assert owner.post("/api/shop/delete", json={"confirm_name": "wrong", "password": "secret123"}).status_code == 400
    assert owner.post("/api/shop/delete", json={"confirm_name": name, "password": "nope"}).status_code == 400
    r = owner.post("/api/shop/delete", json={"confirm_name": name, "password": "secret123"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["deleted"] and not out["account_deleted"]
    assert out["next"]["user"]["business"]["id"] == second["user"]["business"]["id"]
    assert len(out["next"]["user"]["shops"]) == 1
    # old token for the deleted shop is dead; staff account (no other shop) is gone; website gone
    assert owner.get("/api/products").status_code == 401
    assert _login("01722000090", "staff123").status_code == 401
    assert TestClient(app).get("/s/gone-shop/").status_code == 404

    # deleting the last shop deletes the account
    owner.headers["Authorization"] = f"Bearer {out['next']['access_token']}"
    r = owner.post("/api/shop/delete", json={"confirm_name": "Second", "password": "secret123"}).json()
    assert r["account_deleted"] and r["next"] is None
    assert _login("01711000090").status_code == 401


def test_delete_shop_owner_without_staff_keeps_other_shop():
    owner = make_client("01711000095")
    first = owner.get("/api/auth/me").json()["business"]
    owner.post("/api/auth/shops", json={"business_name": "Other"})
    sw = owner.post("/api/auth/switch", json={"business_id": first["id"]}).json()  # default shop = first
    owner.headers["Authorization"] = f"Bearer {sw['access_token']}"
    r = owner.post("/api/shop/delete", json={"confirm_name": first["name"], "password": "secret123"})
    assert r.status_code == 200, r.text
    assert r.json()["next"]["user"]["business"]["name"] == "Other"
    assert _login("01711000095").json()["user"]["business"]["name"] == "Other"



# ---------------- platform admin ----------------
def _admin_client(phone="01700000001", pw="admin-pass-123"):
    from app.database import SessionLocal
    from app.models import PlatformAdmin
    from app.security import hash_password
    with SessionLocal() as db:
        if not db.query(PlatformAdmin).filter_by(phone=phone).first():
            db.add(PlatformAdmin(name="Operator", phone=phone, password_hash=hash_password(pw), active=True))
            db.commit()
    c = TestClient(app)
    r = c.post("/api/admin/login", json={"phone": phone, "password": pw})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return c


def test_only_platform_admin_creates_shops(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "allow_self_signup", False)
    pub = TestClient(app)
    pub.__enter__()  # runs start-up (migrations) when this test runs on its own
    assert pub.get("/api/public/config").json()["self_signup"] is False
    r = pub.post("/api/auth/register", json={"business_name": "X", "name": "X", "phone": "01711000100", "password": "secret123"})
    assert r.status_code == 403

    adm = _admin_client()
    r = adm.post("/api/admin/shops", json={"business_name": "মা হার্ডওয়্যার", "business_type": "hardware",
                                           "address": "কুষ্টিয়া", "plan": "business", "notes": "paid Dec",
                                           "owner": {"name": "রফিক", "phone": "01711000101"}})
    assert r.status_code == 200, r.text
    created = r.json()
    temp = created["owner"]["temporary_password"]
    assert len(temp) == 8 and not created["owner"]["existing_account"]
    shop_id = created["shop"]["id"]
    assert created["shop"]["plan"] == "business" and created["shop"]["owners"][0]["phone"] == "01711000101"

    # owner logs in with the temporary password and is asked to change it
    login = TestClient(app).post("/api/auth/login", json={"phone": "01711000101", "password": temp}).json()
    assert login["user"]["must_change_password"] is True and login["user"]["role"] == "owner"
    owner = TestClient(app)
    owner.headers["Authorization"] = f"Bearer {login['access_token']}"
    r = owner.post("/api/auth/password", json={"current_password": temp, "new_password": "rafiq-own-1"})
    assert r.json()["user"]["must_change_password"] is False
    owner.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    # owners can't create shops or make owners; they can add staff
    assert owner.post("/api/auth/shops", json={"business_name": "Another"}).status_code == 403
    assert owner.post("/api/auth/staff", json={"name": "S", "phone": "01722000101", "password": "staff123"}).status_code == 200
    members = owner.get("/api/auth/members").json()
    assert [m["role"] for m in members].count("owner") == 1

    # admin adds a second owner (existing account: keeps own password) and promotes the staff member
    other_shop = adm.post("/api/admin/shops", json={"business_name": "Other", "owner": {"name": "Karim", "phone": "01711000102", "password": "karim-pass"}}).json()
    assert other_shop["owner"]["temporary_password"] is None
    r = adm.post(f"/api/admin/shops/{shop_id}/owners", json={"name": "ignored", "phone": "01711000102"})
    assert r.status_code == 200 and r.json()["existing_account"] and r.json()["temporary_password"] is None
    staff_id = next(m["user_id"] for m in members if m["role"] == "staff")
    assert adm.post(f"/api/admin/shops/{shop_id}/owners", json={"name": "S", "phone": "01722000101"}).status_code == 200
    detail = adm.get(f"/api/admin/shops/{shop_id}").json()
    assert sorted(o["phone"] for o in detail["owners"]) == ["01711000101", "01711000102", "01722000101"]
    karim = TestClient(app).post("/api/auth/login", json={"phone": "01711000102", "password": "karim-pass"}).json()
    assert len(karim["user"]["shops"]) == 2 and {s["role"] for s in karim["user"]["shops"]} == {"owner"}

    # removing owners: never the last one; can demote to staff
    assert adm.delete(f"/api/admin/shops/{shop_id}/owners/{staff_id}?keep_as_staff=true").status_code == 204
    assert {m["user_id"]: m["role"] for m in adm.get(f"/api/admin/shops/{shop_id}").json()["members"]}[staff_id] == "staff"
    only = other_shop["shop"]["id"]
    karim_id = other_shop["owner"]["user_id"]
    assert adm.delete(f"/api/admin/shops/{only}/owners/{karim_id}").status_code == 400

    # edit details, plan, suspend
    upd = {"business_name": "মা হার্ডওয়্যার অ্যান্ড ইলেকট্রিক", "business_type": "hardware", "address": "এন এস রোড",
           "plan": "pro", "active": True}
    assert adm.put(f"/api/admin/shops/{shop_id}", json=upd).json()["plan"] == "pro"
    assert owner.get("/api/auth/me").json()["business"]["name"] == "মা হার্ডওয়্যার অ্যান্ড ইলেকট্রিক"
    owner.put("/api/site", json={"slug": "ma-hardware"})
    assert pub.get("/s/ma-hardware/").status_code == 200
    adm.put(f"/api/admin/shops/{shop_id}", json=upd | {"active": False})
    assert owner.get("/api/products").status_code == 403
    assert TestClient(app).post("/api/auth/login", json={"phone": "01711000101", "password": "rafiq-own-1"}).status_code == 403
    assert pub.get("/s/ma-hardware/").status_code == 404
    assert pub.get("/api/public/tls-check?domain=ma-hardware.localhost").status_code == 404
    # Karim still works in his other, active shop
    k = TestClient(app).post("/api/auth/login", json={"phone": "01711000102", "password": "karim-pass"}).json()
    assert k["user"]["business"]["id"] == only
    adm.put(f"/api/admin/shops/{shop_id}", json=upd | {"active": True})
    assert owner.get("/api/products").status_code == 200

    # password reset for a locked-out owner
    rid = adm.post(f"/api/admin/users/{created['owner']['user_id']}/reset-password").json()
    assert owner.get("/api/products").status_code == 401  # old sessions end
    again = TestClient(app).post("/api/auth/login", json={"phone": "01711000101", "password": rid["temporary_password"]}).json()
    assert again["user"]["must_change_password"] is True

    # list/search, stats, audit
    assert any(s["id"] == shop_id for s in adm.get("/api/admin/shops?q=01711000101").json())
    assert adm.get("/api/admin/shops?status=suspended").json() == [] or all(not s["active"] for s in adm.get("/api/admin/shops?status=suspended").json())
    assert adm.get("/api/admin/stats").json()["shops"] >= 2
    actions = [a["action"] for a in adm.get(f"/api/admin/audit?business_id={shop_id}").json()]
    for a in ("shop.create", "owner.add", "owner.promote", "owner.demote", "shop.update", "user.reset_password"):
        assert a in actions, a


def test_admin_and_shop_tokens_are_separate():
    adm = _admin_client("01700000002", "second-admin-pw")
    shop = make_client("01711000110")
    assert shop.get("/api/admin/shops").status_code == 401           # shop owner can't use admin API
    assert adm.get("/api/products").status_code == 401                # admin token can't act inside a shop
    assert TestClient(app).get("/api/admin/shops").status_code == 401
    for _ in range(5):
        TestClient(app).post("/api/admin/login", json={"phone": "01700000002", "password": "nope"})
    assert TestClient(app).post("/api/admin/login", json={"phone": "01700000002", "password": "second-admin-pw"}).status_code == 429


def test_admin_cli(monkeypatch, capsys):
    from app import admin_cli
    answers = iter(["CLI Admin", "01700000003"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(admin_cli.getpass, "getpass", lambda _: "cli-password-1")
    assert admin_cli.main(["create"]) == 0
    assert admin_cli.main(["list"]) == 0 and "01700000003" in capsys.readouterr().out
    assert TestClient(app).post("/api/admin/login", json={"phone": "01700000003", "password": "cli-password-1"}).status_code == 200
    assert admin_cli.main(["disable", "01700000003"]) == 0
    assert TestClient(app).post("/api/admin/login", json={"phone": "01700000003", "password": "cli-password-1"}).status_code == 401


def test_shop_branded_login_on_shop_address():
    from app.config import settings
    settings.main_domain = "dokan.porshi.tech"
    c = make_client("01711000120")
    c.put("/api/site", json={"slug": "electric", "color": "red", "custom_domain": "maelectric.com"})
    shop_id = c.get("/api/auth/me").json()["business"]["id"]
    pub = TestClient(app)
    for host in ("electric.dokan.porshi.tech", "www.maelectric.com"):
        cfg = pub.get("/api/public/config", headers={"host": host}).json()
        assert cfg["shop"] == {"id": shop_id, "name": "রহিম হার্ডওয়্যার", "color": "#B91C1C"}, host
        assert cfg["main_domain"] == "dokan.porshi.tech"
    assert pub.get("/api/public/config", headers={"host": "dokan.porshi.tech"}).json()["shop"] is None
    assert pub.get("/api/public/config", headers={"host": "nobody.dokan.porshi.tech"}).json()["shop"] is None
    page = pub.get("/_site/", headers={"host": "electric.dokan.porshi.tech"}).text
    assert 'href="/app/login"' in page and "দোকানের লগইন" in page
    assert 'https://dokan.porshi.tech/app/login' in pub.get("/s/electric/").text
