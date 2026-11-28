# GAMEWALA – FULL PROJECT SPEC (give this to Claude Code)

> How to use: save this file as `PROJECT_SPEC.md` in an empty project folder, open Claude Code in that folder and say:
> **"Read PROJECT_SPEC.md fully. Create PLAN.md with the phases. Start Phase 0 and continue phase by phase. After each phase run the tests, start the servers, verify it works, commit, and then continue with the next phase without waiting for me unless you are truly blocked."**

---

## 0. ROLE AND GOAL

You are a senior full-stack engineer and UI designer. Build a complete, production-quality **gaming e-commerce website + shop management system** for the shop **GameWala** (Shop No. 1, Opp. Novelty Market, MG Road, Indore, MP, India). It replaces the old WordPress site https://gamewala.in/ and adds a full back-office: customers, billing (GST / non-GST), repairs, returns, exchange/upgrade, sell-to-us, shipping, SMS, WhatsApp, CRM, HRM with fingerprint/face attendance machine, payroll and role-based panels.

The owner will first run and test everything **locally**, then deploy to a VPS. So everything must run locally with one command, with every external service (SMS, Shiprocket, Razorpay, WhatsApp Meta, attendance machine, email) available in a clearly marked **MOCK/SANDBOX mode** that can be switched to **LIVE** from environment variables and from the admin Settings screen without code changes.

Quality bar: smooth and fast, secure, attractive modern UI, fully responsive (mobile, tablet, laptop, large desktop), no dead buttons, no lorem ipsum, no fake data in production paths, clean reusable code.

## 1. FIXED TECHNOLOGY

- Frontend: **React** (Vite, TypeScript), React Router, TanStack Query, a form library with schema validation (React Hook Form + Zod), Tailwind CSS allowed. One React app with three areas: **Storefront**, **Customer Portal**, **Staff/Admin Panel**, plus a public **Customer Onboarding Form** page.
- Backend: **Python Django + Django REST Framework**, drf-spectacular (OpenAPI), Celery + Redis for background jobs (with eager-mode fallback so it also runs without Redis locally).
- Database: **MySQL 8** (provide `DB_ENGINE=sqlite` fallback for very quick local start). Use migrations only, indexes on search/filter fields, `select_related/prefetch_related`, pagination everywhere.
- Auth: secure session or JWT in **httpOnly cookies** with CSRF protection, password hashing (Argon2/PBKDF2), login throttling, optional OTP login for customers via SMS.
- Files: product/repair/return images and proof uploads with type, size and content validation, thumbnails/WebP.
- PDFs: invoices, payslips, repair job cards (ReportLab or WeasyPrint).
- Docker: `docker-compose.yml` for mysql, redis, backend, celery worker, celery beat, frontend; plus plain "run without Docker" instructions.
- Timezone IST, currency ₹ with Indian number format, Indian phone (+91) and PIN code validation, GSTIN format + checksum validation.

## 2. REPOSITORY STRUCTURE

```
gamewala/
  backend/            Django project (apps: accounts, rbac, catalog, cms, cart_orders, payments,
                      customers, crm, billing, repairs, returns_mgmt, upgrades, buyback, shipping,
                      notifications, whatsapp, hrm, attendance, audit, trash, site_settings)
  frontend/           React app
  attendance-bridge/  small Python agent that runs on a shop PC (see section 11)
  docker/             Dockerfiles, nginx config
  docs/               ARCHITECTURE.md, RBAC_MATRIX.md, API.md, DB_SCHEMA.md (ERD), DEPLOYMENT.md, INTEGRATIONS.md
  scripts/            seed, backup, create-zip
  .env.example  docker-compose.yml  README.md  PLAN.md  DECISIONS.md
```

## 3. WORKING METHOD (follow strictly)

