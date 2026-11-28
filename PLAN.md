# PLAN – GameWala build (phases from PROJECT_SPEC.md §17)

Legend: ✅ built · 🧪 verified in this build environment · 🔌 mocked (LIVE path coded, needs owner keys) · ⏳ verify on your machine

| # | Phase | Status |
|---|---|---|
| 0 | Scaffold: repo layout, Django project, React (Vite) app, Docker, env, scripts, design system | ✅ |
| 1 | Auth (session cookie + CSRF, lockout, OTP, optional 2FA), RBAC with role tree + matrix + own/team/all scope, staff, audit log, soft delete + Trash, site settings | ✅ ⏳ |
| 2 | Catalog, inventory (movements, purchases, suppliers, serials, locations, damaged), CMS, banners, coupons, CSV/XLSX import | ✅ ⏳ |
| 3 | Storefront: home sections, category/search with facets, product page (gallery zoom, PIN check, 4 recommendation rows, reviews), wishlist, game lists, Hindi/English | ✅ ⏳ |
| 4 | Cart, checkout (guest OTP), Razorpay (orders API, signature, webhook, refunds) + manual UPI/bank (QR + UTR + admin verify) + COD, orders, customer portal | ✅ 🔌 ⏳ |
| 5 | Customer onboarding SMS link (48 h, single use, rate limited), customers, Customer 360, merge, CRM (leads, pipeline, follow-ups, tags, segments) | ✅ 🧪(logic) ⏳ |
| 6 | Billing GST / non-GST, series per FY, CGST/SGST vs IGST, split & partial payments, credit notes, invoice PDF + QR, reports + GSTR-style CSV | ✅ 🧪(maths + PDF) ⏳ |
| 7 | Repairs (warranty auto-check, received-by, technician jobs, estimate approval link), returns, exchange/upgrade, sell-to-us, public tracking with OTP | ✅ ⏳ |
| 8 | SMS (MSG91 / Fast2SMS / generic HTTP DLT), SMTP email, Shiprocket (rates, forward + reverse, AWB, label, webhook, admin+client confirmation), central notification service + Dev Outbox | ✅ 🔌 ⏳ |
| 9 | HRM: device sync (pyzk), bridge agent, ADMS push, file import, mock simulator; shifts/holidays; daily computation; corrections with approval; leave with email decisions; payroll with deductions/incentives/advances, lock flow, payslip PDF; My Panel per role | ✅ 🧪(maths + bridge) ⏳ |
| 10 | WhatsApp Meta Cloud API: settings, template manager (submit/sync), campaigns (segments, throttle, opt-out, stats, retry), shared inbox with 24 h window, quick replies, floating button | ✅ 🔌 ⏳ |
| 11 | Hardening, docs, tests, zip | ✅ (see FINAL_REPORT.md) |

## Per-phase checks
* Backend: `python manage.py test core.tests` + `python -m pytest tests_pure`.
* Frontend: `npm run build`.
* Manual click-through list: README §3.
