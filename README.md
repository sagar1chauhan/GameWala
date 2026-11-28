# GameWala – Store + Shop Management System

React (Vite) storefront, customer portal and staff/admin panel · Django + DRF API · MySQL (XAMPP locally) ·
Celery/Redis optional · every external service (SMS, Email, Razorpay, Shiprocket, WhatsApp, attendance machine) has a
**MOCK** mode for local testing and a **LIVE** mode switched from `.env` or **Admin → Settings → Integrations**.

> Shop: Shop No. 1, Opp. Novelty Market, MG Road, Indore (MP). All business details are editable in Settings.

### Jaldi shuru karein (Windows + XAMPP)
1. XAMPP mein **MySQL Start** karein → phpMyAdmin mein `gamewala` naam ka database banayein (utf8mb4_unicode_ci).
2. Project folder mein Command Prompt kholein → `scripts\setup_local_windows.bat` chalayein (sirf pehli baar).
3. Har baar chalane ke liye: `scripts\run_local_windows.bat` → browser mein http://localhost:5173 khulega.
4. Staff login: http://localhost:5173/staff/login → `superadmin` / `GameWala@2026`.
5. SMS / email / WhatsApp sab MOCK mode mein hain – jo message jata, wo **Admin → SMS / Email → Dev Outbox** mein dikhega.

---

## 1. Local setup on Windows + XAMPP (recommended for testing)

**Install once:** XAMPP (MySQL), Python 3.11–3.13 ("Add to PATH"), Node.js 20 LTS, Git (optional).