1. Read this whole spec, write `PLAN.md` (phases, checklist), and `DECISIONS.md` (every assumption you make; do not stop to ask questions about small things, decide and record).
2. Build in the phases of section 17. After every phase: run backend tests and frontend build/type-check, start the stack, click through the new features (or run API/e2e tests), fix problems, update the checklist, commit.
3. Never fake an integration silently. Each external integration has a provider interface, a MOCK implementation (logs to console / stores in a "Dev Outbox" screen) and a LIVE implementation. The active mode is visible in Admin → Settings → Integrations.
4. Write tests for: RBAC, soft delete/restore, billing/GST maths, payroll maths, attendance computation, onboarding link expiry, payment signature verification, webhooks.
5. At the very end produce the zip (section 18) and a final report listing what is done, what is mocked, and what the owner must configure for live.

## 4. ROLES, HIERARCHY AND PERMISSIONS (RBAC)

Hierarchy (higher inherits visibility over lower): **Super Admin > Admin > Store Manager > (Sales Manager, Inventory Manager, Repair Manager, HR/Accounts Manager) > (Sales Staff, Repair Technician, Customer Support, Inventory Staff)**. Owner can create **custom roles** and choose a parent role.

- Permission matrix per module and per action: view, add, edit, delete (soft), restore, approve, reject, export, manage. Stored in DB, editable from Admin → Roles & Permissions (Super Admin only). Super Admin always has everything.
- Enforced **on the server** for every API (DRF permission classes) and mirrored in the UI (sidebar items, buttons and routes hidden when not allowed).
- Row-level scoping where it makes sense: e.g. Repair Technician sees only repair jobs assigned to them; Sales Staff sees own bills; managers see their team; Admin sees all. Make scope configurable per role (own / team / all).
- **Every staff member has their own workspace** ("My Panel") that adapts to the role: Repair Technician → my jobs, who received each job, status update buttons; Sales → quick bill, my customers, my targets; Support → tickets/chats; Everyone → my attendance, my leave, my payslips, my notifications.
- Staff create/edit/deactivate/reset-password, assign role, department, joining date, salary details, attendance-device user id.
- Audit log of every important action (who, what, when, IP, before/after values), viewable with filters and export.

## 5. SOFT DELETE AND TRASH (IMPORTANT)

- **Nothing is hard-deleted from the UI.** All business models use a soft-delete mixin (`deleted_at`, `deleted_by`, `delete_reason`). Default querysets exclude deleted rows.
- A **Trash / Recycle Bin** module lists deleted records of every type (customers, products, bills, repairs, returns, staff, etc.) with filters, search, who deleted/when/why, and a **Restore** button (permission-controlled). **Permanent delete** only by Super Admin with typed confirmation, and it is audit-logged.
- Deleting a record that has dependencies (e.g. customer with bills) must warn and handle safely.

## 6. CUSTOMER ONBOARDING VIA SMS LINK (core workflow)

1. Customer walks into the shop. Staff opens **New Customer** and enters only **mobile number + email**. System creates a customer in status `Profile Pending` (if the mobile already exists, show the existing profile instead).
2. System sends an **SMS from GameWala** (and email) containing a **secure one-time link** (signed token, expires in 48 h, single use, rate-limited, resend allowed). SMS goes through the SMS provider interface (DLT template).
3. The link opens a **mobile-first public form** ("Complete your GameWala profile"): full name, date of birth (optional), alternate phone, full address (house/street, area, city, state, PIN), customer type (Individual / Business), **business name and GSTIN (optional, validated)**, consent checkboxes (terms, WhatsApp/SMS updates opt-in). Show progress and validation messages in English and Hindi (language toggle).
4. On submit the customer profile is completed (`Profile Completed`), the staff member who created it gets a notification, and it appears in Admin → Customers with a badge. Customer can later log in to the portal with OTP.
5. Admin can **view, edit, delete (soft)** customers, resend the link, merge duplicates, see a **Customer 360** page: profile, GST details, bills, orders, repairs, returns, exchanges, sell-to-us requests, WhatsApp chat, notes, follow-ups, timeline.

## 7. BILLING (GST / WITHOUT GST)

