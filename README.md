# হিসাব খাতা — Kushtia SME App (MVP)

Bangla-first sales, stock, *baki* and expense app for small businesses.
**One codebase** (Expo / React Native) runs on **Android, iOS and web**; backend is **FastAPI + PostgreSQL**.

One domain serves everything:

| URL | What |
|---|---|
| `/` | Public website (landing page, features, pricing, **download section**) |
| `/app/` | Web application (same app as on phones) |
| `/downloads/hisab-khata.apk` | Android app for direct download |
| `/api/` | Backend API (used by web app and phone apps) |
| `/admin/` | Platform admin console (you): create shops, owners, plans, suspend |
| `<shop>.dokan.porshi.tech` | Each shop's own website (also `dokan.porshi.tech/s/<shop>/`, and optionally the shop's own domain) |
| `<shop>.dokan.porshi.tech/app/` | The same app on the shop's own address, with the shop's name on the login page — owners and staff never need the platform site. Linked from the shop website's footer ("দোকানের লগইন"). Works on shops' own domains too. |

```
kushtia-sme/
├── backend/            FastAPI API (Python)
│   ├── app/
│   │   ├── models.py       DB tables (multi-tenant: every row has business_id)
│   │   ├── schemas.py      request/response shapes
│   │   ├── security.py     phone+password login, JWT
│   │   └── routers/        auth, products, customers/suppliers, sales/purchases/expenses, dashboard
│   └── tests/              pytest end-to-end API tests
├── app/                Expo app (Android / iOS / web)
│   ├── app/                screens (Expo Router, file = route)
│   │   ├── (tabs)/           Home · Sell · Products · Customers · More
│   │   ├── sale/[id].tsx     invoice (memo) + share
│   │   ├── customer/[id].tsx baki ledger + collect payment (cash/bKash/Nagad/bank)
│   │   └── purchase.tsx, expenses.tsx, suppliers.tsx, …
│   └── src/                api client, auth, i18n (বাংলা/English), UI kit, cart
├── website/            Public landing site (plain HTML/CSS/JS, Bangla + English)
│   ├── index.html
│   ├── assets/             site.css, site.js, config.js (contact details), screenshots, logo
│   └── downloads/          APK + latest.json (written by scripts/publish-apk.sh)
├── web/                nginx container: website + web app + downloads + /api proxy
├── deploy/             deploy, update, backup, restore, restore-test, harden scripts; Caddyfile (HTTPS)
├── scripts/publish-apk.sh  put a built APK on the website
└── docker-compose.yml  Postgres + API + web
```

## What works now

