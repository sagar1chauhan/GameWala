# FINAL REPORT – GameWala

## How this build was verified (be aware)
The build environment had **no package installation access** (pip / npm blocked), so Django, Vite and MySQL could not be started there.
What *was* verified:
* **17 pure-python tests pass** (`backend/tests_pure`): GST line/invoice maths (inclusive/exclusive, CGST+SGST vs IGST, discounts, round-off, exchange),
  GSTIN checksum, phone/PIN, amount in words, Indian number format, financial year, payroll deductions/incentives/advances/late marks/fixed-26 rule,
  attendance day computation (late, half day, missing punch, weekly off, holiday, leave, overtime), TOTP.
* **Static analysis** of every backend file with Pyright (no undefined names / syntax errors).
* **Invoice PDF, payslip PDF and demo artwork** rendered and visually checked.
* **React app**: bundled with esbuild (all imports/exports resolve, JSX valid) and linted with ESLint (no undefined identifiers).
* **Attendance bridge**: offline queue + push to a test server verified.
* Django test-suite `core/tests/test_api.py` (RBAC, soft delete/trash/purge, dependency warnings, onboarding link single-use + expiry,
  GSTIN validation, GST bill numbering/IGST/stock/warranty/credit note, non-GST series, Razorpay signature + webhook idempotency,
  WhatsApp webhook handshake, leave decision email, payroll scope) is written but must be **run on your machine**: `python manage.py test core.tests`.

➡ First run on your PC: `scripts\setup_local_windows.bat` – it creates migrations, runs migrate, loads demo data and runs the tests.
If anything fails, send the error output and it can be fixed quickly.

## Feature checklist
| Area | Status |
|---|---|
| Storefront: home sections (hero, tiles, deals + countdown, featured, trust badges, brands, testimonials, sell/exchange CTA), categories mirroring old site incl. PSP / Switch games / 8-bit & 16-bit Sega, search + auto-suggest, facets, sort, pagination | Done |
| Product page: gallery + zoom, variants, stock, warranty, specs, PIN check, share, wishlist, WhatsApp ask, 4 recommendation rows, moderated reviews | Done |
| Game list pages (CSV import) | Done |
| Cart, coupons (%, flat, free shipping, BOGO, limits), checkout with saved addresses + guest OTP, store pickup | Done |
| Payments: Razorpay (orders API, signature, webhook, refunds) | Done – **mocked** until keys |
| Payments: manual UPI QR + UTR/screenshot + admin verify, bank transfer, COD rules | Done |
| Customer portal: orders, invoices PDF, repairs, returns, exchanges, sell requests, warranty, wishlist, addresses, GST profile | Done |
| SMS-link onboarding (48 h, single use, rate limited, resend), Hindi/English mobile form, staff notification | Done – SMS **mocked** |
| Customers, Customer 360, merge duplicates, notes, CRM (leads, drag-drop pipeline, follow-ups + reminders, tags, segments, LTV) | Done |
| Billing POS: auto-fetch customer, GST / non-GST, GSTIN entry + save to profile, barcode/serial search, per-item GST/HSN/discount/warranty, split & partial payments, FY series, round-off, words, PDF with QR, share by WhatsApp/SMS/email, credit notes, cancellation | Done |
| Reports: sales, GST summary + B2B/HSN CSV, payments, dues, daily closing, dashboard | Done (CA to verify) |
| Repairs (warranty auto-check, received-by auto, technician My Jobs, estimate approval link, expected date, completion email), returns (from bill/order, credit note, restock/damaged, Razorpay refund), exchange/upgrade (offer link, bill with exchange value), sell-to-us (offer, payout, pre-owned stock) | Done |
| Public tracking page with OTP + Shiprocket events | Done |
| Shiprocket: rates/serviceability, forward + reverse, AWB, label, webhook, admin + client confirmation | Done – **mocked** until account |
| Central notification service, editable templates (DLT IDs), delivery log + retry, Dev Outbox | Done |
| WhatsApp Meta: settings (encrypted), template submit/sync, campaigns with segments/throttle/opt-out/stats/retry, shared inbox with 24 h logic, notes, quick replies, floating button | Done – **mocked** until Meta approval |
| RBAC with role tree, editable matrix, own/team/all scope, custom roles, My Panel per role | Done |
| Audit log with before/after + PII access logging, Trash with restore + Super-Admin permanent delete | Done |
| HRM: devices (pyzk pull), bridge agent, ADMS push, file import, mock simulator, shifts/holidays, daily status, corrections with approval, monthly sheet export, leave with balances + email decisions, payroll with breakdown, lock/paid flow, payslip PDF | Done – device **mocked** locally |
| Security: session httpOnly + CSRF, lockout, OTP limits, 2FA (Super Admin), CSP/HSTS headers, upload validation, encrypted tokens, webhook signatures, CSV injection guard | Done |
| Docker compose, VPS guide, backup scripts, zip script | Done |

## Mocked (switch to LIVE in Settings → Integrations)
SMS, Email, Razorpay, Shiprocket, WhatsApp, attendance machine – see docs/INTEGRATIONS.md.

## Owner must provide / configure before going live
Domain + VPS · logo, photos, product list · business GSTIN, bank/UPI details, invoice terms (Settings) · policy texts (Website → Pages) ·
SMTP credentials · SMS provider + DLT entity/sender/templates · Razorpay KYC + keys + webhook · Shiprocket KYC + API user + webhook ·
Meta Business verification + WhatsApp number + templates · attendance machine IP / bridge PC + staff machine IDs + salaries · CA review of GST settings.

## Known limitations / next steps
* Migrations are generated on first run (see DECISIONS #3) – commit them afterwards. `docs/schema.sql` is produced with mysqldump after migrate.
* Payroll is basic (no PF/ESI/PT/TDS) as per quotation.
* Purchase entry uses a JSON items field in the admin form (works, but a dedicated line-item UI would be friendlier).
* Abandoned-cart reminders are email only (WhatsApp would need an approved marketing template).
* Product variants are basic (name/price/stock) – no per-variant images.
* Hindi translation covers key customer screens (onboarding, product, account, tracking); the staff panel is English.