- **New Bill** screen (counter/POS style, keyboard-friendly, works on tablet): search customer by phone/name → **all customer details auto-fetch** (name, phone, email, address, state, GSTIN). Option at billing time: **GST Bill or Non-GST Bill**. If GST bill and customer has no GSTIN, admin may type it there and optionally save it back to the profile.
- Items: product search / barcode scan, quantity, serial number, warranty months, price, discount (₹ or %), HSN code, GST rate per item (configurable per product/category, never hardcoded), **place of supply logic: CGST + SGST for same state, IGST for other state**, round-off, total in words.
- Payments: cash, UPI, card, bank, **split payments**, partial payment / credit with due tracking.
- Separate invoice number series (e.g. `GW/26-27/0001` for GST, `GWN/26-27/0001` for non-GST), financial year reset (April–March).
- Invoice PDF with shop logo, GSTIN, QR, terms; print, download, share by WhatsApp/SMS/email.
- Stock is reduced on billing; warranty records created from serial numbers (used later by Repair/Return to check warranty automatically).
- Cancelling or editing a finalised invoice creates an audit trail and a **credit note**; invoices are never silently deleted (soft delete + trash only for Super Admin-permitted cases).
- Reports: sales, GST summary (GSTR-style export for the accountant: B2B/B2C, tax by rate), payments, dues, daily closing. State clearly in DOCS that tax rules/rates must be verified by the owner's CA.

## 8. REPAIR, RETURN, EXCHANGE/UPGRADE, SELL-TO-US (all with customer-visible status)

All four flows have: staff-created or customer-created request, photos, notes, approval workflow with permissions (approve/reject), automatic **"received by" = logged-in staff member**, assigned owner, status history with timestamps, notifications to customer (SMS/WhatsApp/email, templates editable), soft delete, and a public tracking page.

**Repair**
- Intake: customer (auto-fetch), product, model, serial, purchase date, **warranty status auto-checked from past invoices**, problem, complaint, accessories received, condition photos, **received by (auto from login)**, drop-at-shop or **Shiprocket pickup**.
- Repair Manager assigns a technician; technician's "My Jobs" shows each job **with the name of the staff who received it**. Fields: inspection notes, parts needed, estimated charges (customer approval link), **estimated days / expected completion date shown to the customer**, actual completion.
- Statuses: Received, Inspection Pending, Estimate Sent/Approved, In Repair, Waiting for Parts, Repair Completed, Quality Check, Ready for Delivery / Ready for Pickup, Out for Delivery, Delivered. On completion send customer an email (+SMS/WhatsApp) with product name, repair ID, completion date, charges and delivery/pickup instructions.

**Return**
- Customer requests from portal (picks a past invoice item) or staff creates from an invoice (customer details, order, SKU, purchase date, amount auto-fetched). Reason, description, condition, quantity, images, refund method and amount. Statuses: Requested, Approved, Rejected, Pickup Scheduled, Product Received, Inspection, Refund Processing, Completed. Reverse pickup via Shiprocket. Restock or move to damaged stock. Credit note / refund record.

**Exchange / Version Upgrade**
- Customer selects what they own (from past purchases or enters old device details + photos) and the newer product they want (e.g. PS4 → PS5). Admin inspects, sets **exchange value**, customer accepts in portal/link, then a bill is generated with the exchange value adjusted. Statuses: Requested, Under Evaluation, Offer Sent, Accepted, Old Device Received, Completed, Rejected.

**Sell-to-Us (customer sells their item to the shop)**
- Customer submits item, photos, condition, expected price from the website. Admin **approves or rejects**, makes an offer, customer accepts, shop pays the customer and the item enters inventory as pre-owned. Statuses: Submitted, Under Review, Offer Sent, Accepted/Rejected, Item Received, Paid, Completed.

**Public tracking page** `/track`: customer enters order / repair / return ID + mobile (verified by OTP) and sees a timeline with plain-language messages, e.g. "Your PS4 is under repair. Expected in 3 days (by 02 Dec)", and logistics status from Shiprocket ("Pickup scheduled", "Picked up", "In transit", "Out for delivery", "Delivered", or "Please collect from shop").

## 9. SHIPPING (SHIPROCKET) AND NOTIFICATIONS