| Module | Features |
|---|---|
| Platform admin | **Only platform admins create shops**, edit shop details and plan, suspend/reactivate shops, add or remove owners (a shop can have several; a person can own several shops) and reset a locked-out user's password. Console at `/admin/`, separate login and tokens (shop logins never work there and admin logins can't open shop data), admins never see sales or customers, every admin action logged. New owners get a one-time password and must choose their own at first login. Public sign-up is off (`ALLOW_SELF_SIGNUP=false`). |
| Accounts & shops | Log in with mobile number (accepts `01…`, `+880…`). **One login can own or work in several shops** (set up by the platform admin); switch from the shop name on Home. Each shop's data, invoice numbers and plan are separate. Owners add/remove staff per shop (More → Staff); a person can be owner of one shop and staff in another with one password. Removing staff cuts their access immediately. |
| Sales | Tap-to-add cart, edit qty/price, discount, partial payment → *baki* on customer, auto invoice no. `INV-000001`, shareable memo |
| Inventory | Products with units (kg, pcs, feet…), buy/sell price, stock auto-reduced on sale and increased on purchase, low-stock alerts, manual adjust |
| Purchases | Stock-in from supplier, partial payment → payable to supplier, updates cost price |
| Customers / suppliers | Balances, opening dues, payment collection (cash/bKash/Nagad/bank), history |
| Expenses | Category chips (rent, salary, electricity…), list |
| Dashboard | Today sales / cash in / expenses, total baki, payables, month sales, gross profit, 7-day chart, top products |
| Offline sales | No internet? Sales are saved on the phone, stock/baki update locally, and they sync automatically every 30 s or when the app reopens. Server de-duplicates by `client_ref`, so retries never double-count. Queue screen under **More → Offline sales**. Products, customers and dashboard show last saved data offline; the shop stays logged in. |
| Baki SMS | Per customer: **SMS from my phone** (free, uses the shop's own SIM) or **Send auto SMS** via gateway. **SMS reminder to all with due** in Customers. Max one reminder per customer per 24 h, monthly quota per plan (50/200/1000), every message logged (`/api/sms/logs`). |
| Memo | Shows customer and their total due now. **Print** (web: browser print; phone: system print to any Wi-Fi printer or Save as PDF), **PDF share** to WhatsApp/Messenger on phones, plain-text share. Laid out for 80 mm receipt printers. |
| Shop websites | Every shop can switch on a public website (More → My shop website): `rahim-hardware.dokan.porshi.tech`, plus optionally its own domain (`rahimhardware.com`). Shows shop info, Call/WhatsApp buttons, searchable product list with prices and in/out of stock (hide items with "Show on website"). Customers add to cart and send an order (name, phone, address) — no online payment. Orders appear in the app (badge on Home, More → Online orders); **Make sale from this order** fills the cart and customer, and the order is marked sold. Prices always come from the server; spam protection (hidden honeypot field, 5 orders / 10 min per IP, BD mobile check). HTTPS certificates for every shop address are issued automatically. |
| Website | Landing page in Bangla/English, real app screenshots, pricing, FAQ. Download section detects the visitor's phone: Android sees the APK button first (with version, size, install steps), iPhone sees add-to-home-screen steps (or an App Store button once `ios_url` is set), computers see a QR code to scan with the phone. The web app links back to the download page. |
| Language | Bangla default with Bangla digits and ৳1,23,456 grouping; English toggle; Bangla-keyboard digits accepted in inputs |

## Run locally (development)

**1. Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# quick start with SQLite (no Postgres needed):
DATABASE_URL=sqlite:///./dev.db uvicorn app.main:app --reload --host 0.0.0.0
# API docs: http://localhost:8000/api/docs
pytest -q   # run tests (SQLite)
# like production, incl. row-level security (needs a PostgreSQL you can reset):
# TEST_PG_OWNER_URL=postgresql+psycopg://sme@localhost:5432/sme_test pytest -q
```

**2. App**
```bash
cd app
npm install
cp .env.example .env      # set EXPO_PUBLIC_API_URL to your laptop's LAN IP for a real phone
npm run web               # browser (http://localhost:8081/app)
npm run android           # Android emulator, or scan the QR with Expo Go on a phone
npm run ios               # iOS simulator (macOS), or Expo Go on iPhone
```

## Run everything with Docker
```bash
cp .env.example .env      # set DB_PASSWORD and JWT_SECRET
docker compose up --build
# website: http://localhost:8080   web app: http://localhost:8080/app/   API docs: http://localhost:8080/api/docs
# (production: see "Deploying to the server" below)
```

## Deploying to the server (dokan.porshi.tech)
Everything runs in Docker on one VPS (tested layout: Ubuntu on Contabo). HTTPS is automatic.

**1. DNS** — at the DNS provider for `porshi.tech`, add two **A records** pointing at the server's IPv4:

| Type | Name | Value |
|---|---|---|
| A | `dokan` | server IP |
| A | `*.dokan` | server IP (shop websites: `<shop>.dokan.porshi.tech`) |

If the domain is on Cloudflare, set both to **DNS only** (grey cloud) so certificates can be issued.

**2. On the server** (SSH in as root):
```bash
git clone https://github.com/arad71/porshi-sme.git /opt/porshi-sme
cd /opt/porshi-sme
./deploy/deploy.sh
```
The script installs Docker if needed, creates `.env` with random secrets, checks DNS, starts everything and
sets up a daily database backup. If nothing else on the server uses ports 80/443, it runs **Caddy**, which
fetches a free Let's Encrypt certificate. If the server already runs nginx/Caddy for other sites, it leaves
those alone, keeps this site on a local port (first free from 8080, or `WEB_PORT=9090 ./deploy/deploy.sh`) and prints the few lines to add to your existing web server.

**3. Open** https://dokan.porshi.tech · web app https://dokan.porshi.tech/app/ · API docs https://dokan.porshi.tech/api/docs

**Shop websites & HTTPS:** Caddy gets a certificate for each shop address the first time someone opens it
(a few seconds), after checking with the API that the address belongs to a real shop that has its website
switched on. A shop using its own domain adds A records for `@` and `www` pointing at the server IP (the app
shows it). Let's Encrypt allows about 50 new certificates per week for `porshi.tech` subdomains — fine while
growing; beyond that switch to one wildcard certificate (needs a Caddy build with your DNS provider's plugin).
If your server's own **nginx** owns ports 80/443, `deploy.sh` sets up `deploy/nginx-shop-certs.sh` instead (every 10 minutes): a managed nginx site `porshi-shops` for `*.<domain>` and shops' own domains, and one Let's Encrypt certificate covering every live shop address, extended when a shop switches its website on. Your other nginx sites aren't touched; changes are checked with `nginx -t` and rolled back if rejected. Log: `/var/log/porshi-sme-shops.log`.

**Updating** after new code is pushed to GitHub: `cd /opt/porshi-sme && ./deploy/update.sh`
(backs up first, then pulls, migrates the database and restarts).

**Before real customers:** fill in `website/assets/config.js` (contact details) and check the pricing card
features in `website/index.html`.

**Other domain / local test:** `DOMAIN=example.com ./deploy/deploy.sh`; locally `docker compose up --build`
then http://localhost:8080.

## Platform admin
Create your admin account on the server (asks for name, mobile number and a 10+ character password):
```bash
cd /opt/porshi-sme && docker compose exec api python -m app.admin_cli create
docker compose exec api python -m app.admin_cli list        # see admins
docker compose exec api python -m app.admin_cli disable 01XXXXXXXXX   # or enable / password
```
Then open `https://dokan.porshi.tech/admin/`.

**New shop:** + New shop → shop details, plan, owner's name and mobile. Leave the password empty to get a
one-time password (shown once) to give the owner; they must pick their own at first login. If the number
already has an account (e.g. they own another shop), that account is used and its password is unchanged.

**Owners:** open a shop → add owner (new or existing number), make a staff member an owner, turn an owner
into staff, or remove an owner (a shop always keeps at least one). Owners themselves can only add staff.

**Suspend** (untick "shop active"): owners and staff can't log in and the shop's website goes offline. Data is
kept; tick it again to reactivate. **Reset password** gives a one-time password and signs the person out
everywhere.

Admins see shop details, plans and member names/numbers — not sales, customers or other records.
To let people open shops themselves again, set `ALLOW_SELF_SIGNUP=true` in `.env` and restart.

## Security & data protection
How shops' data is kept apart, safe and private (one shared PostgreSQL database for all shops):

| Layer | What it does |
|---|---|
| **Row-level security** | The API connects as `sme_app`, a database role that is not the table owner and cannot bypass RLS. Every transaction tells PostgreSQL which shop it is for (`app.business_id`), and policies on every shop table only allow that shop's rows — so even a bug that forgets a filter can't read or change another shop's data. With no shop set it sees nothing. Migrations and backups use the owner role `sme`. Tested in `test_row_level_security_blocks_other_shops`. |
| **Indexes** | Combined (shop, date) indexes match how every screen queries, so each shop stays fast no matter how many shops share the database. |
| **Versioned migrations** | Alembic (`backend/alembic/versions`). Run automatically before the API starts; servers created before migrations existed are adopted in place. New schema change: edit `app/models.py`, then `alembic revision --autogenerate -m "..."` and review the file. |
| **Logins** | 5 wrong passwords per number (30 per IP) → locked 15 minutes. Forgot password → 6-digit SMS code (10 min, 5 tries, single use, same reply for unknown numbers). Changing/resetting a password signs out every other device; "Log out on all devices" in More. |
| **Activity log** | Sales, purchases, price/stock changes, deletions, payments, staff changes, website/order changes, exports — who, when, from which IP. Owners: More → Activity log. |
| **Shop's own data** | Owners can download everything (zip of Excel-readable CSVs) and permanently delete the shop (More). Privacy policy: `/privacy.html`. |
| **Backups** | Daily, 14 days on the server, 30 days off-site; monthly automatic restore test. See below. |
| **Server** | Database not reachable from the internet; container logs capped; `deploy/harden.sh` for firewall, fail2ban, automatic security updates, SSH keys only. |

### Backups
Daily at 02:30: `pg_dump` → gzip → `/var/backups/porshi-sme/sme-YYYYmmdd-HHMM.sql.gz` (root-only, 14 days) →
copied off-site (30 days) if configured. On the 1st of each month `restore-test.sh` restores the newest backup
into a throw-away database and compares row counts; result in `/var/backups/porshi-sme/LAST_RESTORE_TEST`,
log in `/var/log/porshi-sme-backup.log`. No keys or passwords are needed to restore.

**Off-site storage** (strongly recommended — a backup on the same disk dies with the disk). Any S3-compatible
storage works; e.g. Contabo Object Storage or Backblaze B2. Create a **private** bucket and an access key, then in `.env`:
```
BACKUP_S3_PROVIDER=Other            # Contabo/Wasabi/MinIO/Backblaze: Other · AWS: AWS
BACKUP_S3_ENDPOINT=https://eu2.contabostorage.com   # your provider's S3 endpoint
BACKUP_S3_BUCKET=porshi-backups
BACKUP_S3_ACCESS_KEY=...
BACKUP_S3_SECRET_KEY=...
```
Then `sudo ./deploy/backup.sh` to test. Backups contain every shop's data: keep the bucket private and its
access key secret.

**Restore** (replaces all current data; takes a safety backup first): `sudo ./deploy/restore.sh` (newest) or
`sudo ./deploy/restore.sh /path/to/sme-YYYYmmdd-HHMM.sql.gz`. From off-site: download the file to the server
first. On a new server: install, run `deploy.sh`, then `restore.sh FILE`.

**Optional encryption:** set `BACKUP_ENCRYPT=yes` and `BACKUP_AGE_RECIPIENT=<age public key>` in `.env`
(create a key with `age-keygen`). Restoring then needs the private key (`KEY=/path/key.txt ./deploy/restore.sh`).

### Server hardening (run once, by hand)
```bash
sudo ./deploy/harden.sh                 # firewall (SSH, 80, 443 only), fail2ban, automatic security updates
sudo ./deploy/harden.sh --allow 8080    # keep another public port open for your other services
sudo ./deploy/harden.sh --ssh-keys-only # also turn off SSH passwords (only once your SSH key works)
```
It lists the ports currently open to the internet and asks before enabling the firewall, so other services on
the server aren't cut off by surprise.

## Publishing the Android app on the website
The website's Android button stays greyed out ("coming soon") until an APK is published.
```bash
cd app
# 1. eas.json already points the phone app at https://dokan.porshi.tech/api
npm i -g eas-cli && eas login           # free Expo account
eas build -p android --profile apk      # builds in Expo's cloud, gives you a download link for the .apk
# 2. download that .apk to the server, then from the repo root:
./scripts/publish-apk.sh ~/hisab-khata.apk
```
The script copies the APK into `website/downloads/` and writes `latest.json` (version, size, date). The
download button, version line and install steps update immediately — no rebuild needed.

**New version:** bump `expo.version` and `expo.android.versionCode` in `app/app.json`, build, publish again.
Shops install the new APK over the old one; their data is on the server so nothing is lost.

**Keep the same signing key.** EAS stores the Android signing key for you. Android only accepts an update
signed with the same key, so don't delete it.

**Google Play (optional, later):** `eas build -p android --profile production` makes an AAB for the Play Store
(one-time USD 25 developer fee). Play installs are easier for shopkeepers than "unknown apps".

## iPhone
Apple doesn't allow app downloads from websites. Options:
- **Now:** iPhone users open the web app in Safari and "Add to Home Screen" (the website explains this).
- **Later:** `eas build -p ios` + App Store or TestFlight (needs an Apple Developer account, USD 99/year).
  Put the App Store link in `website/downloads/latest.json` as `ios_url` and the website shows an App Store button.

## Turning on real SMS
1. Open an account with a Bangladeshi bulk-SMS provider and get an API key and an approved sender ID / masking name.
2. In `.env` set `SMS_PROVIDER=http`, `SMS_HTTP_URL`, `SMS_API_KEY`, `SMS_SENDER_ID`.
3. Check the provider's API docs against `HttpGateway.send` in `backend/app/sms.py` (field names and success check) — that function is the only gateway-specific code.
4. Bangla SMS are sent as unicode; a long Bangla message can count as 2 SMS parts, so price quotas accordingly.

## Next steps (suggested order)
1. **Offline for more actions** — currently only sales are queued offline; add payments, expenses and new customers.
2. **Bluetooth thermal printer** (ESC/POS) for shops with a 58/80 mm printer.
3. **Reports** — date-range sales, profit by product, expense by category, CSV export.
4. **Shop website extras** — product photos, categories, delivery charge, order SMS/push to the owner,
   online payment (bKash/Nagad).
5. **Plans & billing** — enforce Basic/Business/Pro limits; collect subscriptions via bKash/Nagad.
6. **Roles** — restrict staff from seeing profit / deleting.
7. **Barcode scan** with `expo-camera`.
8. **Two-step login for owners** (SMS code on new devices) and an admin console for you as the operator.
9. **Enforce plan limits** — the pricing page lists user counts per plan, but only SMS quotas are enforced in code so far.
