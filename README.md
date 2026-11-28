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
├── scripts/publish-apk.sh  put a built APK on the website
└── docker-compose.yml  Postgres + API + web
```

## What works now

| Module | Features |
|---|---|
| Accounts | Register shop with mobile number, login (accepts `01…`, `+880…`), owner can add staff (API) |
| Sales | Tap-to-add cart, edit qty/price, discount, partial payment → *baki* on customer, auto invoice no. `INV-000001`, shareable memo |
| Inventory | Products with units (kg, pcs, feet…), buy/sell price, stock auto-reduced on sale and increased on purchase, low-stock alerts, manual adjust |
| Purchases | Stock-in from supplier, partial payment → payable to supplier, updates cost price |
| Customers / suppliers | Balances, opening dues, payment collection (cash/bKash/Nagad/bank), history |
| Expenses | Category chips (rent, salary, electricity…), list |
| Dashboard | Today sales / cash in / expenses, total baki, payables, month sales, gross profit, 7-day chart, top products |
| Offline sales | No internet? Sales are saved on the phone, stock/baki update locally, and they sync automatically every 30 s or when the app reopens. Server de-duplicates by `client_ref`, so retries never double-count. Queue screen under **More → Offline sales**. Products, customers and dashboard show last saved data offline; the shop stays logged in. |
| Baki SMS | Per customer: **SMS from my phone** (free, uses the shop's own SIM) or **Send auto SMS** via gateway. **SMS reminder to all with due** in Customers. Max one reminder per customer per 24 h, monthly quota per plan (50/200/1000), every message logged (`/api/sms/logs`). |
| Memo | Shows customer and their total due now. **Print** (web: browser print; phone: system print to any Wi-Fi printer or Save as PDF), **PDF share** to WhatsApp/Messenger on phones, plain-text share. Laid out for 80 mm receipt printers. |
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
pytest -q   # run tests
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
```

## Going live on your own domain
1. Rent a small VPS (1–2 GB RAM is enough to start), install Docker, point your domain's DNS at it.
2. `cp .env.example .env`, set strong `DB_PASSWORD` and `JWT_SECRET`, then `docker compose up -d --build`.
3. Put HTTPS in front of port 8080 (e.g. Caddy: `yourdomain.com { reverse_proxy localhost:8080 }` gets a free certificate automatically). HTTPS is required for phones to install and for the app to talk to the API safely.
4. Edit `website/assets/config.js` with your phone / WhatsApp / email so the contact line appears.
5. Check the pricing card features in `website/index.html` match what you will actually offer.

## Publishing the Android app on the website
The website's Android button stays greyed out ("coming soon") until an APK is published.
```bash
cd app
# 1. point the phone app at your server: edit eas.json -> EXPO_PUBLIC_API_URL = https://yourdomain.com/api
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
1. **Alembic migrations** — replace `create_all` before the first paying shop. (Note: this update added a column to `sales` and a new `sms_logs` table; delete any old dev database before running.)
2. **Offline for more actions** — currently only sales are queued offline; add payments, expenses and new customers.
3. **Bluetooth thermal printer** (ESC/POS) for shops with a 58/80 mm printer.
4. **Reports** — date-range sales, profit by product, expense by category, CSV export.
5. **Plans & billing** — enforce Basic/Business/Pro limits; collect subscriptions via bKash/Nagad.
6. **Roles** — restrict staff from seeing profit / deleting.
7. **Barcode scan** with `expo-camera`.
8. **Hardening** — rate-limit login, password reset by OTP, backups.
9. **Enforce plan limits** — the pricing page lists user counts per plan, but only SMS quotas are enforced in code so far.
