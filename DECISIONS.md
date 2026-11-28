# DECISIONS (assumptions made while building)

1. **Local DB = XAMPP**. Owner tests on Windows + XAMPP. PyMySQL (pure Python) instead of mysqlclient → no C build tools needed.
   XAMPP ships MariaDB 10.4 while Django 5.2 LTS requires 10.5+; `XAMPP_MARIADB_COMPAT=1` relaxes Django's version check
   for **local testing only** (core/apps.py). Production uses MySQL 8 (docs/DEPLOYMENT.md). SQLite fallback via `DB_ENGINE=sqlite`.
2. **Django 5.2 LTS + DRF 3.16** (supported until 2028). Python 3.11–3.13.
3. **Migrations are generated on first setup** (`makemigrations` is part of the setup scripts and Docker start) because the build
   environment had no package access. After the first run, commit the generated `*/migrations/0001_initial.py` files and use
   `migrate` only from then on.
4. **Frontend in JavaScript (JSX), not TypeScript** – matches the owner's existing team stack (Vite + JS). Plain CSS design system
   (`src/styles.css`, CSS variables, dark + light) instead of Tailwind to keep the build simple. TanStack Query + React Router as specified.
   Forms use a small schema-driven form engine (`FormFields.jsx`) with client validation mirrored by server validation
   (React Hook Form + Zod were not added to keep dependencies small).
5. **Auth** = Django session in an httpOnly cookie + CSRF header (`X-CSRFToken`). CSRF is also enforced for anonymous POSTs
   (login, OTP, checkout, onboarding). Webhooks/bridge are exempt and use signatures/API keys instead.
6. **Staff and customers share one User table** (`is_customer`). Customers log in by OTP only; staff by password (+ optional TOTP 2FA for Super Admin).
7. **RBAC**: modules × actions stored in `RolePermission`; `manage` implies every action; scope `own/team/all` per module.
   *Team* = self + direct reports (`manager`) + users whose role is below mine in the tree. Super Admin role (or Django superuser) = everything.
8. **Soft delete**: business models inherit `SoftDeleteModel`; queryset `.delete()` is also soft. Configuration rows (tax rates,
   templates, sections, tags) are deleted directly. Final invoices cannot be deleted – they are cancelled with a credit note.
9. **Prices on the storefront are GST-inclusive** (B2C India norm). Counter bills default to inclusive too (setting `prices_include_tax`).
   Exchange value is subtracted from the payable amount (not from taxable value) – CA must confirm treatment.
10. **Stock**: reduced at checkout for online orders (released on cancel); reduced on bill finalisation for counter sales;
    order→invoice does not reduce stock twice.
11. **Invoice numbers**: `GW/26-27/0001` (GST), `GWN/26-27/0001` (non-GST), `GWCN/26-27/0001` (credit notes); prefixes/width editable; FY resets in April.
12. **Notification channels per event** are configured in Settings → Notifications. WhatsApp messages go only to opted-in customers;
    inside the 24 h window free text is used, outside it an approved template mapped on the notification template.
13. **Shipments** require admin confirmation + a "client confirmed" tick before booking (as per quotation).
14. **Attendance**: raw punches de-duplicated on (machine user ID, timestamp). Single punch = half day until corrected.
    Approved manual corrections lock that day (`manual=True`). Payroll counts days without any record (in the past) as absent.
15. **Payroll** is a basic salary calculator (quotation scope): per-day rate rule, absences, unpaid leave, half days, late marks
    (N lates = ½ day or ₹ per late), manual deductions, advance recovery, incentives. No PF/ESI/PT/TDS.
16. **Background jobs**: Celery tasks with eager fallback; without Redis run `python manage.py run_scheduled` from Task Scheduler/cron.
17. **Demo product images** are generated artwork (Pillow) – replace with real photos from Admin → Products.
18. **Settings defaults** use the shop's public phone/email from the old site (9827331338, gamewala.inn@gmail.com); owner phone
    from the quotation (9424505606) is not published anywhere – change in Settings if needed.
19. **Testimonials** are seeded only as demo rows (removed by `remove_demo`); publish only real customer feedback.
20. **GST data**: GSTIN format + checksum validated on client and server; place of supply from customer GSTIN state code, else
    customer state, else treated as local (B2C counter sale).
