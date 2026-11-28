# Architecture

```
Browser (React SPA, Vite)                      Shop PC (optional)
 ├─ Storefront  /, /category, /product…        attendance-bridge/bridge.py ──HTTPS + X-Bridge-Key──┐
 ├─ Customer portal /account (OTP login)        eSSL/ZKTeco machine ──TCP 4370──┘                   │
 ├─ Public links /onboard /track /estimate /offer                                                    │
 └─ Staff panel /admin (session login)                                                               ▼
        │  /api (JSON, session cookie + CSRF)                                        Django + DRF (config/)
        ▼                                                                              ├─ core: base models, RBAC permission
   nginx (prod) / Vite proxy (dev) ───────────────────────────────────────────────▶   │   class, base viewset, workflow, PDFs
                                                                                       ├─ business apps (see below)
   Webhooks: /api/webhooks/razorpay | shiprocket | whatsapp, /iclock/cdata (ADMS)       ├─ notifications service → SMS/Email/WA
                                                                                       └─ Celery (Redis) or eager / run_scheduled
                                                                                         MySQL 8 (XAMPP MariaDB locally)
```

## Backend apps
| App | Responsibility |
|---|---|
| core | TimeStamped/SoftDelete models, StatusHistory, Attachment, numbering, India helpers (GSTIN, PIN, ₹ words), RBAC permission class, `GWModelViewSet` (scope, search, filters, export, soft delete, audit), `WorkflowMixin`, tracking API, management commands |
| accounts | User (staff + customers), login/lockout/2FA, OTP, staff management, staff directory |
| rbac | Role tree, RolePermission matrix, defaults |
| audit | AuditLog + `audit_log()` + PII access logging |
| trash | Cross-model Trash list / restore / permanent delete |
| site_settings | JSON settings sections, encrypted integration config, MOCK/LIVE resolution |
| catalog | Categories, brands, products, images (WebP thumbs), variants, reviews, collections, game lists, inventory, recommendations, public store API |
| cms | Banners, homepage sections, pages, FAQ, testimonials, contact inbox |
| customers | Customer, onboarding token, notes, addresses, wishlist, Customer 360, customer portal API |
| crm | Leads, pipeline, follow-ups, tags, segments |
| cart_orders | Coupons, orders, quote/checkout service, saved carts (abandoned cart reminders) |
| payments | Razorpay (orders, signature, webhook, refund), manual UPI/bank proof, admin verification |
| billing | GST maths (`calc.py`), invoices, payments, credit notes, warranty records, PDF, reports, dashboard |
| repairs / returns_mgmt / upgrades / buyback | Service workflows with status history and customer notifications |
| shipping | Shiprocket client + simulator, shipments, events, webhook |
| notifications | Templates, MessageLog (Dev Outbox), in-app notifications, providers, central `notify()` |
| whatsapp | Templates, campaigns, recipients, conversations/messages, webhook |
| hrm | Departments, shifts, holidays, employees, leave, salary adjustments, payroll runs, payslips (PDF) |
| attendance | Devices, raw punches, daily computation, corrections, bridge keys, ADMS endpoint, import |

## Frontend
`src/lib` (api, auth, cart, i18n, format, site) · `src/components` (UI kit, `ResourcePage` generic CRUD, form engine) ·
`src/admin` (layout, nav, pages) · `src/store` (layout, pages). Every screen is lazy-loaded.

## Key flows
* **Onboarding**: staff enters mobile+email → Customer(profile_pending) → token (sha256 stored) → SMS/email link → public form → profile_completed → in-app notification to creator.
* **Billing**: `save_draft()` computes every line with `calc.compute_line` → `finalize()` assigns number (row-locked series), reduces stock, marks serials sold, creates warranty records, records payments → PDF via ReportLab.
* **Workflows**: `set-status` → permission check (approve/reject) → hook (stock, credit note, inventory) → StatusHistory with public message → notification.
* **Attendance**: punches (pull / bridge / ADMS / import / mock) → `store_punches` (dedupe) → `compute_for(employee, day)` → AttendanceDay → payroll.