- **Shiprocket API**: serviceability and rate check by PIN, create forward shipment for orders, **reverse pickup** for returns/repairs/upgrades, AWB/tracking, label/manifest, webhook for status updates stored in a shipment timeline. **Each shipment requires confirmation by the admin (and a "client confirm" flag) before booking.** MOCK mode simulates statuses.
- **SMS**: provider abstraction (MSG91 / Fast2SMS style) with DLT template ID mapping; event-based SMS (profile link, order placed, shipped, delivered, repair status, return status, OTP). Admin screen for templates, variables, delivery log and retry.
- **Email**: Django SMTP with HTML templates editable from admin (repair completed, leave approved/rejected, invoice, order, password reset). Console backend in dev.
- One central **Notification service** decides channel per event (SMS/WhatsApp/email/in-app) from admin settings, with a "Dev Outbox" screen in MOCK mode.

## 10. WHATSAPP (META CLOUD API), CRM (BASIC)

**WhatsApp**
- Settings for WABA ID, phone number ID, access token, verify token, webhook secret (stored encrypted).
- **Template manager**: create/submit templates to Meta, sync approval status (Approved/Pending/Rejected), variable mapping, preview.
- **Campaigns**: pick approved template + audience segment (all, bought PS5, repair customers, inactive 90 days, tags…), schedule, throttled sending, opt-out handling, per-recipient status, delivered/read/failed stats, retry.
- **Shared inbox** (two-way chat) via webhook: customer conversations with assigned agent, 24-hour session window logic (free text inside window, template outside), media, quick replies, internal notes, link to Customer 360.
- Trigger transactional templates (order, repair, invoice) from the Notification service.
- Respect opt-in/opt-out. Floating **WhatsApp support button** on storefront, product pages, tracking page and onboarding form (number comes from Settings).

**CRM (basic)**
- Leads (source: walk-in, website, WhatsApp, call), pipeline stages, owner, follow-up tasks with reminders, notes, tags, segments (used by campaigns), customer lifetime value, last visit, birthday/anniversary greetings (optional), activity timeline.

## 11. HRM, ATTENDANCE MACHINE, LEAVE, PAYROLL

**Attendance machine (fingerprint/face, eSSL/ZKTeco-type, connected over Wi-Fi/LAN)**
- Local: Django command + Celery beat task `sync_attendance` connects to the device by IP and port (default 4370) using the ZK protocol library (e.g. `pyzk`), pulls punch logs, de-duplicates, stores raw punches, maps device user ID → staff.
- Because a cloud VPS cannot reach a LAN device, also build **`attendance-bridge/`**: a tiny Python agent for a PC inside the shop network that pulls punches from the device(s) and pushes them to the API over HTTPS with an API key (retry/queue when internet is down). Also support ADMS/push-mode endpoint if the device supports it. Provide a MOCK device simulator for local testing.
- Admin UI: add devices (name, IP, port, location), test connection, manual sync, last-sync status, enroll/map staff users.
- Daily computation: shifts (start/end/grace), weekly off, holidays, present/absent/half-day/late/early-out/overtime, missing punch handling, **manual correction with approval + audit**. Monthly attendance sheet with export.

**Leave**
- Staff apply from their own panel (type: casual, sick, paid, unpaid, half-day; dates; reason). Manager/Admin **approves or rejects**; **on approve or reject an email (and optional SMS/WhatsApp) goes to the staff member** with the decision and remarks. Leave balances, holiday calendar, leave calendar view.

**Payroll**
- Per staff: base salary, allowances, working-days rule (config), per-day rate.
- Monthly payroll run computed from attendance and leave: **deduction for absences / unpaid leave / late marks (rules configurable)**, advance recovery, other deductions (each with reason and amount), **incentives (admin can add any incentive per staff with reason, amount, month)**, net pay. Show a transparent breakdown "how much was deducted for what". Draft → review → **lock/approve** → mark paid. Payslip PDF, staff sees only their own payslips; HR/Admin see all; salary data permission-protected and audit-logged.