1. Open **XAMPP Control Panel** → Start **MySQL** (and Apache for phpMyAdmin).
2. phpMyAdmin (http://localhost/phpmyadmin) → **New** → database name `gamewala`, collation `utf8mb4_unicode_ci` → Create.
3. Unzip the project, open Command Prompt in the `gamewala` folder and run:
   ```bat
   scripts\setup_local_windows.bat
   ```
   It creates `.env`, a Python virtualenv, installs packages, creates tables (`makemigrations` + `migrate`), loads default
   settings + **demo data**, runs the maths tests, and installs the React packages.
4. Start both servers:
   ```bat
   scripts\run_local_windows.bat
   ```
   * Store: http://localhost:5173
   * Staff/Admin: http://localhost:5173/staff/login
   * API docs (Swagger): http://localhost:8000/api/docs/

<details><summary>Manual commands (same as the script)</summary>

```bat
copy .env.example .env
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py setup_gamewala
python manage.py seed_demo
python manage.py runserver
:: new window
cd frontend
npm install
npm run dev
```
</details>

**No MySQL?** Put `DB_ENGINE=sqlite` in `.env` for a quick start.

### Linux / macOS
`./scripts/setup_local.sh` then run `python manage.py runserver` (backend) and `npm run dev` (frontend).

### Docker (everything incl. MySQL + Redis + Celery)
```
cp .env.example .env          # set DJANGO_DEBUG=0? keep 1 for local; CSRF_TRUSTED_ORIGINS includes :8080
docker compose up --build
docker compose exec backend python manage.py seed_demo
```
Open http://localhost:8080.

---

## 2. Demo logins (only after `seed_demo`)

Password for every demo staff user: **`GameWala@2026`**

| Username | Role | What to try |
|---|---|---|
| superadmin | Super Admin | everything, Roles & Permissions matrix, Trash permanent delete, Integrations |
| admin | Admin | all modules except roles / integrations |
| storemanager | Store Manager | approvals, inventory, orders, shipments |
| salesmanager | Sales Manager | billing, customers, CRM, team scope |
| sales1, sales2 | Sales Staff | New Bill (POS), own bills only, New Customer + SMS link |
| repairmanager | Repair Manager | repair intake, assign technician, estimates |
| tech1, tech2 | Repair Technician | My Panel → My jobs (only assigned jobs, shows who received each job) |
| inventorymanager, inventory1 | Inventory | products, CSV import, stock movements |
| hrmanager | HR / Accounts | attendance, leave approval (sends email), payroll |
| support1 | Customer Support | WhatsApp inbox, customers |

Customers log in with **mobile + OTP**. In MOCK mode the OTP is shown on screen ("Local test OTP") and in
**Admin → SMS / Email → Dev Outbox**.

Remove demo data before going live: `python manage.py remove_demo --yes`, then create the owner:
`python manage.py setup_gamewala --owner-username owner --owner-password "<strong password>" --owner-email you@mail.com`

---

## 3. Testing

```bat
cd backend
venv\Scripts\activate
python -m pytest tests_pure -q          :: GST, payroll, attendance maths (no DB needed)
python manage.py test core.tests -v 2   :: RBAC, soft delete/trash, onboarding link expiry, billing, payment signature, webhooks, leave email
cd ..\frontend
npm run build                           :: production build / type check of the React app
```

### Click-through checklist (MOCK mode)
1. **New customer**: sales1 → New customer → mobile + email → open Dev Outbox → copy the link → fill the Hindi/English form on your phone → profile shows *Completed* + bell notification.
2. **Bill**: New Bill → search the customer (details auto-fill) → GST / Non-GST → scan/search product → split payment → *Save & finalize* → Print / WhatsApp / Email.
3. **Repair**: repairmanager → Repairs → Repair intake (warranty auto-checked) → assign tech1 → tech1 My Panel → Start / Complete → QC → Ready → customer email in Dev Outbox → `/track` page with RJ number + OTP.
4. **Online order**: store → add to cart → checkout (OTP) → Razorpay MOCK "Simulate successful payment" or UPI QR + UTR → admin Payments → Verify → Orders → Generate invoice → Create shipment → Shipments → confirm (admin + client) → book → *Simulate tracking*.
5. **Return / Exchange / Sell-to-us**: portal forms → admin approve / send offer → customer accepts via link → bill with exchange value.
6. **HR**: hrmanager → Attendance (demo punches for 2 months) → Leave approve/reject (email in Dev Outbox) → Payroll → Calculate → breakdown → lock → payslip PDF; staff see it in My Panel.
7. **Trash**: delete a customer → Trash → Restore; superadmin → Delete forever (type DELETE).

---

## 4. MOCK → LIVE for each integration

Switch in **Admin → Settings → Integrations** (mode + keys, stored encrypted) or in `.env` (`SMS_MODE=LIVE` …).
Full details: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

| Service | Needs before LIVE | Verify |
|---|---|---|
| SMS (MSG91 / Fast2SMS / any HTTP DLT gateway) | DLT entity + sender ID + approved templates; put each DLT template ID in Admin → SMS / Email → Templates (text must match exactly) | New customer link reaches a real phone |
| Email (SMTP) | Gmail app password or business SMTP | Leave decision email arrives |
| Razorpay | KYC'd account, Key ID/Secret, webhook secret; webhook URL `https://<domain>/api/webhooks/razorpay/` (events payment.captured, payment.failed) | ₹1 test order in Razorpay test mode first |
| Shiprocket | KYC, API user (Settings → API), pickup location name, webhook token; webhook `https://<domain>/api/webhooks/shiprocket/` | Rate check on product page, book one shipment |
| WhatsApp (Meta Cloud API) | Business verification, phone number, permanent token, WABA ID, app secret; webhook `https://<domain>/api/webhooks/whatsapp/` with verify token | Template approved → Sync → campaign to your own number |
| Attendance machine | Machine on LAN; user IDs mapped in HR → Employees; on a VPS run `attendance-bridge/` on a shop PC, or ADMS push, or file import | Machines → Test / Sync now |

Periodic jobs (attendance sync, campaigns, follow-up reminders, abandoned carts, shipment tracking) run via Celery beat
on the server, or locally/without Redis: `python manage.py run_scheduled` (schedule it with Windows Task Scheduler every 10 min).

---

## 5. Troubleshooting

* **"MariaDB 10.5 or later is required"** – XAMPP has MariaDB 10.4. Keep `XAMPP_MARIADB_COMPAT=1` in `.env` for local testing (on the server use MySQL 8).
* **`Access denied for user 'root'`** – set `DB_PASSWORD` in `.env` to your XAMPP MySQL password.
* **CSRF failed** – open the site at the same address listed in `CSRF_TRUSTED_ORIGINS` (http://localhost:5173).
* **Images not showing** – keep the backend on port 8000 (Vite proxies `/media` and `/api`).
* **pip install mysqlclient errors** – not needed; the project uses PyMySQL.

## 6. Project layout
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Plan & decisions: [PLAN.md](PLAN.md), [DECISIONS.md](DECISIONS.md). Status: [FINAL_REPORT.md](FINAL_REPORT.md).
Deployment on a VPS: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Build the zip: `py scripts\create_zip.py` or `./scripts/create-zip.sh`.

> GST rates, invoice format and GST reports must be verified by the owner's CA before going live.