## 12. E-COMMERCE STOREFRONT AND ADMIN CONTENT

Storefront (attractive, fast, SEO-friendly, PWA-ready):
- Categories mirroring the old site and more: PlayStation (PS2/PS3/PS4/PS5/**PSP**), Xbox (360/One S/One X/Series), Nintendo, Gaming Consoles, Games (by platform), Accessories (by platform), Gaming PCs, PC/Laptop, Retro (8-bit, 16-bit Sega), Television gaming. Category tree is **fully managed from admin** (add/edit/reorder/hide, images, SEO).
- Products: gallery with zoom, price, MRP, discount badge, stock status, condition (New / Pre-owned / Refurbished), warranty, specifications table, variants, reviews and ratings (moderated), delivery PIN check (Shiprocket serviceability), share, wishlist.
- **Recommendations on every product page**: "Similar products", "Frequently bought together" (from order history, fallback same category/brand), "Accessories and games for this console" (compatibility mapping set in admin), "Recently viewed".
- Search with auto-suggest, filters (price, brand, platform, condition, availability, discount), sort, pagination.
- **Game List pages** (searchable catalogue of available game titles per platform, like the old site's PS2/PS3/PS4 game lists) manageable from admin (import CSV).
- Cart, coupon, checkout with saved addresses, guest checkout with OTP, order confirmation, customer portal (orders, invoices, repairs, returns, exchanges, sell-to-us, wishlist, addresses, GST details, warranty list).
- **Payments, two modes**: (1) **Razorpay** (orders API, server-side signature verification, webhook, refunds; test mode locally), (2) **Manual**: UPI ID with auto-generated QR, bank transfer details, customer submits UTR/screenshot, admin verifies and marks paid; optional COD toggle with rules. Admin enables/disables each mode.
- Homepage built from admin-managed sections: hero banners, category tiles, featured, deals/offers with countdown, trust badges (COD, extended warranty, quality-tested – editable), brand strip, testimonials.
- Footer/header contact info, address, Google Map, social links, business hours, **floating WhatsApp button** – all from Settings.
- Hindi/English language toggle for key customer-facing screens.

Admin commerce management: products (CSV import/export, bulk price/stock edit, duplicate), variants, images, brands, categories, collections, banners, coupons and offers (percentage/flat/free shipping/BOGO, date range, usage limits), inventory (stock in/out, adjustments, transfers, purchase records, suppliers, damaged stock, low-stock alerts, stock history, barcode/serial tracking), customers, orders (status workflow, tracking number, invoice), shipping rules, tax rates/HSN, payment settings, CMS pages (about, policies, FAQ), SEO fields and sitemap, abandoned-cart reminders, reviews moderation, contact-form inbox, **all business details (phones, email, address, WhatsApp number, logo, GSTIN, bank/UPI details, invoice terms) editable in Settings**.

## 13. ADMIN / STAFF PANEL UI

- Premium dark gaming theme with an optional light mode; collapsible sidebar, top bar with global search (customers, orders, bills, repair IDs), notifications, profile dropdown, breadcrumbs, quick-create menu.
- Dashboards per role: sales, orders, customers, pending approvals, repairs by status, returns, low stock, attendance today, cash/UPI collection, charts, monthly reports.
- Data tables everywhere: server-side search, filters, sorting, pagination, column toggle, bulk actions, export (CSV/PDF where permitted), saved filters.
- Consistent status badges, modals/drawers for add/edit, confirmations for destructive actions, toasts, loading skeletons, empty states, helpful error messages, keyboard shortcuts for billing.
- Fully responsive: tables become cards/scrollable on mobile; billing and repair intake usable on a tablet; touch-friendly.
- Accessibility: labels, focus states, contrast, keyboard navigation.

## 14. DESIGN DIRECTION (storefront and panel)

Distinctive, modern gaming look – not a generic template. Dark base with confident accent colours, strong typography, large product imagery, smooth micro-interactions, consistent spacing and icon set. Mobile-first. Fast: lazy-loaded images, code-splitting, skeletons. Use real, admin-managed content and images (upload), never lorem ipsum.

## 15. SECURITY (must-have)

HTTPS-ready config, secure cookies, CSRF, CORS allow-list, strict validation and output escaping, parameterised queries only, rate limiting and lockout on login/OTP/onboarding link, password policy, optional 2FA for Super Admin, signed expiring links, webhook signature checks (Razorpay, Shiprocket, WhatsApp), upload validation and safe file serving, secrets only from env (never committed), encrypted storage for API tokens, security headers (CSP, HSTS, X-Frame-Options, etc.), least-privilege DB user, audit logs, PII access logging for salary/GST/phone data, automated daily DB + media backup script with restore instructions, dependency pinning. Run a basic security review at the end and fix findings.

## 16. DATA SEEDING AND LOCAL DEMO

`python manage.py seed_demo` creates: demo categories and ~40 products (using the category structure above), banners, coupons, one user for **every role** (document credentials in README), sample customers (some `Profile Pending`), bills (GST and non-GST), repairs in every status, returns, an exchange, a sell-to-us request, a staff roster with attendance for the last 2 months, leaves, a payroll run, WhatsApp templates/campaign (mock), and default site settings pre-filled with the shop's details (Shop No. 1, Opp. Novelty Market, MG Road, Indore MP; phone and email editable in admin). Seed must be removable so production starts clean.

## 17. PHASES

0. Scaffold repo, Docker, env, CI-style scripts, base layouts, design system.
1. Auth, RBAC + role hierarchy, staff, audit log, soft delete + Trash, site settings.
2. Catalog, inventory, CMS, banners, coupons (admin) + CSV import.
3. Storefront (home, category, search, product with recommendations, wishlist, game lists).
4. Cart, checkout, Razorpay + manual payments, orders, customer portal basics.
5. Customer onboarding via SMS link, customers module, Customer 360, CRM basics.
6. Billing (GST/non-GST), invoices PDF, payments, credit notes, reports.
7. Repairs, returns, exchange/upgrade, sell-to-us, public tracking page, warranty checks.
8. SMS + email + Shiprocket (mock and live) and the central notification service.
9. HRM: attendance (device sync + bridge + simulator), leave with email decisions, payroll with deductions and incentives, payslips, "My Panel" per role.
10. WhatsApp Meta: settings, templates, campaigns, inbox, floating button.
11. Hardening, performance, accessibility, tests, docs, zip.

## 18. FINAL DELIVERABLES

- Complete source code (frontend, backend, attendance-bridge, docker, docs).
- Database: migrations, schema documentation/ERD, `schema.sql` export, demo fixtures.
- `.env.example` listing every key (MySQL, Redis, Django secret, SMTP, SMS provider + DLT template IDs, Razorpay key/secret/webhook, Shiprocket email/password/API token, WhatsApp Meta tokens, attendance device IPs, UPI/bank details).
- `README.md`: local setup with and without Docker, default logins, how to run tests, how to switch each integration from MOCK to LIVE.
- `docs/DEPLOYMENT.md`: VPS deployment (Ubuntu, nginx, gunicorn, systemd/supervisor, SSL via Let's Encrypt, MySQL, Redis, Celery, backups, updates).
- `scripts/create-zip.sh` that builds **`gamewala-project.zip`** at the repo root, excluding `node_modules`, virtualenvs, `.env`, `__pycache__`, media uploads and build caches.
- `FINAL_REPORT.md`: feature checklist (done / mocked / needs owner config), known limitations, next steps.

## 19. RULES

- Only React + Django + MySQL as specified; do not switch frameworks.
- Do not hardcode business content, rates, GST percentages, contact details or credentials.
- Nothing may be hard-deleted from the UI; everything important is audit-logged.
- No placeholder buttons: every visible control must work or be removed.
- Prefer boring, reliable solutions. Keep code modular, typed and commented where non-obvious.
- If something cannot be verified locally (live SMS, live Meta approval, real device), build it behind the interface, test it in MOCK mode, and document exactly how the owner verifies it live.